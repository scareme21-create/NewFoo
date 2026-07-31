# Ghar DB — Phase 3 Architecture · Section 2 of 4: Tenant + Derived Profile (theta)  [FINAL]

*Section 2 of 4: (1) Global/reference core -> **(2) Tenant + theta** -> (3) Event stream -> (4) Dormant hooks. Holds who the user is, the derived household profile the engine reads, and the meal-plan backbone (SELECTED live in v1). Keyed to USER (Round 1.3); household is a dormant grouping that lights up in Phase 3 with zero re-key. Target: Postgres / Supabase.*

*Status: FINAL (review closed). Incorporates the carb-modelling revision: carbs are DISHES; a separate sequence table holds order/relevance; meal_plan_entry references the carb dish.*

---

## 2.1 Identity

### app_user  *(Tenant, PII)*
```sql
create table app_user (
  id           uuid primary key,               -- = Supabase auth.users.id
  handle       text unique,                     -- optional; only if social (F19) ever arrives
  display_name text,
  locale       text,
  is_deleted   boolean not null default false,  -- soft-delete for recoverable actions
  deleted_at   timestamptz,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now()
);
```
*PII. On account deletion (Phase 2 B6): this row + profile + private recipes + diary photos + pantry + device tokens are HARD-deleted; behavioural events are anonymized (link severed), not destroyed. No slug (UUID only).*

### household  *(Tenant, dormant in v1)*  [F17]
```sql
create table household (
  id          uuid primary key default gen_random_uuid(),
  name        text,
  created_by  uuid references app_user(id) on delete set null,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);
```

### household_member  *(Tenant, dormant)* — single user <-> single household  [F17, F24]
```sql
create table household_member (
  app_user_id  uuid primary key references app_user(id) on delete cascade,  -- UNIQUE => at most one household per user
  household_id uuid not null references household(id) on delete cascade,
  role         text not null default 'decider',   -- decider | participant
  joined_at    timestamptz not null default now()
);
create index idx_hh_member_household on household_member(household_id);
```
*`app_user_id` as PK enforces the locked "single user <-> single household" rule. Empty in v1 (solo users have no household); Family Voting (F24) and household roll-up key off it in Phase 3. Because profile + events are user-keyed, turning this on requires no re-key.*

---

## 2.2 The derived profile (theta)

### user_profile  *(Derived + Tenant)* — STABLE theta + explicit constraints
```sql
create table user_profile (
  app_user_id      uuid primary key references app_user(id) on delete cascade,

  -- identity (Q3/Q4/D4)
  home_state       text,
  current_city     text,
  region           text,

  -- EXPLICIT hard constraints (Q5-Q10) => first-class typed columns (asked, safety, fast-filter)
  diet             text,          -- veg | eggetarian | non_veg
  meat_exclusions  text[],        -- no_beef | no_pork | ...
  is_jain          boolean not null default false,
  veg_days         int[],         -- standing veg-day schedule (0-6); session veg is request-context, not here
  weaning_present  boolean not null default false,
  spice_ceiling    int,           -- D5 most-restrictive-member floor
  texture_floor    text,          -- soft | none
  heaviness_ceiling int,
  allergens_cache  uuid[],        -- denormalized (see user_allergen); fast overlap vs dish.allergens_cache

  -- DERIVED controls (D1-D5) mirrored for query; full metadata lives in theta jsonb
  income_band      text,          -- D1
  blend            numeric,       -- D4
  adventurousness  numeric,       -- D3 (rho_disc source)
  time_route       text,          -- D2: SIMPLIFY | DELEGATE | OUTSOURCE
  effort_ceiling   numeric,       -- D2
  variety_pressure numeric,       -- D5
  batch_posture    boolean,       -- D5

  -- the metadata-complete theta contract (frozen D1-D7 s1.1): per-field
  -- {value, confidence, source, kind, stability, version, timestamp}
  theta            jsonb not null default '{}'::jsonb,

  -- provenance
  onboarding_raw       jsonb not null default '{}'::jsonb,   -- Q1-Q15 current answers
  onboarding_version   text,
  logic_version        text,        -- D-layer version that produced theta
  calibration_completed_at timestamptz,    -- 3x5 CSC done? (cell taps -> event stream, Section 3)

  computed_at      timestamptz not null default now(),
  updated_at       timestamptz not null default now()
);
```
Design notes:
- **Explicit constraints = columns; derived controls = columns + `theta` jsonb.** Constraints (Q5-Q10) are asked, safety-critical, confidence=1.0 - typed columns are their home (fast, safe filtering A1-A5). Derived controls (D1-D5) are mirrored as columns for convenience but their **metadata-complete record** (confidence/source/kind/stability/version/timestamp per the frozen contract) lives in `theta`. This avoids duplicating safety fields into jsonb while still honouring the full provenance contract for derived fields.
- **Current-state only** (Round 2.5): no theta history table; drift is reconstructable from the event log.
- **DYNAMIC theta NOT here** (Round 2.6): weather/active-modes/slot/effective-gain are computed per request and captured only in the event context snapshot (Section 3).
- **Household roll-up of constraints** is a Phase 3 concern; in v1 the profile is per-user and self-contained.

