-- 024 | canonical_recipe (founder-authored per dish)  (Global, dormant/authorable)

create table canonical_recipe (
  dish_id      uuid primary key references dish(id) on delete cascade,
  steps        jsonb,
  ingredients  jsonb,
  prep_notes   text,
  yield        text,
  version      text,
  updated_at   timestamptz not null default now()
);
create trigger trg_canon_recipe_upd before update on canonical_recipe for each row execute function set_updated_at();
