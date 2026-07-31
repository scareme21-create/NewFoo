-- 004 | Dish (catalogue core)  (Global)

create table dish (
  id               uuid primary key default gen_random_uuid(),
  slug             text unique not null,
  name             text not null,
  short_description text,
  alternate_names  text[],
  image_folder     text,

  spice_level      int check (spice_level between 0 and 5),
  sweetness        int check (sweetness between 0 and 5),
  heaviness        int check (heaviness between 0 and 5),
  difficulty       text,  prep_mins     int,   cook_mins   int,   total_mins int,
  calories         int,   serving_size  text,
  primary_taste    text,  texture       text,  richness    text,
  mouthfeel        text,  aroma_profile text,  fermentation text,
  serving_temp     text,  weather_affinity text, cooking_method text,
  dish_category    text,

  hero_role        text,
  course_primary   text,
  course_all       text[],
  scope_tier       text,

  derived_diet      text,     diet_override      text,
  jain_compatible   boolean,  jain_override      boolean,
  vegan             boolean,  vegan_override     boolean,
  farali_compatible boolean,  farali_override    boolean,
  weaning_safe      boolean,  weaning_override   boolean,
  allergens_cache   uuid[],

  is_premium       boolean not null default false,
  is_active        boolean not null default true,
  catalogue_status text,
  source           text,     notes text,
  logic_version    text,

  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now()
);
create index idx_dish_active    on dish(is_active);
create index idx_dish_herorole  on dish(hero_role);
create index idx_dish_scope     on dish(scope_tier);
create index idx_dish_name_trgm on dish using gin (name gin_trgm_ops);
create trigger trg_dish_upd before update on dish for each row execute function set_updated_at();

comment on column dish.allergens_cache is
  'GENERATED (safety) - rebuilt by rebuild_allergen_cache; source of truth is ingredient_allergen. Do not hand-edit.';
