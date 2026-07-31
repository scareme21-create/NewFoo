-- 010 | Household + membership (Tenant, dormant in v1)

create table household (
  id          uuid primary key default gen_random_uuid(),
  name        text,
  created_by  uuid references app_user(id) on delete set null,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);
create trigger trg_household_upd before update on household for each row execute function set_updated_at();

create table household_member (
  app_user_id  uuid primary key references app_user(id) on delete cascade,  -- 1 household per user
  household_id uuid not null references household(id) on delete cascade,
  role         text not null default 'decider',
  joined_at    timestamptz not null default now()
);
create index idx_hh_member_household on household_member(household_id);
