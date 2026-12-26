import io
import time

import cv2
import numpy as np
import pytest
from PIL import Image

from app import db, jobs, storage
from app.config import settings

from .conftest import User, portrait


def files():
    return [p for p in settings().storage_dir.rglob("*.jpg")]


# ---------------------------------------------------------------- upload
def test_upload_needs_consent_and_a_session(client, guest):
    assert client.post("/api/sessions", files={"photo": b"x"}).status_code == 401
    r = guest.photo(consent="")
    assert r.status_code == 422 and r.json()["code"] == "consent_required"


def test_upload_rejects_bad_files(guest):
    assert guest.photo(data=b"<svg onload=alert(1)>").json()["code"] == "bad_image"
    tiny = io.BytesIO(); Image.new("RGB", (100, 100)).save(tiny, "PNG")
    assert guest.photo(data=tiny.getvalue()).json()["code"] == "too_small"
    gif = io.BytesIO(); Image.new("RGB", (600, 600)).save(gif, "GIF")
    assert guest.photo(data=gif.getvalue()).status_code == 415
    assert guest.photo(data=b"\xff" * (12 * 1024 * 1024)).status_code == 413


def test_upload_strips_metadata_and_applies_rotation(client, guest):
    im = Image.open(io.BytesIO(portrait())); ex = Image.Exif(); ex[0x0112] = 6; ex[0x010F] = "SecretCam"
    b = io.BytesIO(); im.save(b, "JPEG", exif=ex)
    s = guest.photo(data=b.getvalue()).json()
    assert (s["width"], s["height"]) == (im.height, im.width)
    data = client.get(s["photo_url"]).content
    assert b"SecretCam" not in data and not Image.open(io.BytesIO(data)).getexif()
    for fmt in ("PNG", "WEBP"):
        b = io.BytesIO(); im.save(b, fmt)
        assert guest.photo(data=b.getvalue()).status_code == 201


def test_images_are_private(client, guest, member):
    s = guest.photo().json()
    assert member.get(f"/sessions/{s['id']}").status_code == 404
    assert member.delete(f"/sessions/{s['id']}").status_code == 404
    assert client.get(s["photo_url"][:-3] + "abc").status_code == 403
    assert guest.get("/sessions/not-a-uuid").status_code == 404


# ---------------------------------------------------------------- analysis
def test_analysis_is_real_and_admits_limits(guest):
    sid = guest.photo().json()["id"]
    a = guest.post(f"/sessions/{sid}/analyse").json()
    assert len(a["outline"]) == 36
    a = a["analysis"]
    assert .1 < a["confidence"] < .95 and len(a["shape_probabilities"]) == 7
    assert "length" in a["hair"] and a["hair"]["hairline"]["note"]
    assert "outline" not in str(db.one("select * from face_analyses where session_id=%s", sid))


def test_analysis_errors_are_helpful(guest):
    sid = guest.photo("no-face.png").json()["id"]
    r = guest.post(f"/sessions/{sid}/analyse")
    assert r.status_code == 422 and r.json()["code"] == "no_face"
    two = cv2.imdecode(np.frombuffer(portrait(), np.uint8), 1); two = np.hstack([two, two])
    sid = guest.photo(data=cv2.imencode(".jpg", two)[1].tobytes()).json()["id"]
    assert guest.post(f"/sessions/{sid}/analyse").json()["code"] == "many_faces"


def test_recommendations_and_confirmed_details(guest):
    sid = guest.photo().json()["id"]
    assert guest.post(f"/sessions/{sid}/recommendations", json={}).status_code == 409
    guest.post(f"/sessions/{sid}/analyse")
    assert guest.patch(f"/sessions/{sid}/details", json={"texture": "nonsense"}).status_code == 422
    out = {}
    for t in ("straight", "coily"):
        assert guest.patch(f"/sessions/{sid}/details", json={"texture": t, "length": "short"}).json()["analysis"]["confirmed"]["texture"] == t
        r = guest.post(f"/sessions/{sid}/recommendations", json={"preferences": ["professional"]}).json()
        assert len(r["top"]) == 5 and len(r["scores"]) == 34
        out[t] = [x["slug"] for x in r["top"]]
    assert out["straight"] != out["coily"]
    assert [r["hairstyle_slug"] for r in db.q("select * from recommendations where session_id=%s order by rank", sid)] == out["coily"]


