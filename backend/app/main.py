import hmac
import logging
import re
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Literal

import psycopg
from fastapi import Depends, FastAPI, File, Form, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from . import analysis, barber, db, jobs, storage
from .config import ROOT, settings
from .imaging import decode, load_upload
from .recommend import PREFS, recommend
from .security import (check_password, current_user, decode_token, err, hash_password, hashed_ip, hit, issue_token, new_id,
                       read_signed, signed_in_user, signed_url)

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)  # request lines would include storage paths
logging.getLogger("uvicorn.access").disabled = True   # access lines would include signed links
log = logging.getLogger("hairfit")
CONSENT_VERSION = "2026-12"
Shape = Literal["oval", "round", "square", "oblong", "heart", "diamond", "triangle"]
Pref = Literal["low-maintenance", "professional", "trendy", "short", "longer-top"]


@asynccontextmanager
async def lifespan(_):
    db.migrate()
    db.seed_catalogue()
    jobs.start()
    yield
    jobs.stop()
    db.close()


prod = settings().environment == "production"
app = FastAPI(title="HAIRFIT AI", lifespan=lifespan, docs_url=None if prod else "/api/docs", openapi_url=None if prod else "/api/openapi.json", redoc_url=None)
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings().allowed_origins.split(",")], allow_methods=["*"],
                   allow_headers=["Authorization", "Content-Type"])


@app.middleware("http")
async def guard(request: Request, call_next):
    limit = (settings().max_upload_mb + 1) * 1024 * 1024
    length = request.headers.get("content-length")
    if request.method in ("POST", "PATCH", "PUT") and (not length or not length.isdigit() or int(length) > limit):
        code = 413 if length and length.isdigit() else 411
        return JSONResponse({"code": "too_large", "message": f"That photo is over {settings().max_upload_mb} MB. Choose a smaller one."}, code)
    r = await call_next(request)
    r.headers.setdefault("Cache-Control", "no-store")
    r.headers["X-Content-Type-Options"] = "nosniff"
    return r


@app.exception_handler(Exception)
async def crash(request: Request, e: Exception):
    log.error("%s %s failed: %s", request.method, request.scope.get("route").path if request.scope.get("route") else "?", type(e).__name__)
    return JSONResponse({"code": "internal", "message": "Something went wrong on our side. Please try again."}, 500)


@app.exception_handler(RequestValidationError)
async def invalid(_, e):
    return JSONResponse({"code": "invalid", "message": "Some of those details aren't valid. Check them and try again."}, 422)


from starlette.exceptions import HTTPException as StarletteHTTP  # noqa: E402


@app.exception_handler(StarletteHTTP)
async def http_error(_, e):
    d = e.detail if isinstance(e.detail, dict) else {"code": "error", "message": str(e.detail)}
    return JSONResponse(d, e.status_code, headers=e.headers)


# ------------------------------------------------------------------ meta
@app.get("/api/health")
def health():
    db.q("select 1")
    return {"ok": True}


@app.get("/api/cron/cleanup", include_in_schema=False)
def cron_cleanup(request: Request):
    """Called on a schedule where no background thread can run."""
    secret = settings().cron_secret
    if not secret or not hmac.compare_digest(request.headers.get("authorization", "").encode(), f"Bearer {secret}".encode()):
        raise err(401, "unauthorised", "Not allowed.")
    n = jobs.cleanup()
    log.info("scheduled cleanup ran, %s expired photos removed", n)  # the only sign that the schedule works
    return {"expired": n}


@app.get("/api/config")
def config():
    s = settings()
    return dict(auth_mode=s.auth_mode, supabase_url=s.supabase_url, supabase_anon_key=s.supabase_anon_key,
                tryon=dict(ready=s.tryon_ready, run_in_request=s.worker_mode == "request", provider=s.tryon_provider_label if s.tryon_ready else None,
                           guest_limit=s.guest_tryons_per_day, user_limit=s.user_tryons_per_day),
                max_upload_mb=s.max_upload_mb, retention_hours=s.retention_hours, consent_version=CONSENT_VERSION)


# ------------------------------------------------------------------ accounts
class Credentials(BaseModel):
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=200)


def local_only():
    if settings().auth_mode != "local":
        raise err(404, "not_found", "Not available.")


