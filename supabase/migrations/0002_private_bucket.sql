-- Private image bucket (Supabase only; skipped on plain Postgres).
do $$
begin
  if to_regclass('storage.buckets') is not null then
    insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
    values ('hairfit-private', 'hairfit-private', false, 10485760, array['image/jpeg'])
    on conflict (id) do update set public = false;
  end if;
end $$;