# ---------------------------------------------------------------- try-on
def test_tryon_changes_hair_and_keeps_the_face(client, guest, model):
    sid = guest.analysed()
    r = guest.post(f"/sessions/{sid}/tryons", json={"style": "buzz-cut"})
    assert r.json()["code"] == "consent_required"
    j = guest.tryon(sid, edge="crisp")
    assert j["status"] == "succeeded", j
    assert "buzz cut" in model.prompts[0] and "crisp barber edge-up" in model.prompts[0]
    out = cv2.imdecode(np.frombuffer(client.get(j["url"]).content, np.uint8), 1).astype(int)
    src = cv2.imdecode(np.frombuffer(client.get(guest.get(f"/sessions/{sid}").json()["photo_url"]).content, np.uint8), 1).astype(int)
    assert out.shape == src.shape
    from app import vision
    p = vision.faces(src.astype(np.uint8))[0]["pts"].astype(int)
    d = np.abs(out - src).mean(2)
    ex0, ex1, ey0, ey1 = p[33, 0], p[263, 0], p[159, 1] - 3, p[152, 1] - 15
    assert d[ey0:ey1, ex0:ex1].mean() < 2.5           # eyes to chin untouched
    hair = vision.segment(src.astype(np.uint8))[:, :, 1] > .8
    assert d[hair].mean() > 40                          # hair repainted
    assert d[-200:].mean() < 1.5                        # clothes untouched
    assert client.get(j["url"] + "?download=buzz").headers["content-disposition"].startswith("attachment")


def test_bad_generations_are_never_shown(guest, model):
    sid = guest.analysed()
    for mode, code in (("face_lost", "face_lost"), ("same", "unchanged"), (400, "refused"), (401, "provider_config"), (402, "provider_credit")):
        model.mode, before = mode, model.calls
        j = guest.tryon(sid)
        assert (j["status"], j["error_code"], j["url"]) == ("failed", code, None), (mode, j)
        assert model.calls - before == (2 if isinstance(mode, str) else 1)
    # five failures didn't use up the guest's three previews; one bad result is retried
    model.mode = ["face_lost", "ok"]
    assert guest.tryon(sid)["status"] == "succeeded" and "previous attempt failed" in model.prompts[-1]
    model.mode = "distorted"
    assert guest.tryon(sid)["error_code"] in ("face_changed", "face_lost")


def test_daily_limit(guest, model):
    sid = guest.analysed()
    for _ in range(3):
        assert guest.tryon(sid)["status"] == "succeeded"
    r = guest.post(f"/sessions/{sid}/tryons", json={"style": "buzz-cut"})
    assert r.status_code == 429 and "Sign in" in r.json()["message"] and int(r.headers["retry-after"]) > 0


# ---------------------------------------------------------------- saved, barber card
def test_favourites_need_an_account_and_outlive_the_photo(client, guest, model):
    sid = guest.analysed()
    j = guest.tryon(sid)
    assert guest.post("/saved", json={"style": "buzz-cut"}).json()["code"] == "sign_in_required"
    email = f"s{time.time_ns()}@example.com"
    m = User(client, client.post("/api/auth/register", json={"email": email, "password": "long-enough"}).json()["token"])
    assert m.post("/auth/claim", json={"guest_token": guest.token}).status_code == 200
    assert guest.get("/me").status_code == 401
    v = m.post("/saved", json={"style": "buzz-cut", "tryon": j["id"]})
    assert v.status_code == 201 and m.post("/saved", json={"style": "buzz-cut", "tryon": j["id"]}).json()["id"] == v.json()["id"]
    m.post("/saved", json={"style": "undercut"}); m.post("/saved", json={"style": "undercut"})
    assert m.delete(f"/sessions/{sid}").status_code == 200
    again = User(client, client.post("/api/auth/login", json={"email": email.upper(), "password": "long-enough"}).json()["token"])
    s = again.get("/saved").json()
    assert len(s) == 2
    kept = next(x for x in s if x["preview_url"])
    assert client.get(kept["preview_url"]).status_code == 200
    card = again.get(f"/barber-card?style=buzz-cut&saved={kept['id']}")
    assert Image.open(io.BytesIO(card.content)).width == 1200
    assert again.delete(f"/saved/{kept['id']}").status_code == 200 and client.get(kept["preview_url"]).status_code == 404
    assert client.post("/api/auth/login", json={"email": email, "password": "wrong-password"}).status_code == 401


def test_barber_card_for_every_style(guest):
    for s in guest.get("/styles").json():
        r = guest.get(f"/barber-card?style={s['slug']}")
        assert r.status_code == 200 and r.content[:4] == b"\x89PNG"


# ---------------------------------------------------------------- deletion and retention
def test_delete_everything(client, member, model):
    sid = member.analysed()
    j = member.tryon(sid)
    member.post("/saved", json={"style": "buzz-cut", "tryon": j["id"]})
    uid = member.get("/me").json()["id"]
    assert len([f for f in files() if uid in str(f)]) == 3
    assert member.delete("/me/images").status_code == 200
    assert not [f for f in files() if uid in str(f)]
    assert [x["preview_url"] for x in member.get("/saved").json()] == [None]
    assert member.delete("/me").status_code == 200 and member.get("/me").status_code == 401
    assert not db.q("select 1 from saved_styles where user_id=%s", uid)


def test_expired_photos_are_removed(client, member, model):
    sid = member.analysed()
    j = member.tryon(sid)
    assert member.patch("/me", json={"retention_hours": 1}).json()["retention_hours"] == 1
    db.q("update photo_sessions set expires_at=now()-interval '1 second' where id=%s", sid)
    assert member.get(f"/sessions/{sid}").status_code == 404 and member.get("/sessions/current").json() is None
    assert jobs.cleanup() >= 1
    assert client.get(j["url"]).status_code == 404 and member.get(f"/tryons/{j['id']}").status_code == 404


