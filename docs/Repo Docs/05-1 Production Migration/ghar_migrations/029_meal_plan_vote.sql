-- 029 | meal_plan_vote (family voting; needs households)  (Tenant, dormant)

create table meal_plan_vote (
  id            uuid primary key default gen_random_uuid(),
  household_id  uuid not null references household(id) on delete cascade,
  plan_date     date not null,
  meal_slot_id  uuid not null references meal_slot(id) on delete restrict,
  dish_id       uuid not null references dish(id) on delete restrict,
  voter_user_id uuid not null references app_user(id) on delete cascade,
  vote          int not null,
  created_at    timestamptz not null default now(),
  unique (household_id, plan_date, meal_slot_id, dish_id, voter_user_id)
);
create index idx_vote_slot on meal_plan_vote(household_id, plan_date, meal_slot_id);
