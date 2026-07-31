-- 002 | Reference: cuisine hierarchy, meal slots, tags, allergens  (Global)

create table cuisine_group (
  id            uuid primary key default gen_random_uuid(),
  slug          text unique not null,
  name          text not null,
  display_name  text not null,
  display_order int  not null default 0,
  description   text,
  zone          text,
  is_active     boolean not null default true,
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now()
);
create trigger trg_cuisine_group_upd before update on cuisine_group for each row execute function set_updated_at();

create table cuisine (
  id                uuid primary key default gen_random_uuid(),
  slug              text unique not null,
  name              text not null,
  display_name      text not null,
  cuisine_group_id  uuid not null references cuisine_group(id) on delete restrict,
  parent_cuisine_id uuid references cuisine(id) on delete restrict,
  state_origin      text,
  description       text,
  tier              text,
  is_user_facing    boolean not null default true,
  is_active         boolean not null default true,
  created_at        timestamptz not null default now(),
  updated_at        timestamptz not null default now()
);
create index idx_cuisine_group  on cuisine(cuisine_group_id);
create index idx_cuisine_parent on cuisine(parent_cuisine_id);
create trigger trg_cuisine_upd before update on cuisine for each row execute function set_updated_at();

create table meal_slot (
  id            uuid primary key default gen_random_uuid(),
  slug          text unique not null,
  display_name  text not null,
  display_order int not null,
  is_active     boolean not null default true
);

create table tag (
  id             uuid primary key default gen_random_uuid(),
  slug           text unique not null,
  category       text not null,
  value          text not null,
  display_value  text,
  tier           text,
  is_user_facing boolean not null default true,
  description    text,
  is_active      boolean not null default true,
  created_at     timestamptz not null default now(),
  updated_at     timestamptz not null default now(),
  unique (category, value)
);
create trigger trg_tag_upd before update on tag for each row execute function set_updated_at();

create table allergen (
  id           uuid primary key default gen_random_uuid(),
  slug         text unique not null,
  display_name text not null,
  is_active    boolean not null default true
);
