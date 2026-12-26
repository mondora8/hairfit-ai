-- HAIRFIT AI schema. Runs on Supabase or plain Postgres 15+.
-- Only the backend's database role reads or writes these tables. Row level security is on with no
-- policies, so Supabase's public anon/authenticated API roles can see nothing here.

create table if not exists users (
  id uuid primary key,                      -- Supabase auth user id when AUTH_MODE=supabase
  email text,
  is_guest boolean not null default false,
  preferences jsonb not null default '{}',
  retention_hours int check (retention_hours between 1 and 720),
  created_at timestamptz not null default now(),
  last_seen_at timestamptz not null default now()
);
create unique index if not exists users_email_key on users (lower(email)) where email is not null;

-- Used only when AUTH_MODE=local (development, tests, self-hosting without Supabase Auth).
create table if not exists local_credentials (
  user_id uuid primary key references users(id) on delete cascade,
  password_hash text not null
);

create table if not exists photo_sessions (
  id uuid primary key,
  user_id uuid not null references users(id) on delete cascade,
  photo_path text not null,
  width int not null,
  height int not null,
  status text not null default 'uploaded' check (status in ('uploaded','analysed','failed')),
  error text,
  consent_version text not null,
  consent_at timestamptz not null,
  tryon_consent_at timestamptz,
  tryon_consent_provider text,
  created_at timestamptz not null default now(),
  expires_at timestamptz not null
);
create index if not exists photo_sessions_user on photo_sessions (user_id, created_at desc);
create index if not exists photo_sessions_expiry on photo_sessions (expires_at);

-- Derived ratios only. Raw facial landmarks are never stored.
create table if not exists face_analyses (
  session_id uuid primary key references photo_sessions(id) on delete cascade,
  measurements jsonb not null,
  hair jsonb not null,
  face_shape text not null,
  shape_probabilities jsonb not null,
  confidence real not null,
  uncertain boolean not null,
  warnings jsonb not null default '[]',
  confirmed jsonb not null default '{}',    -- details the user confirmed or corrected
  created_at timestamptz not null default now()
);

create table if not exists hairstyles (
  slug text primary key,
  name text not null,
  audience text not null default 'men',     -- later phases add other audiences without a schema change
  category text not null,
  description text not null,
  reference_image text not null,
  reference_kind text not null default 'illustration' check (reference_kind in ('photo','illustration')),
  reference_credit jsonb,
  metadata jsonb not null,
  active boolean not null default true,
  sort int not null default 0
);

create table if not exists recommendations (
  session_id uuid not null references photo_sessions(id) on delete cascade,
  hairstyle_slug text not null references hairstyles(slug),
  rank int not null,
  score real not null,
  breakdown jsonb not null,
  explanation text not null,
  created_at timestamptz not null default now(),
  primary key (session_id, hairstyle_slug)
);

create table if not exists try_on_jobs (
  id uuid primary key,
  session_id uuid not null references photo_sessions(id) on delete cascade,
  user_id uuid not null references users(id) on delete cascade,
  hairstyle_slug text not null references hairstyles(slug),
  options jsonb not null default '{}',
  status text not null default 'queued' check (status in ('queued','running','succeeded','failed')),
  stage text not null default 'queued',
  attempts int not null default 0,
  output_path text,
  quality jsonb,
  error_code text,
  error text,
  created_at timestamptz not null default now(),
  started_at timestamptz,
  finished_at timestamptz
);
create index if not exists try_on_jobs_queue on try_on_jobs (created_at) where status = 'queued';
create index if not exists try_on_jobs_session on try_on_jobs (session_id, created_at desc);

create table if not exists saved_styles (
  id uuid primary key,
  user_id uuid not null references users(id) on delete cascade,
  hairstyle_slug text not null references hairstyles(slug),
  preview_path text,                        -- the user's own copy; kept until they delete it
  source_job_id uuid,
  options jsonb not null default '{}',
  created_at timestamptz not null default now()
);
create unique index if not exists saved_styles_plain on saved_styles (user_id, hairstyle_slug) where preview_path is null;
create unique index if not exists saved_styles_job on saved_styles (user_id, source_job_id) where source_job_id is not null;

-- Fixed-window counters for rate limits and the daily generation ceiling.
create table if not exists rate_counters (
  key text not null,
  window_start timestamptz not null,
  count int not null default 0,
  primary key (key, window_start)
);

-- Files whose database row is gone but whose storage delete still has to succeed.
create table if not exists file_deletions (
  path text primary key,
  queued_at timestamptz not null default now()
);

do $$
declare t text;
begin
  foreach t in array array['users','local_credentials','photo_sessions','face_analyses','hairstyles',
    'recommendations','try_on_jobs','saved_styles','rate_counters','file_deletions'] loop
    execute format('alter table %I enable row level security', t);
  end loop;
end $$;