@app.post("/api/auth/guest")
def guest(request: Request):
    hit(f"guest:{hashed_ip(request)}", 30, 3600, "Too many new sessions from this network. Try again later.")
    uid = new_id()
    db.q("insert into users (id,is_guest) values (%s,true)", uid)
    return {"token": issue_token(uid, True)}


@app.post("/api/auth/register", dependencies=[Depends(local_only)])
def register(c: Credentials, request: Request):
    hit(f"login:{hashed_ip(request)}", settings().logins_per_quarter_hour, 900, "Too many attempts. Wait a few minutes and try again.")
    uid = new_id()
    try:
        with db.pool().connection() as con:
            con.execute("insert into users (id,email) values (%s,%s)", (uid, c.email.strip()))
            con.execute("insert into local_credentials values (%s,%s)", (uid, hash_password(c.password)))
    except psycopg.errors.UniqueViolation:
        raise err(409, "email_taken", "There's already an account with that email. Sign in instead.")
    return {"token": issue_token(uid, False)}


DUMMY_HASH = hash_password("not-a-real-password")


@app.post("/api/auth/login", dependencies=[Depends(local_only)])
def login(c: Credentials, request: Request):
    msg = "Too many attempts. Wait a few minutes and try again."
    hit(f"login:{hashed_ip(request)}", settings().logins_per_quarter_hour, 900, msg)
    hit(f"login:{c.email.lower()}", settings().logins_per_quarter_hour, 900, msg)
    r = db.one("select u.id, l.password_hash from users u join local_credentials l on l.user_id=u.id where lower(u.email)=lower(%s)", c.email.strip())
    if not check_password(c.password, r["password_hash"] if r else DUMMY_HASH) or not r:
        raise err(401, "bad_login", "That email and password don't match.")
    return {"token": issue_token(r["id"], False)}


class Claim(BaseModel):
    guest_token: str


@app.post("/api/auth/claim")
def claim(c: Claim, u=Depends(signed_in_user)):
    """After signing in, move the guest's current photo and previews to the account."""
    g = decode_token(c.guest_token)
    row = db.one("select is_guest from users where id=%s", g["id"])
    if g["guest"] and row and row["is_guest"]:
        with db.pool().connection() as con:
            for t in ("photo_sessions", "try_on_jobs"):
                con.execute(f"update {t} set user_id=%s where user_id=%s", (u["id"], g["id"]))
            con.execute("update users set preferences=(select preferences from users where id=%s) where id=%s and preferences='{}'", (g["id"], u["id"]))
            con.execute("delete from users where id=%s", (g["id"],))
    return {"ok": True}


class Profile(BaseModel):
    preferences: list[Pref] | None = None
    retention_hours: Literal[1, 24, 168, 720] | None = None


def me_out(u):
    return dict(id=str(u["id"]), email=u["email"], guest=u["is_guest"], preferences=u["preferences"].get("tags", []),
                retention_hours=u["retention_hours"] or settings().retention_hours)


@app.get("/api/me")
def me(u=Depends(current_user)):
    return me_out(u)


@app.patch("/api/me")
def update_me(p: Profile, u=Depends(current_user)):
    if p.preferences is not None:
        db.q("update users set preferences=%s where id=%s", db.J({"tags": sorted(set(p.preferences) & PREFS)}), u["id"])
    if p.retention_hours:
        db.q("update users set retention_hours=%s where id=%s", p.retention_hours, u["id"])
        db.q("update photo_sessions set expires_at=created_at + make_interval(hours => %s) where user_id=%s", p.retention_hours, u["id"])
    return me_out(db.one("select * from users where id=%s", u["id"]))


def wipe_images(uid):
    for r in db.q("select id from photo_sessions where user_id=%s", uid):
        jobs.delete_session(r["id"])


@app.delete("/api/me/images")
def delete_images(u=Depends(current_user)):
    """All photos, analyses, previews and saved preview copies. Saved haircut names stay."""
    wipe_images(u["id"])
    storage.discard([r["preview_path"] for r in db.q("select preview_path from saved_styles where user_id=%s and preview_path is not null", u["id"])])
    # a saved preview becomes a plain saved haircut unless that haircut is already saved
    db.q("""delete from saved_styles a where user_id=%s and preview_path is not null and exists (select 1 from saved_styles b
            where b.user_id=a.user_id and b.hairstyle_slug=a.hairstyle_slug and b.id<>a.id and (b.preview_path is null or b.id<a.id))""", u["id"])
    db.q("update saved_styles set preview_path=null, source_job_id=null where user_id=%s", u["id"])
    return {"ok": True}


