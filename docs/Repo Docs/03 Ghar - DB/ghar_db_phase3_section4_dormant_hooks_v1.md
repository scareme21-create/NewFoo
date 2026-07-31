# Ghar DB — Phase 3 Architecture · Section 4 of 4: Dormant Hooks & Peripheral Surfaces

*Final section: (1) Global core -> (2) Tenant + theta -> (3) Event stream -> **(4) Dormant hooks**. These tables are designed now and built empty (or lightly used), so their features drop in later with no restructure. Each is off the v1 recommendation hot-path. Target: Postgres / Supabase.*

*Status: DRAFT for review. Completes the schema. Builds on Sections 1-3.*

---

## 4.0 What belongs here and why

Phase 2 locked a set of "design-for-now, build-later" features. Creating their tables empty now costs almost nothing; retrofitting them onto a live DB with real data later costs migrations + backfills + risk. This section is that insurance. **Exception - device/notification (F18):** explicitly NOT built (isolated, zero retrofit cost - the one thing deliberately deferred; see 4.10).

Active-in-v1 vs dormant flag is noted per table.

---

## 4.1 Ingredient substitution (within a dish)  *(Global, dormant)*  [F01]
```sql
create table ingredient_substitution (
  id              uuid primary key default gen_random_uuid(),
  dish_id         uuid not null references dish(id) on delete cascade,   -- scoped to THIS dish
  from_ingredient_id uuid not null references ingredient(id) on delete restrict,
  to_ingredient_id   uuid not null references ingredient(id) on delete restrict,
  reason          text,                    -- allergen | preference
  keeps_identity  boolean not null default true,   -- almond->cashew=true; prawn->fish would be a new dish (not here)
  note            text,
  is_active       boolean not null default true,
  created_at      timestamptz not null default now(),
  unique (dish_id, from_ingredient_id, to_ingredient_id)
);
create index idx_ingsub_dish on ingredient_substitution(dish_id);
```
*The almond->cashew "clear the allergen, keep the dish" mechanism. Scoped to the dish (a swap valid in paneer gravy is not globally valid). `keeps_identity` guards the line you drew: only identity-preserving swaps live here; identity-changing swaps (prawn->fish) are simply separate dishes. NO dish-variant table exists (that relationship is dish metadata, per Phase 2 R3.1). Populated later.*

---

## 4.2 Nutrition vector  *(Global, dormant - no data source yet)*  [F03]
```sql
create table dish_macro (
  dish_id       uuid primary key references dish(id) on delete cascade,
  serving_basis text,                      -- per_serving | per_100g
  calories      numeric,                   -- authoritative macro calories (dish.calories stays as the v1 coarse value)
  protein_g     numeric,  fibre_g numeric,  fat_g numeric,
  carbs_g       numeric,  sugar_g numeric,  sodium_mg numeric,
  source        text,     macro_version text,
  updated_at    timestamptz not null default now()
);
```
*Empty until a macro data source is found (Phase 2 SP-F11). Unblocks the Q15 Protein Calculator / Into Fitness accuracy and macro-based calorie filtering. Until then the engine uses the coarse `dish.calories` + the diet+category protein-proxy. Dish_ingredient.qty (Section 1) is the other half of a future computed-macro path.*

---

## 4.3 Recipes - canonical + private  *(canonical=Global; private=Tenant; both dormant)*  [F25 / F16]
```sql
create table canonical_recipe (          -- founder-authored "the" recipe per dish
  dish_id      uuid primary key references dish(id) on delete cascade,
  steps        jsonb,                     -- ordered steps
  ingredients  jsonb,                     -- qty-bearing list (can seed dish_ingredient.qty)
  prep_notes   text,
  yield        text,
  version      text,
  updated_at   timestamptz not null default now()
);

create table user_recipe (               -- a user's OWN recipe: image OR text, personal
  id           uuid primary key default gen_random_uuid(),
  app_user_id  uuid not null references app_user(id) on delete cascade,
  dish_id      uuid references dish(id) on delete set null,   -- optional link to a catalogue dish
  title        text,
  body_text    text,                      -- text form
  format       text,                      -- text | image | both
  is_deleted   boolean not null default false,   -- soft-delete (restorable)
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now()
);
create index idx_userrecipe_user on user_recipe(app_user_id);
```
*Canonical recipe you may start authoring anytime; user private recipes are dormant until the diary ships. Images for either live in `media_asset` (4.9). Social sharing of user recipes is gated to a possible future social stage (F19) - not built. On account deletion, user_recipe is hard-deleted (PII).*

---

