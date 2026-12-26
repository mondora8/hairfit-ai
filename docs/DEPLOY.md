# Deployment

Two ways: everything on Vercel (option A), or Supabase, Railway and Vercel (option B).

# Option A: everything on Vercel

`vercel.json` runs the Next.js site and the backend container as one project, and calls the cleanup every 30 minutes.

1. Import the repository, leaving the root directory empty. In **Storage**, connect a **private** Blob store (adds
   `BLOB_READ_WRITE_TOKEN`) and a Postgres database such as Neon (adds `DATABASE_URL`).
2. Set these variables, then redeploy:

| Variable | Value |
|---|---|
| `APP_SECRET`, `CRON_SECRET` | a separate `openssl rand -hex 32` for each |
| `STORAGE_MODE` | `vercel_blob` |
| `WORKER_MODE` | `request` |
| `AUTH_MODE` | `local` |
| `ALLOWED_ORIGINS` | your site's address |
| `TRUSTED_PROXY_HOPS` | `1` |
| `TRYON_TIMEOUT_S` | `110`, so two attempts fit in the 300 second function limit |
| `TRYON_PROVIDER`, `TRYON_API_KEY` | see the README. Leave out to keep previews off |

What differs from an always-on server:

- Containers sleep between requests, so the open try-on page runs each preview. If the page closes before one starts, it starts when
  the page is opened again.
- Expired photos can't be opened from the moment they expire. The files are deleted at the next cleanup, up to 30 minutes later.
- `AUTH_MODE=local` has no email confirmation or password reset. Use Supabase auth if you need them.

# Option B: Supabase, Railway and Vercel

## 1. Supabase

1. Create a project. In **Authentication > URL Configuration**, set the site URL to your domain and add `https://your-domain/settings` as a redirect URL.
2. Set up your own SMTP sender. The built-in one is only for testing.
3. Note the project URL, anon (publishable) key, service role (secret) key, and the **session pooler** connection string.

The backend creates the tables and the private bucket the first time it starts. Row level security is on with no policies, so the
public Supabase API can't read any app table.

## 2. Backend on Railway

Create a service from this repository. `railway.json` points at `backend/Dockerfile`. Give it at least 1 GB of memory, and set:

| Variable | Value |
|---|---|
| `ENVIRONMENT` | `production` |
| `APP_SECRET` | output of `openssl rand -hex 32` |
| `DATABASE_URL` | Supabase session pooler string |
| `ALLOWED_ORIGINS` | your site's address |
| `AUTH_MODE`, `STORAGE_MODE` | `supabase` |
| `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY` | from step 1 |
| `TRYON_PROVIDER`, `TRYON_API_KEY`, `TRYON_PROVIDER_LABEL` | see the README |
| `TRUSTED_PROXY_HOPS` | `2` (Vercel, then Railway). See below |

Check `https://<backend>/api/health` returns `{"ok":true}`.

**Proxy hops.** Rate limits use the visitor's address from `X-Forwarded-For`, counted from the right. If the number is too low,
everyone shares one limit. If it is too high, visitors can fake their address. After deploying, confirm that two devices
on different networks get separate limits. Someone calling the backend directly skips one hop, so the per-account and
site-wide limits remain the real spending protection.

## 3. Frontend on Vercel

Import the repository, set the root directory to `frontend` (this skips the root `vercel.json`), and add `BACKEND_URL=https://<backend>`. The address is fixed at build
time, so redeploy after changing it. The camera only works over HTTPS, which Vercel provides.

## 4. Before launch

- Set a spending limit with the image model provider as well as `GLOBAL_TRYONS_PER_DAY`.
- Try previews with a range of consenting people, hair textures and phones.
- Get legal review of `/privacy` and `/terms`, add your contact details, and check your providers' data terms.
- Add error monitoring. Logs hold error types and job ids, never images or links.

## Retention

Expired photos, analyses and previews are deleted every five minutes while the backend runs (every 30 minutes in option A). Failed file deletions are kept in
`file_deletions` and retried. Default 24 hours (`RETENTION_HOURS`); people can choose 1 hour to 30 days. Database backups follow
your Supabase plan's own retention.