@app.delete("/api/me")
def delete_me(u=Depends(current_user)):
    s = settings()
    if s.auth_mode == "supabase" and not u["is_guest"]:
        import httpx
        r = httpx.delete(f"{s.supabase_url.rstrip('/')}/auth/v1/admin/users/{u['id']}", timeout=20,
                         headers={"Authorization": f"Bearer {s.supabase_service_role_key}", "apikey": s.supabase_service_role_key})
        if r.status_code not in (200, 204, 404):
            raise err(502, "delete_failed", "We couldn't delete your sign-in just now, so nothing was removed. Please try again.")
    wipe_images(u["id"])
    paths = [r["preview_path"] for r in db.q("select preview_path from saved_styles where user_id=%s", u["id"])]
    db.q("delete from users where id=%s", u["id"])
    storage.discard(paths)
    return {"ok": True}


# ------------------------------------------------------------------ files
@app.get("/api/files/{token}")
def file(token: str, download: str | None = None):
    data = storage.store().get(read_signed(token))
    if data is None:
        raise err(404, "gone", "This image has been deleted.")
    h = {"Cache-Control": "private, max-age=600"}
    if download:
        h["Content-Disposition"] = f'attachment; filename="{re.sub(r"[^a-z0-9-]", "", download.lower())[:60] or "hairfit"}.jpg"'
    return Response(data, media_type="image/jpeg", headers=h)


# ------------------------------------------------------------------ photo sessions
def own_session(sid: str, u: dict) -> dict:
    try:
        s = db.one("select * from photo_sessions where id=%s and user_id=%s and expires_at>now()", sid, u["id"])
    except psycopg.errors.InvalidTextRepresentation:
        s = None
    if not s:
        raise err(404, "session_gone", "This photo has been deleted or has expired. Upload it again to continue.")
    return s


def session_out(s: dict) -> dict:
    a = db.one("select * from face_analyses where session_id=%s", s["id"])
    return dict(id=str(s["id"]), photo_url=signed_url(s["photo_path"]), width=s["width"], height=s["height"], status=s["status"],
                expires_at=s["expires_at"].isoformat(), tryon_consent=bool(s["tryon_consent_at"]) and s["tryon_consent_provider"] == settings().tryon_provider_label,
                analysis=a and {k: a[k] for k in ("measurements", "hair", "face_shape", "shape_probabilities", "confidence", "uncertain", "warnings", "confirmed")})


@app.post("/api/sessions", status_code=201)
def upload(request: Request, photo: UploadFile = File(...), consent: str = Form(""), u=Depends(current_user)):
    if consent != CONSENT_VERSION:
        raise err(422, "consent_required", "Please agree to photo processing before uploading.")
    hit(f"upload:{u['id']}", settings().uploads_per_hour, 3600, "You've uploaded a lot of photos. Try again in an hour.")
    hit(f"upload-ip:{hashed_ip(request)}", settings().uploads_per_hour * 3, 3600, "Too many uploads from this network. Try again in an hour.")
    data = load_upload(photo.file.read(settings().max_upload_mb * 1024 * 1024 + 1))
    h, w = decode(data).shape[:2]
    sid = new_id()
    path = f"photos/{u['id']}/{sid}.jpg"
    try:
        storage.store().put(path, data)
    except Exception as e:
        log.error("storage put failed: %s", type(e).__name__)
        raise err(503, "storage", "We couldn't store your photo. Please try again.")
    now = datetime.now(timezone.utc)
    try:
        s = db.one("""insert into photo_sessions (id,user_id,photo_path,width,height,consent_version,consent_at,expires_at)
                      values (%s,%s,%s,%s,%s,%s,%s,%s) returning *""", sid, u["id"], path, w, h, consent, now,
                   now + timedelta(hours=u["retention_hours"] or settings().retention_hours))
    except psycopg.Error:
        storage.discard([path])
        raise
    return session_out(s)


@app.get("/api/sessions/current")
def current_session(u=Depends(current_user)):
    s = db.one("select * from photo_sessions where user_id=%s and expires_at>now() order by created_at desc limit 1", u["id"])
    return session_out(s) if s else None


