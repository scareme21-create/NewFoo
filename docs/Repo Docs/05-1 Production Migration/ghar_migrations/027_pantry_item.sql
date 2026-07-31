-- 027 | pantry_item (per-household; OFF engine path)  (Tenant, dormant)

create table pantry_item (
  id            uuid primary key default gen_random_uuid(),
  household_id  uuid references household(id) on delete cascade,
  app_user_id   uuid references app_user(id) on delete cascade,
  ingredient_id uuid not null references ingredient(id) on delete restrict,
  qty           numeric,  unit text,
  updated_at    timestamptz not null default now(),
  check (household_id is not null or app_user_id is not null)
);
create index idx_pantry_household on pantry_item(household_id);
create index idx_pantry_user on pantry_item(app_user_id);
create trigger trg_pantry_upd before update on pantry_item for each row execute function set_updated_at();
