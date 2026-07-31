-- 026 | collection + collection_dish (festive campaigns; manual, no calendar)  (Global, dormant)

create table collection (
  id          uuid primary key default gen_random_uuid(),
  slug        text unique not null,
  name        text not null,
  description text,
  starts_on   date,  ends_on date,
  is_active   boolean not null default false,
  created_at  timestamptz not null default now()
);
create table collection_dish (
  collection_id uuid not null references collection(id) on delete cascade,
  dish_id       uuid not null references dish(id) on delete restrict,
  display_order int not null default 0,
  primary key (collection_id, dish_id)
);
