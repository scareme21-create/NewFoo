# Ghar DB — Phase 3.5: Background Jobs & Operational Runbook (v1)

*The operational manual for the frozen Phase 3 schema. Every batch/scheduled job the architecture depends on, in one place - so nothing implied-but-scattered gets forgotten at build time. Several of these are SAFETY-CRITICAL (their omission is a safety failure, not a cosmetic one). Companion to: Phase 3 Sections 1-4 + Amendments, Monitoring doc.*

*Legend - Safety: [SAFETY] must be correct or users can be harmed / recs are wrong · [DATA] correctness/quality · [OPS] capacity/cost · [PERF] latency.*

---

## 1. Rebuild jobs (triggered by data change)

### rebuild_feature_vectors  [DATA][PERF]
- **Trigger:** catalogue change (dish add/edit/retire) or IDF recompute.
- **Action:** recompute each dish's materialized phi + ingredient-IDF vector -> write `dish_feature_vector`; bump `catalogue_version`; invalidate the Redis phi cache + autocomplete.
- **Failure:** if a dish cannot produce a valid vector, it is left WITHOUT a vector and is therefore excluded from recommendations (fail-closed, Section 3) - never scored on a broken vector. Alert on any dish missing a current-version vector.

### recompute_idf  [DATA]
- **Trigger:** catalogue change (N or any df_i changes).
- **Action:** recompute IDF(i) across the catalogue; feeds rebuild_feature_vectors (usually run as one pipeline).

### rebuild_allergen_cache  [SAFETY]
- **Trigger:** any change to `ingredient_allergen` (incl. hidden-derivative rows), `dish_ingredient`, or `user_allergen`.
- **Action:** recompute the denormalized allergen arrays: `dish.allergens_cache` (union of direct + hidden allergens of its ingredients) and `user_profile.allergens_cache` (from `user_allergen`). Then **verify** each rebuilt array equals the normalized join (the validation-suite check).
- **Then:** invalidate affected users' top-7 caches (a changed allergen must never be served from stale cache - Governance B8).
- **Failure:** if verification fails, DO NOT serve from the suspect cache - fall back to computing the allergen filter from the normalized tables until reconciled. A verification failure is a P1 alert.

### rebuild_autocomplete  [PERF]
- **Trigger:** catalogue change.
- **Action:** rebuild the search autocomplete index (dish name/alternate_names) in Redis.

---

## 2. Boot / deploy jobs

### verify_config  [SAFETY][DATA]
- **Trigger:** engine boot / deploy.
- **Action:** load the 7 YAML tunables -> validate -> freeze in memory. Verify the KB version in the DB matches the version the engine expects; verify a `config_snapshot` + `release` row exists for this release.
- **Failure:** FAIL CLOSED - refuse to boot on invalid/partial config or KB-version mismatch (Governance B9). Serve maintenance / last-known-good; do not run the engine on half-loaded parameters.

### warm_redis  [PERF]
- **Trigger:** deploy / config bump.
- **Action:** preload phi vectors + stable profile fields + autocomplete into Redis so first requests are not cold.

---

## 3. Scheduled maintenance

### partition_maintenance  [OPS]
- **Schedule:** monthly (ahead of month boundary).
- **Action:** pre-create next month's partitions for all event tables (`recommendation_pull`, `recommendation_plate`, `signal_event`, `analytics_event`, `search_event`); drop/archive partitions past their retention window.
- **Failure:** if next-month partitions are missing, inserts fail - alert well ahead; this job must never silently skip.

### compact_recommendations  [OPS]
- **Schedule:** daily.
- **Action:** for `recommendation_plate` rows older than **6 months**, null out `score_breakdown` + `why_payload` (keep score, dishes, was_picked, version stamps). Implements the retention asymmetry (keep the row cheaply, drop the fat blob).

### rollup_analytics  [OPS]
- **Schedule:** daily.
- **Action:** aggregate `analytics_event` + `search_event` older than **3 months** into `analytics_daily_agg` (incl. zero-result-search aggregates for the catalogue-gap report), then drop the raw partition.