### user_allergen  *(Tenant)* — integrity source of truth for allergens_cache
```sql
create table user_allergen (
  app_user_id uuid not null references app_user(id) on delete cascade,
  allergen_id uuid not null references allergen(id) on delete restrict,
  primary key (app_user_id, allergen_id)
);
```
*Symmetric with dish-side: `user_allergen` is the FK-enforced truth; `user_profile.allergens_cache` is the denormalized array for the fast A3 overlap check, rebuilt on change. **Governance B8:** editing this MUST invalidate the user's top-7 cache immediately (safety).*

---

## 2.3 Support carbs — carbs are DISHES; a sequence table holds order/relevance

*Revised model: a carb (roti/rice/poori/paratha) is a real food item that already lives in the `dish` catalogue as a utility/support dish - it has ingredients, an image, and (later) macros. We do NOT duplicate it in a separate reference table. Instead, a thin sequence table declares which dishes are attachable as support-carbs and in what order; membership in that table IS what makes a dish a selectable carb. This lets the carb participate in Grocery (F22, aggregates its ingredients) and calorie/macro totals (F03) - which a plain text label could never do.*

### support_carb_sequence  *(Config/Global)* — the attachable-carb set + ordering (+ future context/relevance)
```sql
create table support_carb_sequence (
  id            uuid primary key default gen_random_uuid(),
  carb_dish_id  uuid not null references dish(id) on delete restrict,
  display_order int  not null,                 -- "move the most relevant to the top"
  context_type  text,                          -- null=global default; later: 'region' | 'liquid_hero_type'
  context_key   text,                          -- e.g. 'south' or 'sambar' when context_type set
  relevance     numeric,                       -- v2: learned per-context relevance (null in v1)
  is_active     boolean not null default true,
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now(),
  unique (carb_dish_id, context_type, context_key)
);
create index idx_carb_seq_order on support_carb_sequence(context_type, context_key, display_order);
```
*Seeds with the four carbs (as dish references), global context, display_order 1-4. Adding a carb = insert a row pointing at another dish (no code change). Reordering = change display_order. The frozen S4.4 carb-derivation rule (by liquid-hero type, else region) migrates here cleanly when you want it DB-editable rather than in config: add context rows. v2 can learn `relevance` per region/user like any other signal. Note: seeding assumes roti/rice/poori/paratha exist as dish rows; if any don't, they are added as proper dishes (they need images + macros anyway).*

---

## 2.4 The meal-plan backbone

