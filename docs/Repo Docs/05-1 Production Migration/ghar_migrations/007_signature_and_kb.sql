-- 007 | Signature scores + Knowledge Base namespaces  (Config; structure frozen, data living)

create table signature_score (
  dish_id             uuid primary key references dish(id) on delete cascade,
  sig_score           numeric(4,3) not null check (sig_score >= 0 and sig_score <= 1),
  band                text,
  evidence_confidence text,
  coverage_confidence text,
  owner               text,
  method              text,
  review_state        text not null default 'draft',   -- draft | reviewed | approved
  kb_version          text not null,
  last_reviewed       date,
  updated_at          timestamptz not null default now()
);
create index idx_sig_review on signature_score(review_state);
create trigger trg_sig_upd before update on signature_score for each row execute function set_updated_at();

create table kb_region_slot_prior (
  id uuid primary key default gen_random_uuid(),
  zone text not null, meal_slot_id uuid references meal_slot(id),
  attribute text not null, boost numeric not null, usage_tags text[],
  kb_version text not null, evidence_confidence text, coverage_confidence text,
  last_reviewed date, is_active boolean not null default true
);

create table kb_comfort_hero (
  id uuid primary key default gen_random_uuid(),
  zone text not null, weather text not null,
  dish_id uuid references dish(id), hero_label text,
  kb_version text not null, evidence_confidence text, coverage_confidence text,
  last_reviewed date, is_active boolean not null default true
);

create table kb_community_prior (
  id uuid primary key default gen_random_uuid(),
  state text not null, zone text, diet_lean text, default_non_veg_cadence text,
  kb_version text not null, is_active boolean not null default true
);

create table kb_negative_prior (
  id uuid primary key default gen_random_uuid(),
  discouragement text not null, context text, action text, in_spine boolean,
  kb_version text not null, is_active boolean not null default true
);

create table kb_normalization (
  id uuid primary key default gen_random_uuid(),
  surface_token text not null, canonical_ingredient_id uuid references ingredient(id),
  norm_type text, kb_version text not null, is_active boolean not null default true
);

create table kb_season_window (
  id uuid primary key default gen_random_uuid(),
  season text not null, month_start int, month_end int, thermal_lean text,
  region_override text, kb_version text not null, is_active boolean not null default true
);
