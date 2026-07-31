-- 022 | ingredient_substitution (within-dish allergen/preference swap)  (Global, dormant)

create table ingredient_substitution (
  id                 uuid primary key default gen_random_uuid(),
  dish_id            uuid not null references dish(id) on delete cascade,
  from_ingredient_id uuid not null references ingredient(id) on delete restrict,
  to_ingredient_id   uuid not null references ingredient(id) on delete restrict,
  reason             text check (reason is null or reason in ('allergen','preference')),
  keeps_identity     boolean not null default true,
  note               text,
  is_active          boolean not null default true,
  created_at         timestamptz not null default now(),
  unique (dish_id, from_ingredient_id, to_ingredient_id)
);
create index idx_ingsub_dish on ingredient_substitution(dish_id);