def test_failed_file_deletes_are_retried(guest, monkeypatch):
    s = guest.photo().json()
    real = storage.store().delete
    monkeypatch.setattr(storage.store(), "delete", lambda p: (_ for _ in ()).throw(OSError()))
    guest.delete(f"/sessions/{s['id']}")
    assert [f for f in files() if s["id"] in str(f)]
    monkeypatch.setattr(storage.store(), "delete", real)
    jobs.cleanup()
    assert not [f for f in files() if s["id"] in str(f)]


def test_supabase_clients(monkeypatch):
    """Request shapes for hosted Supabase: storage calls and token checks."""
    import httpx, jwt
    from app import security
    s = settings()
    seen = []
    for k, v in dict(supabase_url="https://x.supabase.co", supabase_service_role_key="srv", supabase_jwt_secret="j" * 32, auth_mode="supabase").items():
        monkeypatch.setattr(s, k, v)
    st = storage.SupabaseStorage(httpx.MockTransport(lambda r: (seen.append((r.method, str(r.url))), httpx.Response(200, content=b"img"))[1]))
    st.put("a/b.jpg", b"1"); assert st.get("a/b.jpg") == b"img"; st.delete("a/b.jpg")
    base = "https://x.supabase.co/storage/v1/object/"
    assert seen == [("POST", base + "hairfit-private/a/b.jpg"), ("GET", base + "authenticated/hairfit-private/a/b.jpg"), ("DELETE", base + "hairfit-private")]
    claims = dict(sub=security.new_id(), aud="authenticated", iss="https://x.supabase.co/auth/v1", exp=time.time() + 60, email="a@b.co")
    assert security.decode_token(jwt.encode(claims, "j" * 32, "HS256"))["id"] == claims["sub"]
    for bad in (claims | {"aud": "anon"}, claims | {"exp": 1}, claims | {"iss": "evil"}):
        try:
            security.decode_token(jwt.encode(bad, "j" * 32, "HS256")); raise AssertionError
        except security.HTTPException as e:
            assert e.status_code == 401
    try:  # local accounts must not work in supabase mode
        security.decode_token(security.issue_token(security.new_id(), False)); raise AssertionError
    except security.HTTPException as e:
        assert e.status_code == 401


def test_request_worker_mode(guest, model, monkeypatch):
    """Serverless hosting: a queued preview waits for /run, runs once, and expired photos go when the scheduler calls."""
    s = settings()
    from app import jobs
    jobs.stop()
    monkeypatch.setattr(s, "worker_mode", "request")
    monkeypatch.setattr(s, "cron_secret", "c" * 32)
    try:
        assert guest.c.get("/api/config").json()["tryon"]["run_in_request"] is True
        sid = guest.analysed()
        j = guest.post(f"/sessions/{sid}/tryons", json={"style": "textured-crop", "consent": True}).json()
        assert guest.get(f"/tryons/{j['id']}").json()["status"] == "queued"
        done = guest.post(f"/tryons/{j['id']}/run").json()
        assert done["status"] == "succeeded" and done["url"]
        calls = model.calls
        assert guest.post(f"/tryons/{j['id']}/run").json()["status"] == "succeeded" and model.calls == calls
        assert guest.c.get("/api/cron/cleanup").status_code == 401
        assert guest.c.get("/api/cron/cleanup", headers={"Authorization": "Bearer wrong"}).status_code == 401
        db.q("update photo_sessions set expires_at=now() - interval '1 minute' where id=%s", sid)
        assert guest.c.get("/api/cron/cleanup", headers={"Authorization": "Bearer " + "c" * 32}).json()["expired"] >= 1
        assert not db.one("select 1 from photo_sessions where id=%s", sid)
    finally:
        monkeypatch.setattr(s, "worker_mode", "threads")
        jobs.start()


def test_vercel_blob_storage(monkeypatch):
    from vercel.blob import sync
    seen = []
    monkeypatch.setattr(sync, "put_blob", lambda p, d, **k: seen.append(("put", p, k["access"])))
    monkeypatch.setattr(sync, "delete_blob", lambda p, **k: seen.append(("delete", p)))

    def missing(p, **k):
        raise sync.BlobNotFoundError("gone")
    monkeypatch.setattr(sync, "get_blob", missing)
    st = storage.VercelBlobStorage()
    st.put("a.jpg", b"1"); st.delete("a.jpg")
    assert st.get("a.jpg") is None and seen == [("put", "a.jpg", "private"), ("delete", "a.jpg")]


def test_production_needs_a_cleanup_secret():
    from app.config import Settings
    ok = dict(environment="production", app_secret="x" * 40, storage_mode="vercel_blob", worker_mode="request")
    Settings(_env_file=None, **ok, cron_secret="s" * 20)
    with pytest.raises(ValueError):
        Settings(_env_file=None, **ok, cron_secret="")