### signal_event retention  [DATA]
- **Schedule:** none (deliberate). `signal_event` (selection/cooked/calibration - the gold) is NEVER dropped; partitioned only for query locality.

---

## 4. Nightly consistency checks  [SAFETY][DATA]

### allergen_cache_check  [SAFETY]
- Verify every `dish.allergens_cache` and `user_profile.allergens_cache` equals the normalized join. Any mismatch -> P1 alert + fall back to normalized filtering for affected rows until rebuilt. (Belt-and-suspenders alongside rebuild_allergen_cache's inline verify.)

### media_orphan_check  [DATA]  (Amendment A4 compensating control)
- For each `media_asset`, resolve `owner_id` against the table named by `owner_type` (dish / user_recipe / diary / user; excluding soft-deleted owners). Orphans -> `orphan_media` metric + soft-quarantine for review (not auto-delete). Reverse check: dishes with no `kind='hero'` media -> "missing hero image" report.

### unmapped_ingredient_check  [SAFETY]
- Find dishes referencing an ingredient not present/active in `ingredient`, or an ingredient lacking allergen mapping coverage. Such dishes must be excluded from recs until resolved -> `invalid_ingredient_mappings` metric (target 0).

### state_machine_check  [DATA]
- Scan `meal_plan_entry` for any state value outside {recommended, selected, cooked} and any impossible combination (e.g. cooked_at set but state != cooked). Flag violations (belt to the app-layer transition enforcement).

### explainability_check  [DATA]
- Sample recent `recommendation_plate` rows (within the 6-month window) for a present, well-formed `why_payload`. Missing/invalid -> `explainability_failures` metric (target 0; explainability is a first-class product principle).

### orphan_event_soft_ref_check  [DATA] (light)
- Spot-check soft references (e.g. `recommendation_plate.pull_id`, `signal_event.source_plate_id`) resolve within the retention window; expected misses beyond the window are normal (partition dropped) and not flagged.

---

## 5. Account-deletion job  [SAFETY][compliance]
- **Trigger:** user deletion request (DPDP Act).
- **Action (Governance B6):** hard-delete PII (app_user, user_profile, user_recipe, cooking_diary_entry, pantry, user-owned media, device tokens); **anonymize** behavioural rows (meal_plan_entry, signal_event, recommendation_*, analytics_*) by severing the user link with an irreversible surrogate, retaining de-identified rows for aggregate/cohort + audit. Full hard-delete only on explicit legal request.
- **Failure:** must be idempotent and auditable; log completion. Alert on failure (compliance-critical).

---

## 6. v2+ jobs (noted, not built now)
- Personalization learning (S_pref update from signals), confidence/kappa calibration, familiarity->discovery ramp, KB behavioural decay, (v3) cohort clustering. All consume the same event stream; out of scope for v1 build.

---

## 7. Job inventory (quick reference)

| Job | Type | Safety | Cadence |
|---|---|---|---|
| rebuild_feature_vectors | rebuild | DATA/PERF | on catalogue/IDF change |
| recompute_idf | rebuild | DATA | on catalogue change |
| rebuild_allergen_cache | rebuild | **SAFETY** | on ingredient/map/profile change |
| rebuild_autocomplete | rebuild | PERF | on catalogue change |
| verify_config | boot | **SAFETY** | boot/deploy |
| warm_redis | boot | PERF | deploy/config bump |
| partition_maintenance | maint | OPS | monthly |
| compact_recommendations | maint | OPS | daily |
| rollup_analytics | maint | OPS | daily |
| allergen_cache_check | check | **SAFETY** | nightly |
| media_orphan_check | check | DATA | nightly |
| unmapped_ingredient_check | check | **SAFETY** | nightly |
| state_machine_check | check | DATA | nightly |
| explainability_check | check | DATA | nightly |
| account_deletion | on-demand | **SAFETY**/compliance | on request |

*The four [SAFETY] jobs (allergen rebuild + check, verify_config, unmapped_ingredient, account_deletion) are non-negotiable for beta - they enforce the fail-closed and DPDP guarantees. Everything else protects cost, latency, or data quality.*
