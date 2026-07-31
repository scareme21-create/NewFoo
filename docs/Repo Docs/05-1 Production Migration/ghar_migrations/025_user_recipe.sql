-- 025 | user_recipe (private; image or text)  (Tenant, dormant)

create table user_recipe (
  id           uuid primary key default gen_random_uuid(),
  app_user_id  uuid not null references app_user(id) on delete cascade,
  dish_id      uuid references dish(id) on delete set null,
  title        text,
  body_text    text,
  format       text check (format is null or format in ('text','image','both')),
  is_deleted   boolean not null default false,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now()
);
create index idx_userrecipe_user on user_recipe(app_user_id);
create trigger trg_user_recipe_upd before update on user_recipe for each row execute function set_updated_at();
