import json
from pathlib import Path

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from .config import ROOT, settings

_pool: ConnectionPool | None = None


def pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        # prepare_threshold=None keeps this working behind Supabase's transaction pooler
        _pool = ConnectionPool(settings().database_url, min_size=1, max_size=10, timeout=10,
                               check=ConnectionPool.check_connection,  # connections die while a serverless instance sleeps
                               kwargs={"row_factory": dict_row, "prepare_threshold": None}, open=True)
    return _pool


def close():
    global _pool
    if _pool:
        _pool.close()
        _pool = None


def q(sql: str, *args) -> list[dict]:
    with pool().connection() as c:
        cur = c.execute(sql, args)
        return cur.fetchall() if cur.description else []


def one(sql: str, *args) -> dict | None:
    rows = q(sql, *args)
    return rows[0] if rows else None


J = Jsonb


def migrate():
    folder = ROOT.parent / "supabase" / "migrations"
    if not folder.exists():
        folder = ROOT / "migrations"  # location inside the Docker image
    with pool().connection() as c:
        c.execute("create table if not exists schema_migrations (name text primary key, applied_at timestamptz default now())")
        c.execute("alter table schema_migrations enable row level security")
        c.execute("lock table schema_migrations in exclusive mode")
        done = {r["name"] for r in c.execute("select name from schema_migrations").fetchall()}
        for f in sorted(Path(folder).glob("*.sql")):
            if f.name not in done:
                c.execute(f.read_text())
                c.execute("insert into schema_migrations (name) values (%s)", (f.name,))


def seed_catalogue():
    styles = json.loads((ROOT / "data" / "hairstyles.json").read_text())
    credits_file = ROOT / "data" / "reference_photos.json"
    photos = json.loads(credits_file.read_text()) if credits_file.exists() else {}
    cols = {"slug", "name", "audience", "category", "description"}
    with pool().connection() as c:
        for i, s in enumerate(styles):
            photo = photos.get(s["slug"])
            c.execute(
                """insert into hairstyles (slug,name,audience,category,description,reference_image,reference_kind,reference_credit,metadata,sort)
                   values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                   on conflict (slug) do update set name=excluded.name, audience=excluded.audience, category=excluded.category,
                     description=excluded.description, reference_image=excluded.reference_image, reference_kind=excluded.reference_kind,
                     reference_credit=excluded.reference_credit, metadata=excluded.metadata, sort=excluded.sort, active=true""",
                (s["slug"], s["name"], s["audience"], s["category"], s["description"],
                 photo["file"] if photo else f"/styles/{s['slug']}.webp", "photo" if photo else "illustration",
                 J(photo["credit"]) if photo else None, J({k: v for k, v in s.items() if k not in cols}), i))
        c.execute("update hairstyles set active=false where not (slug = any(%s))", ([s["slug"] for s in styles],))
