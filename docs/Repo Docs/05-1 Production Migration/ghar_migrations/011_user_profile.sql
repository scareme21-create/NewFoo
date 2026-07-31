-- 011 | User profile (derived theta) + allergen truth  (Derived + Tenant)

create table user_profile (
  app_user_id      uuid primary key references app_user(id) on delete cascade,

  home_state       text,
  current_city     text,
  region           text,

  diet             text,
  meat_exclusions  text[],
  is_jain          boolean not null default false,
  veg_days         int[],
  weaning_present  boolean not null default false,
  spice_ceiling    int,
  texture_floor    text,
  heaviness_ceiling int,
  allergens_cache  uuid[],

  income_band      text,
  blend            numeric(5,4) check (blend is null or blend between 0 and 1),
  adventurousness  numeric(5,4) check (adventurousness is null or adventurousness between 0 and 1),
  time_route       text check (time_route is null or time_route in ('SIMPLIFY','DELEGATE','OUTSOURCE')),
  effort_ceiling   numeric(5,4) check (effort_ceiling is null or effort_ceiling between 0 and 1),
  variety_pressure numeric(5,4) check (variety_pressure is null or variety_pressure between 0 and 1),
  batch_posture    boolean,

  theta            jsonb not null default '{}'::jsonb,

  onboarding_raw           jsonb not null default '{}'::jsonb,
  onboarding_version       text,
  logic_version            text,
  calibration_completed_at timestamptz,

  computed_at      timestamptz not null default now(),
  updated_at       timestamptz not null default now()
);
create trigger trg_user_profile_upd before update on user_profile for each row execute function set_updated_at();

create table user_allergen (
  app_user_id uuid not null references app_user(id) on delete cascade,
  allergen_id uuid not null references allergen(id) on delete restrict,
  primary key (app_user_id, allergen_id)
);

comment on column user_profile.allergens_cache is
  'GENERATED (safety) - rebuilt by rebuild_allergen_cache from user_allergen. Do not hand-edit.';