@app.get("/api/sessions/{sid}")
def get_session(sid: str, u=Depends(current_user)):
    return session_out(own_session(sid, u))


@app.delete("/api/sessions/{sid}")
def remove_session(sid: str, u=Depends(current_user)):
    jobs.delete_session(own_session(sid, u)["id"])
    return {"ok": True}


@app.post("/api/sessions/{sid}/analyse")
def analyse(sid: str, u=Depends(current_user)):
    s = own_session(sid, u)
    hit(f"analyse:{u['id']}", settings().analyses_per_hour, 3600, "You've run a lot of analyses. Try again in an hour.")
    data = storage.store().get(s["photo_path"])
    if not data:
        raise err(404, "session_gone", "This photo has been deleted. Upload it again to continue.")
    try:
        a = analysis.analyse(decode(data))
    except StarletteHTTP as e:
        db.q("update photo_sessions set status='failed', error=%s where id=%s", e.detail["code"], s["id"])
        raise
    outline = a.pop("_outline")  # drawn once by the browser, never stored
    db.q("""insert into face_analyses (session_id,measurements,hair,face_shape,shape_probabilities,confidence,uncertain,warnings)
            values (%s,%s,%s,%s,%s,%s,%s,%s) on conflict (session_id) do update set measurements=excluded.measurements, hair=excluded.hair,
            face_shape=excluded.face_shape, shape_probabilities=excluded.shape_probabilities, confidence=excluded.confidence,
            uncertain=excluded.uncertain, warnings=excluded.warnings""", s["id"], db.J(a["measurements"]), db.J(a["hair"]), a["face_shape"],
         db.J(a["shape_probabilities"]), a["confidence"], a["uncertain"], db.J(a["warnings"]))
    s = db.one("update photo_sessions set status='analysed', error=null where id=%s returning *", s["id"])
    return session_out(s) | {"outline": outline}


class Details(BaseModel):
    face_shape: Shape | None = None
    texture: Literal["straight", "wavy", "curly", "coily"] | None = None
    length: Literal["shaved", "very_short", "short", "medium", "long"] | None = None
    hairline: Literal["full", "receding", "unsure"] | None = None


@app.patch("/api/sessions/{sid}/details")
def details(sid: str, d: Details, u=Depends(current_user)):
    s = own_session(sid, u)
    if not db.one("update face_analyses set confirmed=%s where session_id=%s returning session_id", db.J(d.model_dump(exclude_none=True)), s["id"]):
        raise err(409, "not_analysed", "Analyse the photo first.")
    return session_out(s)


# ------------------------------------------------------------------ catalogue and recommendations
def style_out(h):
    m = h["metadata"]
    return dict(slug=h["slug"], name=h["name"], category=h["category"], description=h["description"], image=h["reference_image"],
                image_kind=h["reference_kind"], image_credit=h["reference_credit"], fade_text=barber.fade_text(m), sides_text=barber.sides_text(m),
                **{k: m[k] for k in ("fade_type", "fade_height", "top_mm", "sides_mm", "face_shapes", "textures", "min_length_mm", "hairline_note",
                                     "maintenance", "visit_weeks", "routine", "products", "barber_instructions", "tags")})


def all_styles():
    return db.q("select * from hairstyles where active and audience='men' order by sort")


def get_style(slug):
    h = db.one("select * from hairstyles where slug=%s and active", slug)
    if not h:
        raise err(404, "no_style", "We don't have that haircut.")
    return h


@app.get("/api/styles")
def styles(response: Response):
    response.headers["Cache-Control"] = "public, max-age=300"
    return [style_out(h) for h in all_styles()]


@app.get("/api/styles/{slug}")
def style(slug: str):
    return style_out(get_style(slug))


class Prefs(BaseModel):
    preferences: list[Pref] = []


@app.post("/api/sessions/{sid}/recommendations")
def recommendations(sid: str, p: Prefs, u=Depends(current_user)):
    s = own_session(sid, u)
    a = db.one("select * from face_analyses where session_id=%s", s["id"])
    if not a:
        raise err(409, "not_analysed", "Analyse the photo first.")
    rows = all_styles()
    prefs = set(p.preferences)
    r = recommend(rows, a, a["confirmed"], prefs)
    with db.pool().connection() as c:
        c.execute("delete from recommendations where session_id=%s", (s["id"],))
        for t in r["top"]:
            c.execute("insert into recommendations (session_id,hairstyle_slug,rank,score,breakdown,explanation) values (%s,%s,%s,%s,%s,%s)",
                      (s["id"], t["slug"], t["rank"], t["score"], db.J(t["breakdown"]), t["explanation"]))
    db.q("update users set preferences=%s where id=%s", db.J({"tags": sorted(prefs)}), u["id"])
    by = {h["slug"]: style_out(h) for h in rows}
    return dict(top=[t | {"style": by[t["slug"]]} for t in r["top"]], scores=r["all"])