## 4.4 Pantry  *(Tenant, per-household, dormant, OFF engine path)*  [F23]
```sql
create table pantry_item (
  id           uuid primary key default gen_random_uuid(),
  household_id uuid references household(id) on delete cascade,   -- per-household (falls back to owner user if solo)
  app_user_id  uuid references app_user(id) on delete cascade,     -- owner when no household
  ingredient_id uuid not null references ingredient(id) on delete restrict,
  qty          numeric,  unit text,
  updated_at   timestamptz not null default now(),
  check (household_id is not null or app_user_id is not null)
);
create index idx_pantry_household on pantry_item(household_id);
create index idx_pantry_user on pantry_item(app_user_id);
```
*Per-household kitchen inventory (Phase 2 R3.5). Explicitly does NOT feed recommendations (your call). Cross-referenced against grocery lists only. Built with Grocery at v3.*

---

## 4.5 Grocery list  *(Tenant, dormant)*  [F22]
```sql
create table grocery_list (
  id           uuid primary key default gen_random_uuid(),
  household_id uuid references household(id) on delete cascade,
  app_user_id  uuid references app_user(id) on delete cascade,
  title        text,
  date_from    date,  date_to date,        -- the plan window it was built from
  created_at   timestamptz not null default now()
);
create table grocery_list_item (
  id            uuid primary key default gen_random_uuid(),
  grocery_list_id uuid not null references grocery_list(id) on delete cascade,
  ingredient_id uuid references ingredient(id) on delete set null,
  free_text     text,                      -- for manual additions not in the ingredient table
  qty           numeric,  unit text,
  is_checked    boolean not null default false,
  source_meal_plan_entry_id uuid,          -- provenance: which planned meal contributed this (soft ref)
  created_at    timestamptz not null default now()
);
create index idx_grocitem_list on grocery_list_item(grocery_list_id);
```
*Derived from FINALIZED meal_plan_entry rows -> aggregate the dishes' ingredients (dish_ingredient) -> list. Editable after generation (check off, add free_text). Because carbs are dishes (Section 2), the attached carb's ingredients aggregate automatically. Built at v3.*

---

## 4.6 Family voting  *(Tenant, dormant, needs households)*  [F24]
```sql
create table meal_plan_vote (
  id            uuid primary key default gen_random_uuid(),
  household_id  uuid not null references household(id) on delete cascade,
  plan_date     date not null,
  meal_slot_id  uuid not null references meal_slot(id) on delete restrict,
  dish_id       uuid not null references dish(id) on delete restrict,   -- candidate being voted on
  voter_user_id uuid not null references app_user(id) on delete cascade,
  vote          int not null,             -- e.g. +1 / -1, or 1-5
  created_at    timestamptz not null default now(),
  unique (household_id, plan_date, meal_slot_id, dish_id, voter_user_id)
);
create index idx_vote_slot on meal_plan_vote(household_id, plan_date, meal_slot_id);
```
*Members vote on candidate dishes for a slot; the decider finalizes the winner into meal_plan_entry (chosen_by). Rides the meal-plan backbone; needs household_member (Section 2). Built at v3 with the household feature.*

---

## 4.7 Cooking diary  *(Tenant, dormant)* - the COOKED hard signal  [F25]
```sql
create table cooking_diary_entry (
  id               uuid primary key default gen_random_uuid(),
  app_user_id      uuid not null references app_user(id) on delete cascade,
  dish_id          uuid references dish(id) on delete set null,      -- what was cooked (optional if fully custom)
  meal_plan_entry_id uuid,                  -- optional link to the plan it fulfils (soft ref)
  user_recipe_id   uuid references user_recipe(id) on delete set null,
  cooked_on        date not null,
  notes            text,
  is_deleted       boolean not null default false,   -- soft-delete
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now()
);
create index idx_diary_user_date on cooking_diary_entry(app_user_id, cooked_on desc);
```
*"What I actually cooked", with photos (media_asset) + optional recipe -> becomes the user's recipe book. Writing a diary entry emits a `signal_event(event_source=cooked)` = the HARD signal (Section 3) and sets meal_plan_entry.state=cooked. Until this ships (v3), the latest `selection` = assumed-cooked. On account deletion: entry hard-deleted, photos hard-deleted, the de-identified cooked signal_event retained.*

---

## 4.8 Festive collection  *(Global, dormant)* - campaign, not calendar  [F09]
```sql
create table collection (
  id          uuid primary key default gen_random_uuid(),
  slug        text unique not null,
  name        text not null,               -- 'Diwali Sweets 2026'
  description text,
  starts_on   date,  ends_on date,          -- campaign window (manual, no panchang)
  is_active   boolean not null default false,
  created_at  timestamptz not null default now()
);
create table collection_dish (
  collection_id uuid not null references collection(id) on delete cascade,
  dish_id       uuid not null references dish(id) on delete restrict,
  display_order int not null default 0,
  primary key (collection_id, dish_id)
);
```
*Manually-launched curated collection surfaced as marketing (Phase 2: festive-as-campaign, no calendar/panchang, no D7 observance inference). Does NOT touch the recommendation engine's core tables - it's a parallel curated surface. Trivial; can be built whenever a campaign is wanted.*

