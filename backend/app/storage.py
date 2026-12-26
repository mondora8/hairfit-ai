"""Private image storage. Nothing here ever produces a public URL; images leave only through signed /files links."""
import logging
from pathlib import Path

import httpx

from .config import settings
from .db import q

log = logging.getLogger("hairfit.storage")


class LocalStorage:
    def __init__(self, root: Path):
        self.root = Path(root).resolve()

    def _p(self, path: str) -> Path:
        p = (self.root / path).resolve()
        if not p.is_relative_to(self.root):
            raise ValueError("bad path")
        return p

    def put(self, path: str, data: bytes):
        p = self._p(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)

    def get(self, path: str) -> bytes | None:
        p = self._p(path)
        return p.read_bytes() if p.exists() else None

    def delete(self, path: str):
        self._p(path).unlink(missing_ok=True)


class SupabaseStorage:
    def __init__(self, transport: httpx.BaseTransport | None = None):
        s = settings()
        self.bucket = s.storage_bucket
        self.http = httpx.Client(base_url=f"{s.supabase_url.rstrip('/')}/storage/v1", timeout=30, transport=transport, headers={
            "Authorization": f"Bearer {s.supabase_service_role_key}", "apikey": s.supabase_service_role_key})

    def put(self, path: str, data: bytes):
        self.http.post(f"/object/{self.bucket}/{path}", content=data,
                       headers={"Content-Type": "image/jpeg", "x-upsert": "true"}).raise_for_status()

    def get(self, path: str) -> bytes | None:
        r = self.http.get(f"/object/authenticated/{self.bucket}/{path}")
        if r.status_code in (400, 404):
            return None
        r.raise_for_status()
        return r.content

    def delete(self, path: str):
        self.http.request("DELETE", f"/object/{self.bucket}", json={"prefixes": [path]}).raise_for_status()


class VercelBlobStorage:
    """A private Vercel Blob store. Objects can only be read with the server's token."""

    def __init__(self):
        from vercel.blob import sync
        self.blob = sync

    def put(self, path: str, data: bytes):
        self.blob.put_blob(path, data, access="private", content_type="image/jpeg", allow_overwrite=True, cache_control_max_age=60)

    def get(self, path: str) -> bytes | None:
        try:
            return bytes(self.blob.get_blob(path, access="private").body)
        except self.blob.BlobNotFoundError:
            return None

    def delete(self, path: str):
        self.blob.delete_blob(path)


_store = None


def store():
    global _store
    if _store is None:
        s = settings()
        _store = {"supabase": SupabaseStorage, "vercel_blob": VercelBlobStorage}.get(s.storage_mode, lambda: LocalStorage(s.storage_dir))()
    return _store


def discard(paths):
    """Queue files for deletion, then try now. Anything that fails is retried by the cleanup loop."""
    paths = [p for p in paths if p]
    for p in paths:
        q("insert into file_deletions (path) values (%s) on conflict do nothing", p)
    flush_deletions(paths)


def flush_deletions(paths=None):
    rows = [{"path": p} for p in paths] if paths is not None else q("select path from file_deletions order by queued_at limit 500")
    for r in rows:
        try:
            store().delete(r["path"])
            q("delete from file_deletions where path=%s", r["path"])
        except Exception as e:
            log.warning("file delete failed, will retry: %s", type(e).__name__)
