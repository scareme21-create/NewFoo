-- 028 | grocery_list + grocery_list_item (from finalized meals)  (Tenant, dormant)

create table grocery_list (
  id           uuid primary key default gen_random_uuid(),
  household_id uuid references household(id) on delete cascade,
  app_user_id  uuid references app_user(id) on delete cascade,
  title        text,
  date_from    date,  date_to date,
  created_at   timestamptz not null default now()
);
create table grocery_list_item (
  id              uuid primary key default gen_random_uuid(),
  grocery_list_id uuid not null references grocery_list(id) on delete cascade,
  ingredient_id   uuid references ingredient(id) on delete set null,
  free_text       text,
  qty             numeric,  unit text,
  is_checked      boolean not null default false,
  source_meal_plan_entry_id uuid,              -- soft ref
  created_at      timestamptz not null default now()
);
create index idx_grocitem_list on grocery_list_item(grocery_list_id);
