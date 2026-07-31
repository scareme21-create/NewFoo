-- 023 | dish_macro (full nutrition vector; empty until sourced)  (Global, dormant)

create table dish_macro (
  dish_id       uuid primary key references dish(id) on delete cascade,
  serving_basis text,                          -- per_serving | per_100g
  calories      numeric,
  protein_g     numeric,  fibre_g numeric,  fat_g numeric,
  carbs_g       numeric,  sugar_g numeric,  sodium_mg numeric,
  source        text,     macro_version text,
  updated_at    timestamptz not null default now()
);
create trigger trg_dish_macro_upd before update on dish_macro for each row execute function set_updated_at();
