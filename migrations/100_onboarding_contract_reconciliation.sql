-- 100 | Onboarding contract reconciliation (RFC-ONBOARD-001)
--
-- Additive profile-storage extension for the canonical 5-screen onboarding flow.
-- Frozen set is 001-031 (see Repo Docs ghar_migrations); feature migrations start at 100+
-- (numbering convention, locked). ALL changes here are additive (ADD COLUMN IF NOT EXISTS) —
-- no locked table is edited, no column is dropped/renamed. Safe to replay; idempotent.
--
-- Covers RFC-ONBOARD-001 §4 step 2:
--   (a) granular Jain elements   -> jain_exclusions       (GAP 2, COLLECT-ONLY; engine unchanged)
--   (b) is_vegan flag            -> is_vegan              (GAP 1; flag layered on veg, not a new diet enum member)
--   (c) age eldest/youngest      -> age_band_eldest / age_band_youngest (GAP 4)
--   (d) stored diet choice       -> diet_choice           (GAP 1; raw 5-value UI pick; `diet` stays the 3-value engine enum)

-- (b) Vegan flag — orthogonal to is_jain, both layered on diet='veg' at the filter layer.
alter table user_profile add column if not exists is_vegan boolean not null default false;

-- (a) Granular Jain restrictions — COLLECT-ONLY in v1. Stored for v2 per-element filtering;
--     the engine continues to use the strict jain_compatible flag (see RFC-ONBOARD-001 GAP 2).
--     Free-form-safe (text[]) by design — no CHECK, so the vocab can grow without a migration.
--     Expected tokens (v1 UI): 'potato','onion','garlic','mushroom','radish','all_root'.
alter table user_profile add column if not exists jain_exclusions text[];

-- (c) Age ranges — UI collects eldest + youngest bands (single/couple/flatmates populate eldest only,
--     or both equal). Normalized to the age-band representation D5 already consumes; D5 formulas unchanged.
alter table user_profile add column if not exists age_band_eldest  text;
alter table user_profile add column if not exists age_band_youngest text;

-- (d) Raw 5-value diet choice from the UI. `diet` remains the mapped 3-value engine enum
--     (Jain->veg+is_jain, Vegan->veg+is_vegan). Closed vocab -> CHECK (typo prevention, per DB hardening).
alter table user_profile add column if not exists diet_choice text;
do $$ begin
  if not exists (
    select 1 from pg_constraint where conname = 'user_profile_diet_choice_chk'
  ) then
    alter table user_profile add constraint user_profile_diet_choice_chk
      check (diet_choice is null or diet_choice in ('veg','eggetarian','non_veg','jain','vegan'));
  end if;
end $$;

comment on column user_profile.is_vegan is
  'RFC-ONBOARD-001 GAP1: vegan household flag. With is_jain, an orthogonal specialization of diet=veg. Engine A1 adds: if is_vegan, require dish.vegan=Y.';
comment on column user_profile.jain_exclusions is
  'RFC-ONBOARD-001 GAP2 (COLLECT-ONLY v1): per-element Jain restrictions captured from onboarding. v2 activation point — engine still uses strict jain_compatible in v1.';
comment on column user_profile.age_band_eldest is
  'RFC-ONBOARD-001 GAP4: eldest-member age band. Feeds existing D5 floors; D5 formulas unchanged.';
comment on column user_profile.age_band_youngest is
  'RFC-ONBOARD-001 GAP4: youngest-member age band (drives most-restrictive weaning/toddler floor). Feeds existing D5; D5 formulas unchanged.';
comment on column user_profile.diet_choice is
  'RFC-ONBOARD-001 GAP1: raw 5-value UI diet pick. `diet` stays the 3-value engine enum; jain/vegan map to veg + their flags.';
