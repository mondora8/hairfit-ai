import os
import tempfile

os.environ.update(ENVIRONMENT="test", DATABASE_URL=os.environ.get("TEST_DATABASE_URL", "postgresql://postgres@localhost:5432/hairfit_test"),
                  STORAGE_DIR=tempfile.mkdtemp(), TRYON_PROVIDER="openai_compatible", TRYON_API_KEY="test", TRYON_BASE_URL="http://model.test/v1",
                  TRYON_PROVIDER_LABEL="Test model", TRYON_WORKERS="1", AUTH_MODE="local", STORAGE_MODE="local", UPLOADS_PER_HOUR="50",
                  LOGINS_PER_QUARTER_HOUR="50", GUEST_TRYONS_PER_DAY="3")
import base64
import time
from pathlib import Path

import cv2
import httpx
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import db, vision
from app.main import CONSENT_VERSION, app
from app.tryon import provider

FIX = Path(__file__).parent / "fixtures"


def fake_edit(jpeg: bytes, mode: str) -> bytes:
    """Stands in for the paid model: repaints the hair, and nudges the frame as real models do."""
    im = cv2.imdecode(np.frombuffer(jpeg, np.uint8), 1)
    if mode == "same":
        out = im
    elif mode == "face_lost":
        out = np.full_like(im, 90)
    elif mode == "distorted":
        out = cv2.resize(im, (im.shape[1], int(im.shape[0] * 1.45)))[: im.shape[0] + 200]
    else:
        hair = vision.segment(im)[:, :, 1:2]
        out = (im * (1 - hair) + np.array([40, 90, 190]) * hair).astype(np.uint8)
        out = cv2.warpAffine(out, np.float32([[1.02, 0, 9], [0, 1.02, -7]]), (im.shape[1], im.shape[0]), borderMode=cv2.BORDER_REPLICATE)
    return cv2.imencode(".png", out)[1].tobytes()


def portrait() -> bytes:
    """No photo of a person ships with this repository; see README, "Tests"."""
    p = FIX / "portrait.jpg"
    if not p.exists():
        pytest.skip("add backend/tests/fixtures/portrait.jpg to run photo tests")
    return p.read_bytes()


class Model:
    mode = "ok"
    calls = 0
    prompts: list = []

    def __call__(self, req: httpx.Request) -> httpx.Response:
        self.calls += 1
        body = req.read()
        assert req.headers["authorization"] == "Bearer test"
        start = body.index(b"\xff\xd8\xff")
        self.prompts.append(body.decode("latin1"))
        mode = self.mode.pop(0) if isinstance(self.mode, list) else self.mode
        if isinstance(mode, int):
            return httpx.Response(mode, json={"error": {"message": "blocked by safety" if mode == 400 else "x"}})
        return httpx.Response(200, json={"data": [{"b64_json": base64.b64encode(fake_edit(body[start:], mode)).decode()}]})


@pytest.fixture(scope="session")
def client():
    with db.pool().connection() as c:
        c.execute("drop schema public cascade; create schema public")
    with TestClient(app) as c:
        yield c


@pytest.fixture
def model():
    m = Model()
    m.prompts = []
    provider._client = provider.OpenAICompatible(httpx.MockTransport(m))
    db.q("delete from rate_counters")
    return m


class User:
    def __init__(self, c, token):
        self.c, self.h, self.token = c, {"Authorization": f"Bearer {token}"}, token

    def __getattr__(self, verb):
        return lambda url, **k: self.c.request(verb, "/api" + url, headers=self.h, **k)

    def photo(self, name="portrait.jpg", data=None, consent=CONSENT_VERSION):
        return self.post("/sessions", files={"photo": (name, data or (portrait() if name == "portrait.jpg" else (FIX / name).read_bytes()), "image/jpeg")}, data={"consent": consent})

    def analysed(self):
        sid = self.photo().json()["id"]
        r = self.post(f"/sessions/{sid}/analyse")
        assert r.status_code == 200, r.text
        return sid

    def tryon(self, sid, style="buzz-cut", wait=True, **k):
        r = self.post(f"/sessions/{sid}/tryons", json={"style": style, "consent": True, **k})
        assert r.status_code == 202, r.text
        j = r.json()
        for _ in range(200):
            if not wait or j["status"] in ("succeeded", "failed"):
                break
            time.sleep(.1)
            j = self.get(f"/tryons/{j['id']}").json()
        return j


@pytest.fixture
def guest(client):
    return User(client, client.post("/api/auth/guest").json()["token"])


@pytest.fixture
def member(client):
    r = client.post("/api/auth/register", json={"email": f"u{time.time_ns()}@example.com", "password": "long-enough"})
    return User(client, r.json()["token"])
