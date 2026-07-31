-- 030 | cooking_diary_entry (the v3 COOKED hard signal source)  (Tenant, dormant)

create table cooking_diary_entry (
  id               uuid primary key default gen_random_uuid(),
  app_user_id      uuid not null references app_user(id) on delete cascade,
  dish_id          uuid references dish(id) on delete set null,
  meal_plan_entry_id uuid,                     -- soft ref
  user_recipe_id   uuid references user_recipe(id) on delete set null,
  cooked_on        date not null,
  notes            text,
  is_deleted       boolean not null default false,
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now()
);
create index idx_diary_user_date on cooking_diary_entry(app_user_id, cooked_on desc);
create trigger trg_diary_upd before update on cooking_diary_entry for each row execute function set_updated_at();