### meal_plan_entry  *(Tenant)* — recommended -> selected -> cooked; SELECTED live in v1
```sql
create table meal_plan_entry (
  id             uuid primary key default gen_random_uuid(),
  app_user_id    uuid not null references app_user(id) on delete cascade,
  household_id   uuid references household(id) on delete set null,  -- nullable; dormant grouping

  plan_date      date not null,
  meal_slot_id   uuid not null references meal_slot(id) on delete restrict,

  -- the chosen PLATE (frozen model: <=2 heroes + floating carb)
  plate_type     text not null,                     -- pair | single | standalone
  hero_dish_id   uuid not null references dish(id) on delete restrict,   -- dry / single / standalone hero
  pair_dish_id   uuid references dish(id) on delete restrict,            -- liquid hero (pair only)
  support_carb_dish_id uuid references dish(id) on delete restrict,      -- editable default carb (a DISH); not scored

  -- lifecycle (Phase 2 B4 transition matrix)
  state          text not null,                     -- recommended | selected | cooked
  chosen_by      uuid references app_user(id) on delete set null,        -- which member (voting/decider, F24)
  source_recommendation_id uuid,                    -- optional link to sourcing rec plate (Section 3); null if search/browse

  -- rating = optional ATTRIBUTE, not a state (locked)
  rating         int check (rating between 1 and 5),
  rated_at       timestamptz,

  selected_at    timestamptz,
  cooked_at      timestamptz,
  created_at     timestamptz not null default now(),
  updated_at     timestamptz not null default now(),

  unique (app_user_id, plan_date, meal_slot_id)      -- one current plan per slot per day
);
create index idx_mpe_user_date on meal_plan_entry(app_user_id, plan_date);
create index idx_mpe_state     on meal_plan_entry(state);
create index idx_mpe_hero      on meal_plan_entry(hero_dish_id);
```
Design notes:
- **`support_carb_dish_id` is a FK to a dish** (the carb), not free text and not a separate carb-reference - so the chosen carb contributes to grocery lists and calorie totals. The *selectable set and order* come from `support_carb_sequence`.
- **Current-state row per (user, date, slot).** The *trail* of re-selections (partial-affirmative signal, Round 3 2c) lives in the **event stream** (Section 3); this row holds the latest. Re-selecting upserts this row AND emits a `selection` event.
- **SELECTED live in v1** (Round 3 2b): absent Cooking Diary, latest selection = assumed-cooked = primary soft signal.
- **`source_recommendation_id` nullable** (Round 3 2): a dish reached via Search/browse can be selected/cooked without ever being recommended.
- **Plate as explicit hero/pair columns** matches the frozen <=2-hero model; carb floats. (If plates ever exceed 2 heroes, this becomes a junction - not expected.)
- **State transitions enforced in application logic** against the B4 matrix; a DB CHECK constrains allowed values; a trigger can promote enforcement to the data layer later if multiple writers appear.

---

## 2.5 Section-2 governance annotations

| Table | Class | Delete policy | Integrity | Cache | Failure |
|---|---|---|---|---|---|
| app_user | Tenant (PII) | soft-delete; hard-delete on account deletion | children cascade/anonymize per B6 | - | - |
| household, household_member | Tenant (dormant) | cascade with household | app_user_id unique (1:1) | - | - |
| user_profile | Derived+Tenant | cascade with user; hard-delete PII on account deletion | FK to app_user | theta STABLE cached (B8); invalidate on edit | if theta missing -> recompute from onboarding_raw before serving |
| user_allergen | Tenant (safety) | cascade with user | FK RESTRICT to allergen | edit invalidates top-7 (B8 safety rule) | - |
| support_carb_sequence | Config/Global | is_active retire; supersede order | FK RESTRICT to dish | cache with catalogue; invalidate on edit | empty -> fall back to config S4.4 carb rule |
| meal_plan_entry | Tenant | cascade with user; anonymize on account deletion (retain de-identified signal) | FK RESTRICT to dish/slot | - | illegal state transition rejected (app layer) |

---

## 2.6 Migration order (this section, continues Section 1's 001-008)
```
009_app_user
010_household              (household, household_member)   -- created now, empty until Phase 3
011_user_profile          (user_profile, user_allergen)
012_support_carb_sequence
013_meal_plan_entry
```

---

## 2.7 Decisions locked in this section (rationale record)

1. **theta storage = split.** Hard constraints as typed columns (safe, fast, filter-critical); derived controls mirrored as columns + full per-field metadata in a `theta` jsonb. Rejected all-jsonb (buries safety fields, unindexable) and all-columns (~140 rigid columns needing migrations).
2. **Plate = explicit columns** (`hero_dish_id` + optional `pair_dish_id` + `support_carb_dish_id`). Rejected an arbitrary-dishes junction - matches the frozen <=2-hero model, no join, contained migration if the model ever changes.
3. **State-transition enforcement = app layer** (DB guards allowed values via CHECK). Rejected a DB trigger now - triggers are invisible logic, costlier to debug/change for a solo maintainer; promote to a trigger only if multiple writers appear.
4. **Carbs = dishes + a sequence table** (revised twice). A carb is a real food item already in the catalogue; a separate `support_carb_sequence` declares the attachable set + order (+ future context + learned relevance); `meal_plan_entry` FKs the carb dish. Rejected free text (dead label, no grocery/macro participation) and a standalone carb reference table (duplicates the dish). This lets the carb feed Grocery (F22) and calorie totals (F03) and supports "add more carbs / move relevant to top" with no code change.

*Next: Section 3 - the Event Stream (recommendation_event per-plate with component breakdown + why-payload + context snapshot; the event-source taxonomy; analytics stream kept separate from trustworthy rec/selection signal) - all time-partitioned, UUIDv7, the part engineered for 1M users.*