---

## 4.9 Media assets  *(v1-ACTIVE for dish images; dormant for user media)*  [F16]
```sql
create table media_asset (
  id                 uuid primary key default gen_random_uuid(),
  owner_type         text not null,        -- dish | user_recipe | diary | user
  owner_id           uuid not null,        -- soft ref to the owning row (polymorphic)
  cloudinary_public_id text not null,
  url                text,
  kind               text,                 -- hero | thumb | step | user_photo
  display_order      int not null default 0,
  created_at         timestamptz not null default now()
);
create index idx_media_owner on media_asset(owner_type, owner_id);
```
*One media model for all image needs (Phase 2 R3.3 / F16). **dish images are v1-active** (1:N per dish - "1 now, 3-4 later" needs no migration, just more rows); user_recipe images, diary photos, and user profile photos are dormant until those features ship. Polymorphic `owner_type`+`owner_id` avoids a separate image table per entity. On account deletion, user-owned media (recipe/diary/user) is hard-deleted; dish media is global and untouched.*

*Note: `dish.image_folder` (Section 1) remains as the Cloudinary base/folder pointer; `media_asset` holds the individual image records. Seed dish hero images into media_asset in v1.*

---

## 4.10 Deliberately NOT built (per Phase 2)  [F18 + dropped]
- **device / notification tables (F18)** - isolated, zero retrofit cost; added when push targeting is built post-MVP. Shape when needed: `device(app_user_id, platform, push_token, last_seen)` + `notification_pref(app_user_id, category, opt_in)`.
- **Dropped entirely:** dish-variant link table (metadata instead), seasonal-produce/pricing feeds (F08), guest-mode schema (F06), panchang/calendar auto-service.
- **Standard business tables (later, no RE impact):** subscriptions/entitlements (F10), ad placement (F11), referral (F12) - conventional shapes, added when monetization is built.

---

## 4.11 Section-4 governance annotations

| Table | Class | Active? | Delete policy | Feeds engine? |
|---|---|---|---|---|
| ingredient_substitution | Global | dormant | is_active retire | no (display/swap only) |
| dish_macro | Global | dormant (no source) | supersede by version | v2 (Q15 macro modes) |
| canonical_recipe | Global | authorable anytime | supersede | no |
| user_recipe | Tenant | dormant | soft-delete; hard on account deletion | no |
| pantry_item | Tenant | dormant (v3) | cascade w/ owner | NO (explicit) |
| grocery_list(+item) | Tenant | dormant (v3) | cascade | no |
| meal_plan_vote | Tenant | dormant (v3) | cascade | no |
| cooking_diary_entry | Tenant | dormant (v3) | soft-delete; hard on deletion; cooked signal retained | YES via cooked signal_event (v3 hard signal) |
| collection(+dish) | Global | buildable anytime | is_active retire | no (parallel surface) |
| media_asset | Global/Tenant | **v1-active (dish)** / dormant (user) | dish untouched; user media hard-deleted | no |

---

## 4.12 Migration order (continues 001-020)
```
021_media_asset             (v1-active for dish images)
022_ingredient_substitution
023_dish_macro
024_canonical_recipe
025_user_recipe
026_collection              (collection, collection_dish)
027_pantry_item
028_grocery                 (grocery_list, grocery_list_item)
029_meal_plan_vote
030_cooking_diary_entry
```

---

## 4.13 Decisions locked in this section
1. **ingredient_substitution scoped to dish, `keeps_identity` flag** - only identity-preserving swaps; identity-changing = separate dishes; no variant table.
2. **dish_macro as a separate 1:1 table, empty now** - keeps the coarse `dish.calories` working; full vector drops in when sourced.
3. **Recipe split: canonical (Global) vs user_recipe (Tenant)** - different ownership/lifecycle; images via media_asset.
4. **Polymorphic media_asset, dish-images active in v1** - one media model; 1->4 dish images needs no migration.
5. **Grocery aggregates dish ingredients (incl. the carb-dish)** - enabled by carbs-are-dishes (Section 2).
6. **device/notification deliberately deferred** - the one zero-retrofit-cost exception.

*Schema complete (Sections 1-4). Next: Phase 4 - Validation (stress-test at 500 / 5k / 50k / 500k dishes and up to 5M users; bottleneck review; index/partition adequacy).*
