-- 009 | App user (Tenant, PII)

create table app_user (
  id           uuid primary key default gen_random_uuid(),   -- in prod = Supabase auth.users.id
  handle       text unique,
  display_name text,
  locale       text,
  is_deleted   boolean not null default false,
  deleted_at   timestamptz,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now()
);
create trigger trg_app_user_upd before update on app_user for each row execute function set_updated_at();