# ------------------------------------------------------------------ try-on
class TryOn(BaseModel):
    style: str
    consent: bool = False
    edge: Literal["natural", "crisp"] | None = None
    colour: Literal["black", "dark brown", "light brown", "blond", "platinum blond", "red", "grey"] | None = None


def job_out(j, position=False):
    o = dict(id=str(j["id"]), session_id=str(j["session_id"]), style=j["hairstyle_slug"], status=j["status"], stage=j["stage"], options=j["options"],
             error=j["error"], error_code=j["error_code"], quality=j["quality"], url=signed_url(j["output_path"]), created_at=j["created_at"].isoformat())
    if position and j["status"] == "queued":
        o["ahead"] = db.one("select count(*) n from try_on_jobs where status='queued' and created_at<%s", j["created_at"])["n"]
    return o


@app.post("/api/sessions/{sid}/tryons", status_code=202)
def create_tryon(sid: str, t: TryOn, request: Request, u=Depends(current_user)):
    st = settings()
    s = own_session(sid, u)
    h = get_style(t.style)
    if not st.tryon_ready:
        raise err(503, "not_configured", "Try-on isn't switched on for this site yet.")
    if s["status"] != "analysed":
        raise err(409, "not_analysed", "Analyse the photo first.")
    if not (s["tryon_consent_at"] and s["tryon_consent_provider"] == st.tryon_provider_label):
        if not t.consent:
            raise err(422, "consent_required", "Please agree to send your photo to the image service first.")
        db.q("update photo_sessions set tryon_consent_at=now(), tryon_consent_provider=%s where id=%s", st.tryon_provider_label, s["id"])
    jobs.fail_stale()
    if db.one("select count(*) n from try_on_jobs where user_id=%s and status in ('queued','running')", u["id"])["n"] >= 2:
        raise err(429, "busy", "You already have two previews in progress. Wait for one to finish.")
    limit = st.guest_tryons_per_day if u["is_guest"] else st.user_tryons_per_day
    extra = " Sign in for more." if u["is_guest"] else ""
    hit(f"tryon:{u['id']}", limit, 86400, f"You've used today's {limit} previews.{extra} The limit resets at midnight UTC.")
    if u["is_guest"]:
        hit(f"tryon-ip:{hashed_ip(request)}", limit * 4, 86400, "Too many previews from this network today. Sign in or try tomorrow.")
    hit("tryon-global", st.global_tryons_per_day, 86400, "We've reached today's preview limit for the whole site. Try again tomorrow.")
    j = db.one("insert into try_on_jobs (id,session_id,user_id,hairstyle_slug,options) values (%s,%s,%s,%s,%s) returning *",
               new_id(), s["id"], u["id"], h["slug"], db.J({k: v for k, v in (("edge", t.edge), ("colour", t.colour)) if v}))
    jobs.wake()
    return job_out(j, True)


@app.get("/api/sessions/{sid}/tryons")
def list_tryons(sid: str, u=Depends(current_user)):
    return [job_out(j) for j in db.q("select * from try_on_jobs where session_id=%s order by created_at desc", own_session(sid, u)["id"])]


def own_job(jid, u):
    try:
        j = db.one("select * from try_on_jobs where id=%s and user_id=%s", jid, u["id"])
    except psycopg.errors.InvalidTextRepresentation:
        j = None
    if not j:
        raise err(404, "job_gone", "This preview has been deleted or has expired.")
    return j


@app.get("/api/tryons/{jid}")
def get_tryon(jid: str, u=Depends(current_user)):
    return job_out(own_job(jid, u), True)


