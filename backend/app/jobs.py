"""Try-on worker and retention cleanup. The queue is a Postgres table, so jobs survive restarts and
several backend instances can share the work."""
import logging
import threading
import time

from . import db, storage
from .config import settings
from .imaging import decode, encode
from .security import refund
from .tryon import compose, prompt, provider

log = logging.getLogger("hairfit.jobs")
_stop = threading.Event()
_wake = threading.Event()
_threads: list[threading.Thread] = []


def wake():
    _wake.set()


def _stage(job_id, stage):
    db.q("update try_on_jobs set stage=%s where id=%s", stage, job_id)


def claim(job_id=None):
    """Take the oldest queued job, or one particular job if it is still queued."""
    if job_id:
        return db.one("""update try_on_jobs set status='running', stage='preparing', started_at=now(), attempts=attempts+1
            where id=%s and status='queued' returning *""", job_id)
    return db.one("""update try_on_jobs set status='running', stage='preparing', started_at=now(), attempts=attempts+1
        where id = (select id from try_on_jobs where status='queued' order by created_at for update skip locked limit 1) returning *""")


def _fail(job, code, message, metrics=None):
    db.q("update try_on_jobs set status='failed', stage='failed', error_code=%s, error=%s, quality=%s, finished_at=now() where id=%s",
         code, message, db.J(metrics) if metrics else None, job["id"])
    # a failed preview doesn't use up the person's daily allowance (the site-wide spend ceiling still counts it)
    refund(f"tryon:{job['user_id']}", 86400)


def run(job):
    row = db.one("""select p.photo_path, a.confirmed, a.hair, h.slug, h.name, h.metadata from photo_sessions p
        join face_analyses a on a.session_id=p.id join hairstyles h on h.slug=%s where p.id=%s and p.expires_at>now()""",
                 job["hairstyle_slug"], job["session_id"])
    data = row and storage.store().get(row["photo_path"])
    if not data:
        return _fail(job, "photo_gone", "This photo has been deleted. Upload it again to make a preview.")
    photo = decode(data)
    sent, box = compose.prepare(photo)
    texture = row["confirmed"].get("texture") or (row["hair"].get("texture") if row["hair"].get("texture_confidence", 0) > .45 else None)
    client = provider.client()
    last = merged = None
    for attempt in range(settings().tryon_attempts):
        try:
            _stage(job["id"], "generating" if attempt == 0 else "retrying")
            raw = client.edit(encode(sent, 95), prompt.build(row, texture, job["options"], strict=isinstance(last, compose.QualityError)))
            _stage(job["id"], "checking")
            merged, metrics = compose.merge(sent, decode(raw))
            break
        except compose.QualityError as e:
            last = e
        except provider.ProviderError as e:
            last = e
            if not e.retry:
                break
            _stop.wait(3)
        except ValueError:
            last = provider.ProviderError("no_image", "The image service returned an unreadable picture. Try again.")
    if merged is None:
        return _fail(job, last.code, last.message, getattr(last, "metrics", None))
    out = f"previews/{job['user_id']}/{job['id']}.jpg"
    storage.store().put(out, encode(compose.finish(photo, merged, box), 93))
    done = db.one("""update try_on_jobs set status='succeeded', stage='done', output_path=%s, quality=%s, finished_at=now()
                     where id=%s and status='running' returning id""", out, db.J(metrics), job["id"])
    if not done:  # the user deleted the photo while this was running
        storage.discard([out])


def _worker():
    while not _stop.is_set():
        try:
            job = claim()
        except Exception as e:
            log.error("queue unavailable: %s", type(e).__name__)
            _stop.wait(5)
            continue
        if not job:
            _wake.wait(2)
            _wake.clear()
            continue
        process(job)


def process(job):
    """Run a claimed job and always leave it finished or failed."""
    t = time.time()
    try:
        run(job)
    except provider.ProviderError as e:
        _fail(job, e.code, e.message)
    except compose.QualityError as e:
        _fail(job, e.code, e.message, e.metrics)
    except Exception as e:  # never log payloads or image bytes
        log.exception("job %s crashed", job["id"]) if settings().environment != "production" else log.error("job %s crashed: %s", job["id"], type(e).__name__)
        try:
            _fail(job, "internal", "Something went wrong while making this preview. Try again.")
        except Exception:
            log.error("could not record failure for job %s", job["id"])
    log.info("job %s finished in %.1fs", job["id"], time.time() - t)


def fail_stale():
    """Jobs whose worker died, or that were queued and never started."""
    for j in db.q("""update try_on_jobs set status='failed' where (status='running' and started_at < now() - interval '10 minutes')
                     or (status='queued' and created_at < now() - interval '1 hour') returning *"""):
        _fail(j, "timeout", "This preview took too long. Try again.")


def cleanup():
    """Delete everything past its retention period."""
    expired = db.q("select id from photo_sessions where expires_at < now() limit 200")
    for r in expired:
        delete_session(r["id"])
    fail_stale()
    # guests who never came back
    guests = db.q("""select id from users u where is_guest and last_seen_at < now() - make_interval(days => %s)
                     and not exists (select 1 from photo_sessions p where p.user_id=u.id)""", settings().guest_token_days)
    for g in guests:
        db.q("delete from users where id=%s", g["id"])
    db.q("delete from rate_counters where window_start < now() - interval '2 days'")
    storage.flush_deletions()
    return len(expired)


def delete_session(session_id):
    paths = [r["p"] for r in db.q("""select photo_path p from photo_sessions where id=%s union all
        select output_path from try_on_jobs where session_id=%s and output_path is not null""", session_id, session_id)]
    db.q("delete from photo_sessions where id=%s", session_id)
    storage.discard(paths)


def _cleaner():
    while not _stop.is_set():
        try:
            cleanup()
        except Exception as e:
            log.error("cleanup failed: %s", type(e).__name__)
        _stop.wait(300)


def start():
    _stop.clear()
    if settings().worker_mode == "request":
        return
    for fn in [_worker] * settings().tryon_workers + [_cleaner]:
        t = threading.Thread(target=fn, daemon=True)
        t.start()
        _threads.append(t)


def stop():
    _stop.set()
    _wake.set()
    for t in _threads:
        t.join(timeout=5)
    _threads.clear()
