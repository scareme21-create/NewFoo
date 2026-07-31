# Ghar DB — Phase 3 Architecture · Section 1 of 4: Global / Reference Core

*Phase 3 builds the schema in four reviewable sections: **(1) Global/reference core** -> (2) Tenant + theta -> (3) Event stream -> (4) Dormant hooks. Each table carries its ownership class + governance policy from Phase 2 Final. Target: Postgres / Supabase. Identity: UUID PKs (gen_random_uuid), slug where it earns its place. This section is the read-heavy, founder-curated foundation the engine scores against; it is small (<=10k dishes) and changes rarely.*

*Status: DRAFT for review. Do not proceed to Section 2 until approved.*

---

## 1.0 Conventions (apply to all sections)

- **PK:** `id uuid primary key default gen_random_uuid()` on entities. (Event tables in Section 3 use UUIDv7.)
- **Slug:** `slug text unique not null` only where a stable human-readable code is useful (dishes, reference tables). Not on users/households.
- **Timestamps:** `created_at timestamptz not null default now()`, `updated_at timestamptz not null default now()` (trigger-maintained).
- **Soft-retire (Global):** `is_active boolean not null default true`. Global rows are never hard-deleted (Phase 2 B5).
- **Versioning:** reference data carries a version stamp where it feeds scoring (sig/KB).
- **Enums:** implemented as small reference tables (not PG native enums) so values can be added without a type migration — matters for meal_slot (4th slot, F05) and modes.

---

## 1.1 Reference: cuisine hierarchy, slots, tags

### cuisine_group  *(Global)*
```sql
create table cuisine_group (
  id            uuid primary key default gen_random_uuid(),
  slug          text unique not null,
  name          text not null,
  display_name  text not null,
  display_order int  not null default 0,
  description   text,
  zone          text,                    -- KB zone rollup (North/South/... per KB R1)
  is_active     boolean not null default true,
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now()
);
```

### cuisine  *(Global)* — hierarchical (self-ref parent + group)
```sql
create table cuisine (
  id                uuid primary key default gen_random_uuid(),
  slug              text unique not null,
  name              text not null,
  display_name      text not null,
  cuisine_group_id  uuid not null references cuisine_group(id) on delete restrict,
  parent_cuisine_id uuid references cuisine(id) on delete restrict,   -- hierarchy for distance (S1 3.4)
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
```
*Serves the S1 hierarchical cuisine distance (same cuisine/parent/group/region) via parent + group links.*

### meal_slot  *(Global reference — seed 4 now, app shows 3)*  [F05]
```sql
create table meal_slot (
  id            uuid primary key default gen_random_uuid(),
  slug          text unique not null,       -- breakfast | lunch | dinner | snack
  display_name  text not null,
  display_order int not null,
  is_active     boolean not null default true   -- 'snack' seeded is_active=false until F05 ships
);
```
*4th slot present in the enum from day one; snack seeded inactive so the app returns 3 until launch.*

### tag  *(Global)* — the tags_v4 vocabulary
```sql
create table tag (
  id             uuid primary key default gen_random_uuid(),
  slug           text unique not null,     -- category:value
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
```

---

## 1.2 Ingredients + allergens (safety-critical)

### ingredient  *(Global)*
```sql
create table ingredient (
  id                uuid primary key default gen_random_uuid(),
  slug              text unique not null,
  name              text not null,
  display_name      text not null,
  category          text,
  diet_type         text,                  -- veg | egg | non_veg
  is_jain_compatible boolean not null default true,
  is_vegan          boolean not null default false,
  common_unit       text,
  is_common         boolean not null default false,   -- ubiquity (feeds IDF intuition)
  is_active         boolean not null default true,
  description       text,
  created_at        timestamptz not null default now(),
  updated_at        timestamptz not null default now()
);
```

### allergen  *(Global reference)*
```sql
create table allergen (
  id           uuid primary key default gen_random_uuid(),
  slug         text unique not null,       -- peanut | dairy | gluten | soy | sesame | shellfish | treenut | ...
  display_name text not null,
  is_active    boolean not null default true
);
```

