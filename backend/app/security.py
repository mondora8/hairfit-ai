import base64
import hashlib
import hmac
import json
import secrets
import time
import uuid
from datetime import datetime, timezone

import jwt
from fastapi import Depends, Header, HTTPException, Request

from .config import settings
from .db import one, q


def err(status: int, code: str, message: str, headers=None):
    return HTTPException(status, {"code": code, "message": message}, headers=headers)


# ---- signed file links
def _sig(body: str) -> str:
    return base64.urlsafe_b64encode(hmac.new(settings().app_secret.encode(), b"file:" + body.encode(), hashlib.sha256).digest()[:20]).decode().rstrip("=")


def signed_url(path: str | None, ttl: int | None = None) -> str | None:
    if not path:
        return None
    # Expiry is rounded up to a window so repeated polling returns the same URL and the browser cache works.
    ttl = ttl or settings().signed_url_seconds
    exp = (int(time.time()) // 300 + 1) * 300 + ttl
    body = base64.urlsafe_b64encode(json.dumps([path, exp]).encode()).decode().rstrip("=")
    return f"/api/files/{body}.{_sig(body)}"


def read_signed(token: str) -> str:
    body, _, sig = token.partition(".")
    if not hmac.compare_digest(sig.encode(), _sig(body).encode()):
        raise err(403, "bad_link", "This image link is not valid.")
    path, exp = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    if exp < time.time():
        raise err(410, "link_expired", "This image link has expired. Reload the page.")
    return path


# ---- passwords (AUTH_MODE=local)
def hash_password(pw: str) -> str:
    salt = secrets.token_bytes(16)
    return salt.hex() + ":" + hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1).hex()


def check_password(pw: str, stored: str) -> bool:
    salt, h = stored.split(":")
    return hmac.compare_digest(hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1).hex(), h)


# ---- tokens
def issue_token(user_id: str, guest: bool) -> str:
    days = settings().guest_token_days if guest else 30
    return jwt.encode({"sub": str(user_id), "iss": "hairfit", "guest": guest, "exp": int(time.time()) + days * 86400},
                      settings().app_secret, algorithm="HS256")


_jwks: jwt.PyJWKClient | None = None


def _decode_supabase(token: str) -> dict:
    global _jwks
    s = settings()
    alg = jwt.get_unverified_header(token).get("alg", "")
    issuer = s.supabase_url.rstrip("/") + "/auth/v1"
    if alg == "HS256":
        if not s.supabase_jwt_secret:
            raise jwt.InvalidTokenError("no legacy secret configured")
        key = s.supabase_jwt_secret
    elif alg in ("ES256", "RS256"):
        _jwks = _jwks or jwt.PyJWKClient(issuer + "/.well-known/jwks.json", cache_keys=True)
        key = _jwks.get_signing_key_from_jwt(token).key
    else:
        raise jwt.InvalidTokenError("unexpected algorithm")
    return jwt.decode(token, key, algorithms=[alg], audience="authenticated", issuer=issuer)


def decode_token(token: str) -> dict:
    """Returns {id, guest, email?}. App-issued tokens cover guests and local accounts."""
    try:
        try:
            c = jwt.decode(token, settings().app_secret, algorithms=["HS256"], issuer="hairfit")
            if settings().auth_mode == "supabase" and not c["guest"]:
                raise jwt.InvalidTokenError("local accounts are disabled")
            return {"id": c["sub"], "guest": c["guest"], "own": True}
        except jwt.InvalidTokenError:
            if settings().auth_mode != "supabase":
                raise
        c = _decode_supabase(token)
        return {"id": c["sub"], "guest": False, "email": c.get("email"), "own": False}
    except (jwt.PyJWTError, KeyError):
        raise err(401, "signed_out", "Your session has ended. Please start again or sign in.")


def current_user(authorization: str = Header("")) -> dict:
    if not authorization.lower().startswith("bearer "):
        raise err(401, "signed_out", "Please start a session or sign in.")
    c = decode_token(authorization[7:])
    u = one("update users set last_seen_at=now() where id=%s returning *", c["id"])
    if not u:
        if c["own"]:
            raise err(401, "signed_out", "This account no longer exists.")
        # first request from a Supabase account; clear a stale row holding the same address
        q("update users set email=null where lower(email)=lower(%s) and id<>%s", c["email"], c["id"])
        u = one("insert into users (id,email) values (%s,%s) on conflict (id) do update set last_seen_at=now() returning *", c["id"], c["email"])
    return u


def signed_in_user(u: dict = Depends(current_user)) -> dict:
    if u["is_guest"]:
        raise err(403, "sign_in_required", "Sign in to save styles.")
    return u


# ---- rate limits
def client_ip(request: Request) -> str:
    hops = settings().trusted_proxy_hops
    chain = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
    if hops and len(chain) >= hops:
        return chain[-hops]
    return request.client.host if request.client else "unknown"


def hit(key: str, limit: int, window_s: int, message: str):
    start = datetime.fromtimestamp(int(time.time()) // window_s * window_s, timezone.utc)
    n = one("""insert into rate_counters (key,window_start,count) values (%s,%s,1)
               on conflict (key,window_start) do update set count=rate_counters.count+1 returning count""", key, start)["count"]
    if n > limit:
        wait = window_s - int(time.time()) % window_s
        raise err(429, "rate_limited", message, {"Retry-After": str(wait)})


def refund(key: str, window_s: int):
    start = datetime.fromtimestamp(int(time.time()) // window_s * window_s, timezone.utc)
    q("update rate_counters set count=greatest(count-1,0) where key=%s and window_start=%s", key, start)


def hashed_ip(request: Request) -> str:
    return hmac.new(settings().app_secret.encode(), client_ip(request).encode(), hashlib.sha256).hexdigest()[:16]


def new_id() -> str:
    return str(uuid.uuid4())
