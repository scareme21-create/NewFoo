-- 003 | Ingredients + allergen mapping (direct + hidden-derivative)  (Global, safety)

create table ingredient (
  id                 uuid primary key default gen_random_uuid(),
  slug               text unique not null,
  name               text not null,
  display_name       text not null,
  category           text,
  diet_type          text,
  is_jain_compatible boolean not null default true,
  is_vegan           boolean not null default false,
  common_unit        text,
  is_common          boolean not null default false,
  is_active          boolean not null default true,
  description        text,
  created_at         timestamptz not null default now(),
  updated_at         timestamptz not null default now()
);
create trigger trg_ingredient_upd before update on ingredient for each row execute function set_updated_at();

create table ingredient_allergen (
  ingredient_id uuid not null references ingredient(id) on delete restrict,
  allergen_id   uuid not null references allergen(id)   on delete restrict,
  is_hidden     boolean not null default false,   -- true = derivative (e.g. hing -> wheat/gluten)
  note          text,
  created_at    timestamptz not null default now(),
  primary key (ingredient_id, allergen_id)
);
create index idx_ing_allergen_allergen on ingredient_allergen(allergen_id);
