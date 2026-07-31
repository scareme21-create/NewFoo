# Ghar DB — Production Migrations (v1.0)

Generated from the FROZEN Phase 3 schema (Sections 1–4 + Amendments A1–A4).
**Verified:** all 31 files apply cleanly on PostgreSQL 16, and the result was
checked (63 tables, 5 partitioned parents + 15 monthly partitions, UUIDv7
time-ordering, partitioned-PK correctness, zero FKs on event tables, reference
seed loaded, generated-table comments present, a routed event insert).

## Apply order
Files are numbered 001–031 and MUST run in filename order (later objects
reference earlier ones).

### Local / plain psql
```bash
for f in $(ls -1 *.sql | sort); do
  psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f "$f" || break
done
```

### Supabase
Copy each file (in order) into the SQL editor, or drop them into
`supabase/migrations/` using the same numeric prefixes and run `supabase db push`.
(In Supabase, `app_user.id` should reference `auth.users(id)` — see 009.)

## What each migration covers
- 001  extensions (pgcrypto, pg_trgm) + functions (uuid_generate_v7, set_updated_at)
- 002  reference: cuisine_group, cuisine, meal_slot, tag, allergen
- 003  ingredient + ingredient_allergen (direct + hidden-derivative)
- 004  dish (incl. derived safety/mode flags + allergens_cache)
- 005  dish junctions (cuisine / meal_slot / ingredient / tag)
- 006  dish_feature_vector (materialized φ) + catalogue_version
- 007  signature_score + KB namespaces
- 008  release + config_snapshot (Amendment A2)
- 009  app_user
- 010  household + household_member (dormant)
- 011  user_profile (θ) + user_allergen
- 012  support_carb_sequence (carbs-are-dishes)
- 013  meal_plan_entry (SELECTED live in v1)
- 014  event partition helper (ensure_month_partitions)
- 015–019  event stream: recommendation_pull, recommendation_plate,
           signal_event, analytics_event, search_event (partitioned, UUIDv7, no FK)
- 020  analytics_daily_agg (rollup)
- 021  media_asset (polymorphic; nightly orphan-check per A4)
- 022–030  dormant hooks: ingredient_substitution, dish_macro,
           canonical_recipe, user_recipe, collection, pantry_item, grocery,
           meal_plan_vote, cooking_diary_entry
- 031  reference-value seed (meal_slot incl. inactive 'snack'; allergen list)

## Notes carried from the design (do NOT lose)
- Event tables are partitioned monthly. Schedule `ensure_month_partitions(...)`
  (pg_partman or a cron job) to pre-create future months — 015–019 seed only the
  current + next 2 months.
- `uuid_generate_v7()` is a pre-PG18 fallback; on PG18+ you may switch to native `uuidv7()`.
- Generated artifacts (dish_feature_vector, allergens_cache, analytics_daily_agg)
  are rebuilt by jobs — never hand-edited (see Background Jobs runbook).
- This is STRUCTURE only. Catalogue seed (810 dishes, KB data, sig scores, carbs
  as dishes, hero images) is the next build step, not part of these migrations.
- Safety-critical before beta: populate ingredient_allergen hidden rows; wire the
  allergen-cache rebuild+verify, unmapped-ingredient check, config verify, and
  account-deletion jobs.

Stamp: Schema v1.0 (Sections 1–4 + Amend A1–A4). Verified on PostgreSQL 16.14.

## Migration numbering convention (locked)
- **001–031 = the frozen architecture set. Never renumber, never rewrite once shipped.**
- **Future feature migrations start at 100+** (e.g. 100_add_device_tables.sql).
- Structural changes after data exists are additive migrations, not edits — per the freeze/RFC rule.

## Verification (CI-ready)
`verify_schema.sql` returns PASS/FAIL per invariant + an overall gate. Run it after 001–031.
Verified invariants: table count, 5 partitioned parents, ≥15 monthly partitions, UUIDv7 +
updated_at functions, zero FKs on event tables, partitioned-PK includes created_at, reference
seed (incl. inactive snack slot), generated + append-only comments, key CHECK constraints & triggers.

### Recommended pre-seed validation protocol
1. **Replay:** empty DB → run 001–031 → `verify_schema.sql` = ALL PASS.
2. **Idempotency:** repeat on a second brand-new DB → ALL PASS (order-independent).
3. **Supabase:** `supabase db reset` → `db push` → verify.
4. **Engines:** confirmed on PostgreSQL 16; expected clean on 17; on 18 you may swap
   `uuid_generate_v7()` for native `uuidv7()`.

## Hardening applied (implementation review)
- CHECK constraints on closed vocabularies (state, plate_type, event_source, strength, role,
  owner_type, reason, format, time_route) — typo prevention. (Open-ended vocab like
  `analytics_event.event_type` intentionally left unconstrained pending UI.)
- Numeric precision on bounded values (sig_score, [0,1] derived controls, relevance).
- APPEND-ONLY comments on all 5 partitioned parents.
