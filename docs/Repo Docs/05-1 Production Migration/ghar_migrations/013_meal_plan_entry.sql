-- 013 | Meal-plan backbone (Tenant); SELECTED live in v1

create table meal_plan_entry (
  id             uuid primary key default gen_random_uuid(),
  app_user_id    uuid not null references app_user(id) on delete cascade,
  household_id   uuid references household(id) on delete set null,

  plan_date      date not null,
  meal_slot_id   uuid not null references meal_slot(id) on delete restrict,

  plate_type     text not null,                   -- pair | single | standalone
  hero_dish_id   uuid not null references dish(id) on delete restrict,
  pair_dish_id   uuid references dish(id) on delete restrict,
  support_carb_dish_id uuid references dish(id) on delete restrict,

  state          text not null,                   -- recommended | selected | cooked
  chosen_by      uuid references app_user(id) on delete set null,
  source_recommendation_id uuid,                  -- soft ref to a rec plate (no FK)

  rating         int check (rating between 1 and 5),
  rated_at       timestamptz,

  selected_at    timestamptz,
  cooked_at      timestamptz,
  created_at     timestamptz not null default now(),
  updated_at     timestamptz not null default now(),

  constraint chk_mpe_state check (state in ('recommended','selected','cooked')),
  constraint chk_mpe_plate check (plate_type in ('pair','single','standalone')),
  unique (app_user_id, plan_date, meal_slot_id)
);
create index idx_mpe_user_date on meal_plan_entry(app_user_id, plan_date);
create index idx_mpe_state     on meal_plan_entry(state);
create index idx_mpe_hero      on meal_plan_entry(hero_dish_id);
create trigger trg_mpe_upd before update on meal_plan_entry for each row execute function set_updated_at();