### ingredient_allergen  *(Global)* — direct AND hidden-derivative in ONE table  [F02, safety-critical]
```sql
create table ingredient_allergen (
  ingredient_id uuid not null references ingredient(id) on delete restrict,
  allergen_id   uuid not null references allergen(id)   on delete restrict,
  is_hidden     boolean not null default false,   -- true = derivative (e.g. hing -> wheat/gluten)
  note          text,                             -- provenance of the mapping
  created_at    timestamptz not null default now(),
  primary key (ingredient_id, allergen_id)
);
create index idx_ing_allergen_allergen on ingredient_allergen(allergen_id);
```
*The hidden-derivative table (Phase 2 SP-F13, pre-launch blocking) is not a separate structure - it is `is_hidden=true` rows here. Allergen filtering (A3) unions hidden + direct. **Governance B9:** a dish referencing an unmapped ingredient is excluded (fail-closed on safety).*

---

## 1.3 The dish (catalogue core)

### dish  *(Global)*
```sql
create table dish (
  id               uuid primary key default gen_random_uuid(),
  slug             text unique not null,
  name             text not null,
  short_description text,
  alternate_names  text[],                 -- also feeds search (F20)
  image_folder     text,                   -- Cloudinary base (media in Section 4)

  -- sensory / prep / nutrition scalars (phi source, S1)
  spice_level      int,      sweetness     int,     heaviness   int,
  difficulty       text,     prep_mins     int,     cook_mins   int,   total_mins int,
  calories         int,      serving_size  text,
  primary_taste    text,     texture       text,    richness    text,
  mouthfeel        text,     aroma_profile text,    fermentation text,
  serving_temp     text,     weather_affinity text, cooking_method text,
  dish_category    text,

  -- structure (S1 group D)
  hero_role        text,                   -- liquid|dry|single|standalone|support|snack|accompaniment
  course_primary   text,
  course_all       text[],
  scope_tier       text,                   -- indian_core | indianised_daily | experimental (rho_disc gate)

  -- derived diet/safety (materialized with _override, Phase 2 R2)
  derived_diet     text,     diet_override      text,
  jain_compatible  boolean,  jain_override      boolean,
  vegan            boolean,  vegan_override     boolean,
  allergens_cache  uuid[],   -- denormalized allergen ids (direct+hidden) for fast A3; rebuilt on ingredient/map change

  -- product flags
  is_premium       boolean not null default false,   -- [F04] boolean tier
  is_active        boolean not null default true,     -- retire, never delete
  catalogue_status text,
  source           text,     notes text,
  logic_version    text,                    -- which derivation produced the _cache/_derived fields

  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now()
);
create index idx_dish_active   on dish(is_active);
create index idx_dish_herorole on dish(hero_role);
create index idx_dish_scope    on dish(scope_tier);
create index idx_dish_slug_trgm on dish using gin (name gin_trgm_ops);  -- search (F20); needs pg_trgm
```
*`_override` flags let a human pin a derived diet/jain/vegan value against the auto-derivation. `allergens_cache` denormalizes the allergen union for a fast, join-free A3 filter (rebuilt on any ingredient/allergen-map change - governance B8 invalidation). Effective value = override when present, else derived.*

### Junctions (many-to-many) *(Global)*
```sql
create table dish_cuisine (
  dish_id    uuid not null references dish(id) on delete restrict,
  cuisine_id uuid not null references cuisine(id) on delete restrict,
  is_primary boolean not null default false,
  primary key (dish_id, cuisine_id)
);
create index idx_dish_cuisine_cuisine on dish_cuisine(cuisine_id);

create table dish_meal_slot (            -- a dish maps to multiple slots (Pav Bhaji = snack+dinner) [F05]
  dish_id      uuid not null references dish(id) on delete restrict,
  meal_slot_id uuid not null references meal_slot(id) on delete restrict,
  primary key (dish_id, meal_slot_id)
);

create table dish_ingredient (
  dish_id       uuid not null references dish(id) on delete restrict,
  ingredient_id uuid not null references ingredient(id) on delete restrict,
  role          text,                    -- base | primary | enhancer  (enhancer = substitutable, F01)
  qty           numeric,  unit text,     -- nullable now; used by grocery/macro later
  primary key (dish_id, ingredient_id)
);
create index idx_dish_ing_ingredient on dish_ingredient(ingredient_id);

create table dish_tag (
  dish_id uuid not null references dish(id) on delete restrict,
  tag_id  uuid not null references tag(id)  on delete restrict,
  primary key (dish_id, tag_id)
);
create index idx_dish_tag_tag on dish_tag(tag_id);
```
*`dish_ingredient.role` marks enhancer ingredients (the almond-in-paneer case) so the F01 substitution hook (Section 4) knows what is safely swappable without changing dish identity. `qty/unit` are dormant now, live for grocery (F22) + macro (F03) later - no migration when they arrive.*