@app.post("/api/tryons/{jid}/run")
def run_tryon(jid: str, u=Depends(current_user)):
    """Serverless hosting has no background worker, so the browser holds this request open while the preview is made.
    Safe to repeat: a job can only be claimed once."""
    j = own_job(jid, u)
    if settings().worker_mode == "request":
        claimed = jobs.claim(j["id"])
        if claimed:
            jobs.process(claimed)
    j = db.one("select * from try_on_jobs where id=%s", j["id"])
    if not j:
        raise err(404, "job_gone", "This preview has been deleted or has expired.")
    return job_out(j, True)


@app.delete("/api/tryons/{jid}")
def delete_tryon(jid: str, u=Depends(current_user)):
    j = own_job(jid, u)
    j = db.one("delete from try_on_jobs where id=%s returning *", j["id"])
    if j:
        storage.discard([j["output_path"]])
    return {"ok": True}


# ------------------------------------------------------------------ barber card
@app.get("/api/barber-card")
def barber_card(style: str, tryon: str | None = None, saved: str | None = None, edge: Literal["natural", "crisp"] | None = None, u=Depends(current_user)):
    h = get_style(style)
    path, options = None, {}
    if tryon:
        j = own_job(tryon, u)
        path, options = j["output_path"], dict(j["options"])
        if j["hairstyle_slug"] != style:
            raise err(422, "mismatch", "That preview is for a different haircut.")
    elif saved:
        v = own_saved(saved, u)
        path, options = v["preview_path"], dict(v["options"])
    if edge:
        options["edge"] = edge
    f = ROOT / "assets" / "styles" / (h["slug"] + ".jpg")
    png = barber.card(h, options, storage.store().get(path) if path else None, f.read_bytes() if f.exists() else None, h["reference_kind"])
    return Response(png, media_type="image/png", headers={"Content-Disposition": f'attachment; filename="hairfit-{h["slug"]}-barber-card.png"'})


# ------------------------------------------------------------------ favourites
class Save(BaseModel):
    style: str
    tryon: str | None = None


def own_saved(sid, u):
    try:
        v = db.one("select * from saved_styles where id=%s and user_id=%s", sid, u["id"])
    except psycopg.errors.InvalidTextRepresentation:
        v = None
    if not v:
        raise err(404, "not_saved", "That saved style no longer exists.")
    return v


def saved_out(v):
    return dict(id=str(v["id"]), preview_url=signed_url(v["preview_path"]), options=v["options"], created_at=v["created_at"].isoformat(),
                tryon_id=str(v["source_job_id"]) if v["source_job_id"] else None, style=style_out(get_style(v["hairstyle_slug"])))


@app.get("/api/saved")
def saved(u=Depends(signed_in_user)):
    return [saved_out(v) for v in db.q("select * from saved_styles where user_id=%s order by created_at desc", u["id"])]


@app.post("/api/saved", status_code=201)
def save(x: Save, u=Depends(signed_in_user)):
    h = get_style(x.style)
    if db.one("select count(*) n from saved_styles where user_id=%s", u["id"])["n"] >= 200:
        raise err(409, "full", "You've saved 200 styles. Remove some to add more.")
    vid, path, options, job = new_id(), None, {}, None
    if x.tryon:
        j = own_job(x.tryon, u)
        if j["status"] != "succeeded" or j["hairstyle_slug"] != h["slug"]:
            raise err(409, "not_ready", "That preview isn't ready to save.")
        old = db.one("select * from saved_styles where user_id=%s and source_job_id=%s", u["id"], j["id"])
        if old:
            return saved_out(old)
        data = storage.store().get(j["output_path"])
        if not data:
            raise err(404, "job_gone", "This preview has been deleted or has expired.")
        path, options, job = f"saved/{u['id']}/{vid}.jpg", j["options"], j["id"]
        storage.store().put(path, data)
    v = db.one("""insert into saved_styles (id,user_id,hairstyle_slug,preview_path,source_job_id,options) values (%s,%s,%s,%s,%s,%s)
                  on conflict do nothing returning *""", vid, u["id"], h["slug"], path, job, db.J(options))
    if not v:
        storage.discard([path])
        v = db.one("""select * from saved_styles where user_id=%s and hairstyle_slug=%s and source_job_id is not distinct from %s""", u["id"], h["slug"], job)
    return saved_out(v)


@app.delete("/api/saved/{vid}")
def unsave(vid: str, u=Depends(signed_in_user)):
    v = own_saved(vid, u)
    db.q("delete from saved_styles where id=%s", v["id"])
    storage.discard([v["preview_path"]])
    return {"ok": True}