---

## 1.4 Derived: materialized feature vector (phi)

### dish_feature_vector  *(Derived)* — the materialized phi (Phase 2 R2.1)
```sql
create table dish_feature_vector (
  dish_id           uuid primary key references dish(id) on delete cascade,
  catalogue_version int  not null,        -- which catalogue build produced this
  idf_version       int  not null,        -- IDF recompute generation
  vector            jsonb not null,       -- {sensory:{...}, prep:{...}, nutrition:{...}, structure:{...}, identity:{...}}
  ingredient_idf    jsonb not null,       -- sparse IDF-weighted ingredient vector (ING block)
  built_at          timestamptz not null default now()
);
```
*Regenerated by a batch job on catalogue/IDF change (never hand-edited). `on delete cascade` is the one place cascade is safe - a vector cannot outlive its dish, and dishes are retired via is_active, not deleted. Cached in Redis (B8), invalidated on catalogue-version bump. jsonb now for simplicity/flexibility; pgvector is the v2 migration path if learned-embedding similarity moves into the DB.*

### catalogue_version  *(Config/audit)* — tracks builds so phi/IDF/cache key cleanly
```sql
create table catalogue_version (
  version         int primary key,        -- monotonic
  dish_count      int not null,
  ingredient_count int not null,
  idf_computed_at timestamptz,
  note            text,
  created_at      timestamptz not null default now()
);
```

---

## 1.5 Config-class reference: signature scores + KB + snapshot

### signature_score  *(Config)* — sig(x), curated + auto-draft with review state  [F14]
```sql
create table signature_score (
  dish_id             uuid primary key references dish(id) on delete cascade,
  sig_score           numeric not null check (sig_score >= 0 and sig_score <= 1),
  band                text,                 -- national_icon | state_icon | ... | utility
  evidence_confidence text,                 -- High | Medium | Low
  coverage_confidence text,
  owner               text,                 -- curated | auto_draft
  method              text,
  review_state        text not null default 'draft',  -- draft | reviewed | approved  [F14 workflow]
  kb_version          text not null,
  last_reviewed       date,
  updated_at          timestamptz not null default now()
);
create index idx_sig_review on signature_score(review_state);
```
*Preserves the 58-curated / 744-auto-draft split (Phase 1) via owner + confidence + review_state, so the curation workflow (F14) tracks progress. Current-value-per-dish; historical values reconstructable via config snapshot.*

### KB namespaces  *(Config — structure frozen, data living)*
Each carries KB metadata (owner, evidence/coverage confidence, kb_version, last_reviewed). Shown compactly:
```sql
create table kb_region_slot_prior (      -- PRIOR[zone][slot] additive boosts (KB R2)
  id uuid primary key default gen_random_uuid(),
  zone text not null, meal_slot_id uuid references meal_slot(id),
  attribute text not null, boost numeric not null, usage_tags text[],
  kb_version text not null, evidence_confidence text, coverage_confidence text,
  last_reviewed date, is_active boolean not null default true
);
create table kb_comfort_hero (           -- comfort_hero(zone, weather) (KB R3)
  id uuid primary key default gen_random_uuid(),
  zone text not null, weather text not null,   -- rain | summer | winter
  dish_id uuid references dish(id), hero_label text,
  kb_version text not null, evidence_confidence text, coverage_confidence text,
  last_reviewed date, is_active boolean not null default true
);
create table kb_community_prior (        -- state diet-default seed for D6 (community_priors.csv)
  id uuid primary key default gen_random_uuid(),
  state text not null, zone text, diet_lean text, default_non_veg_cadence text,
  kb_version text not null, is_active boolean not null default true
);
create table kb_negative_prior (         -- authored discouragements (KB N1)
  id uuid primary key default gen_random_uuid(),
  discouragement text not null, context text, action text, in_spine boolean,
  kb_version text not null, is_active boolean not null default true
);
create table kb_normalization (          -- surface token -> canonical ingredient (KB E1)
  id uuid primary key default gen_random_uuid(),
  surface_token text not null, canonical_ingredient_id uuid references ingredient(id),
  norm_type text, kb_version text not null, is_active boolean not null default true
);
create table kb_season_window (          -- season windows (KB Z1)
  id uuid primary key default gen_random_uuid(),
  season text not null, month_start int, month_end int, thermal_lean text,
  region_override text, kb_version text not null, is_active boolean not null default true
);
```
*KB structure frozen; rows are the living dataset, curated via import/replace and kb_version-stamped (Phase 2 B7). The engine reads these as parameters/target-sets only - never as scoring form.*

### config_snapshot  *(Config — append-only audit)*  [Phase 2 R2.2b]
```sql
create table config_snapshot (
  id             uuid primary key default gen_random_uuid(),
  config_version text not null unique,
  spine_version  text not null,
  kb_version     text not null,
  snapshot       jsonb not null,          -- frozen effective values of the 7 YAML tunables at release
  released_by    text,
  created_at     timestamptz not null default now()
);
```
*Every recommendation_event (Section 3) stamps config_version/spine_version/kb_version -> full reconstructability without old deploy artifacts. Append-only; a version is never edited (B5/B7).*

---

## 1.6 Section-1 governance annotations (per Phase 2 Part B)

| Table | Class | Delete policy | Integrity | Cache | Failure |
|---|---|---|---|---|---|
| cuisine_group, cuisine, meal_slot, tag, ingredient, allergen | Global | is_active retire, never hard-delete | FK RESTRICT | autocomplete/phi caches key off catalogue_version | fail-closed if missing at load |
| ingredient_allergen | Global (safety) | never delete | RESTRICT | feeds allergens_cache | unmapped ingredient -> exclude dish (B9) |
| dish + junctions | Global | is_active retire | RESTRICT (cascade only to phi) | top-7/phi caches; invalidate on constraint edit | phi missing -> exclude dish |
| dish_feature_vector | Derived | cascade w/ dish | regenerated | Redis long TTL; invalidate on catalogue bump | rebuild job; stale-but-valid acceptable |
| catalogue_version, config_snapshot | Config/audit | append-only, never delete | - | - | KB/config mismatch -> fail closed at boot |
| signature_score | Config | supersede by version | cascade w/ dish | - | missing sig -> proxy by tier (spec B4) |
| kb_* | Config | is_active + kb_version supersede | soft refs | - | KB version mismatch -> fail closed |

---

## 1.7 Migration order (this section)
```
001_extensions            (pgcrypto/gen_random_uuid, pg_trgm)
002_reference             (cuisine_group, cuisine, meal_slot, tag, allergen)
003_ingredient            (ingredient, ingredient_allergen)
004_dish                  (dish)
005_dish_junctions        (dish_cuisine, dish_meal_slot, dish_ingredient, dish_tag)
006_feature_vector        (dish_feature_vector, catalogue_version)
007_signature_kb          (signature_score, kb_* )
008_config_snapshot       (config_snapshot)
```
*Seed scripts (catalogue -> reference -> dishes -> KB) are the DB-thread's Phase 1-2 deliverable, run after these migrations; validation re-points ghar_validate.py at the seeded DB.*

---

### Open review points for Section 1 (call before Section 2)
1. **phi storage as jsonb** vs pgvector now - I chose jsonb (simple, flexible; pgvector is the v2 similarity path). OK?
2. **allergens_cache on dish** (denormalized uuid[]) for join-free A3 - a deliberate, safety-justified denormalization. OK, or prefer strict normalization (join ingredient_allergen at query time)?
3. **KB as explicit per-namespace tables** vs one flexible kb_entry table - I chose explicit (clearer, matches frozen KB structure). OK?
4. Any catalogue attribute from the 810-dish locked file that you want as a **first-class column** rather than reachable via tags/junctions?

*Next: Section 2 - Tenant + theta (user, household/membership/role dormant, derived profile with per-field metadata, meal_plan_entry with SELECTED live in v1).*
