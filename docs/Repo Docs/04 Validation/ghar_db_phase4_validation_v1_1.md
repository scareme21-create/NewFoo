# Ghar DB — Phase 4: Architecture Validation (v1)

*The final phase: stress-test the FROZEN Phase 3 schema before production migrations are written. This is not new design - it is validation. For each scale tier and each operational flow, the question is only: does the frozen schema hold, and where does it first strain? Companion to: Phase 3 Sections 1-4 + Amendments, Background Jobs, Monitoring.*

*Method: dimension the two independent scale axes, walk the hot path and the operational flows against the schema, find the binding constraint at each tier, and give an honest verdict + mitigations. Numbers are order-of-magnitude engineering estimates, not benchmarks.*

---

## 0. The one framing that matters: two independent axes

Ghar scales on two axes that must be validated separately, because they behave oppositely:

- **Catalogue axis (dishes):** small and BOUNDED (~10k ceiling by product design). The brief asks me to test 500 -> 5k -> 50k -> 500k; I will, but 50k+ is beyond the product's own ceiling and exists here only as a stress test.
- **User/event axis:** the real growth axis, ambition ~1M+ users, brief tests up to 5M. Events grow without bound.

Validating them together hides where effort belongs. Split, the picture is clear: **the catalogue side is over-provisioned; the event side is where the engineering earns its keep.**

---

## 1. Catalogue axis — 500 / 5,000 / 50,000 / 500,000 dishes

### 1.1 What grows with the catalogue
| Table | Rows at 500 | at 5k | at 50k | at 500k | Per-row |
|---|---|---|---|---|---|
| dish | 500 | 5k | 50k | 500k | wide, ~1-2 KB |
| dish_feature_vector (jsonb phi + IDF) | 500 | 5k | 50k | 500k | ~2-5 KB |
| dish_ingredient (~12 avg) | 6k | 60k | 600k | 6M | tiny |
| dish_cuisine / dish_tag / dish_meal_slot | small multiples | ... | ... | ... | tiny |
| signature_score, media_asset | ~1:1 to few:1 with dish | | | | small |

Even at 500k dishes: `dish` ~1 GB, `dish_feature_vector` ~1-2 GB, `dish_ingredient` 6M rows (~hundreds of MB). **Postgres treats these as small tables.** A 500k-row indexed table is nothing; a 6M-row junction with an index on ingredient_id is routine.

### 1.2 The recommendation hot path vs catalogue size
Path: **filter (raw attributes, indexed) -> score survivors (materialized phi) -> pair -> assemble-7 -> log.**

- **Filter:** runs on indexed columns + the `allergens_cache` array-overlap. Even a sequential scan of 10k rows is ~milliseconds; with indexes on diet/jain/spice/etc it is sub-ms. At 500k it is still a handful of ms. **Not a bottleneck at any tier.**
- **Score survivors:** O(N_survivors). Filters cut the pool hard (a veg + Jain + no-peanut + dinner filter leaves a fraction). Scoring each survivor = cheap arithmetic over the materialized vector. Hundreds-to-low-thousands of survivors = a few ms.
- **Pair:** O(D x L) over surviving dry x liquid heroes. **This is the only catalogue-sensitive cost that can bite** (see 1.3).
- **Log:** async, off the latency path.

### 1.3 The real catalogue-axis finding: PAIRING combinatorics (app-layer, not schema)
Forming allowed (dry, liquid) pairs is a cross product. If filters leave D dry and L liquid heroes:
- 500 dishes: maybe 60 x 60 ~ 3.6k candidate pairs - trivial.
- 5k dishes: ~200 x 200 ~ 40k - fine.
- 50k dishes: could be ~1k x 1k = 1M pairs - starts to hurt in application code.
- 500k dishes: potentially millions of pairs - would dominate latency.

**This is not a schema problem and needs no schema change.** It is an engine-implementation rule: **cap the candidate pools before pairing** - take the top-N dry and top-N liquid by BASExGAIN score (e.g. N=50 each -> <=2,500 pairs) and only pair those. Assemble-7 only needs the best few pairs anyway, so capping is loss-free in practice. **Validation action:** the engine build must cap pools pre-pairing; record N_dry_cap / N_liquid_cap as config. Flagged for Phase 2-engine, not a DB migration.

### 1.4 Catalogue-axis verdict
| Tier | DB reads | Scoring | Pairing | Verdict |
|---|---|---|---|---|
| 500 | trivial | trivial | trivial | green |
| 5,000 (product home) | trivial | trivial | trivial | green |
| 50,000 (beyond ceiling) | fine (indexed) | fine | **needs pool cap** | green with cap |
| 500,000 (pure stress) | fine (indexed) | fine (post-filter) | **must cap** | green with cap |

**The schema holds to 500k dishes - 50x beyond the product's own ceiling.** The only strain is an app-layer pairing cap, which the engine wants regardless. The bounded catalogue is a genuine architectural strength: we did not over-index it, and we did not need to.

---

## 2. User/event axis — up to 5M users

### 2.1 Point-lookup entities (trivial)
`app_user`, `user_profile`, `user_allergen`, `household*`, `meal_plan_entry` are accessed by user PK / small indexed ranges. 5M `user_profile` rows is a small Postgres table for point lookups. **Not a concern at 5M.**

### 2.2 Event volume (the real story)
Model a success scenario: **5M registered, ~1M DAU, ~1.5 pulls/user/day, 7 plates/pull.**

| Stream | Daily | Monthly (partition size) | Retention |
|---|---|---|---|
| recommendation_pull | ~1.5M | ~45M | 6mo full -> compact |
| recommendation_plate | ~10.5M | **~315M** | 6mo breakdown -> null |
| signal_event (selection/cooked/calib) | ~1-2M | ~30-60M | **indefinite (gold)** |
| analytics_event (swipe/dwell) | 10-50M | 300M-1.5B | 3mo -> rollup -> drop |
| search_event | a few M | ~100M | 3mo -> rollup |

These are large but **partitioned monthly, UUIDv7-keyed, append-only, no-FK** - exactly the shape Postgres handles at this volume. Inserts land in the newest partition; old partitions drop whole (instant) rather than DELETE-scanning.

### 2.3 Throughput (modest)
1M DAU x 1.5 pulls / 86,400s ~= **17 pulls/sec average**, peaks ~150/sec. Each pull = mostly app-compute + cached reads + ~8 append inserts (1 pull + 7 plates) + a few analytics inserts. ~1,200-2,000 inserts/sec at peak. **Well within a single well-provisioned Postgres + batched/async writes.** Validation action: **batch event writes** (buffer + bulk-insert) so logging never sits on the recommendation latency path.

### 2.4 The real user-axis finding: recommendation_plate breakdown STORAGE at high DAU
The Option-2 per-plate `score_breakdown` + `why_payload` jsonb is the richest thing we log, and at 1M DAU it is the dominant cost:
- ~315M plate rows/month x ~2-4 KB (breakdown + why) ~= **~0.6-1.2 TB/month of hot storage**, held for the 6-month window before compaction nulls the blobs.
- After compaction the row shrinks ~10x (score + dishes + flags + stamps ~200 B) -> ~60 GB/month retained.

So the **6-month hot window is the storage/cost driver at scale.** This is not a schema flaw - the design is correct for learning and explainability - but it is the thing that costs real money at HealthifyMe scale, and it has clean, already-anticipated mitigations (all config-level, no redesign):
1. **Shorten the hot window** - 6mo is a config dial; 3mo halves the hot cost (Phase 2 B3).
2. **Sample breakdowns** - once enough training data exists (v2), log the full breakdown for a sampled fraction of plates (e.g. 100% of picked + 20% of unpicked), keeping the signal while cutting volume. This is a v2 tuning lever, not a v1 need.
3. **Tighter encoding** - store the breakdown as compact arrays (module order fixed by config) rather than verbose jsonb keys - a large per-row shrink with no information loss.
4. **Compression** - Postgres TOAST already compresses large jsonb; encoding (3) compounds it.

**Validation verdict:** acceptable as-is for v1 and well past MVP; becomes a deliberate tuning decision only if/when DAU approaches ~1M. Monitored via the `storage by family` and `partition sizes` metrics. No structural change.

### 2.5 User-axis verdict
| Scale | Profiles | Event writes | Event storage | Binding constraint |
|---|---|---|---|---|
| 1k users | trivial | trivial | trivial | none |
| 100k users | trivial | easy | tens of GB/mo | none |
| 1M DAU (success) | trivial | batch writes | **breakdown hot window** | storage/cost (mitigable, config) |
| 5M registered | trivial | fine | partitioned/retained | same, tuned |

---

## 3. Operational-flow validation (does each real flow hold?)

### 3.1 Onboarding -> theta -> profile
Q1-Q15 -> D1-D7 derivation -> write `user_profile` (constraints as columns, derived controls + metadata in `theta` jsonb) + `user_allergen` + rebuild that user's `allergens_cache` + write calibration `signal_event` rows. One-time, single-user, a handful of writes. **Holds trivially at every scale.**

### 3.2 Recommendation generation (hot path)
Walked in section 1.2. Latency budget vs the <300ms p95 target, at realistic scale:
`filter ~5-20ms + load cached phi ~5-15ms + score ~5-20ms + pair (capped) ~5ms + assemble trivial + async log (off-path)` = **well under 300ms** with comfortable headroom; re-rank (<150ms) holds similarly on warm caches. **Holds, provided (a) the pairing pool cap (1.3) and (b) async/batched logging (2.3).**

### 3.3 Cache invalidation (safety-critical)
User edits an allergen -> write `user_allergen` -> rebuild `user_profile.allergens_cache` -> **invalidate that user's top-7 cache** -> next pull recomputes against the new constraint. Path is short, single-user, and the safety rule (never serve a stale rec after a constraint change) is enforced by the invalidation step. **Holds.** Monitored by `allergen_cache_mismatches` (must be zero).

### 3.4 Account deletion (DPDP)
Hard-delete PII rows (app_user, profile, recipes, diary, pantry, user media, devices); **anonymize** behavioural rows (sever user link) across event partitions. The anonymize step touches one user's rows spread across many monthly partitions - bounded per user, found via the `(app_user_id, created_at/occurred_at)` indexes on each partition. **Finding:** at scale this is a multi-partition UPDATE, so it must be an **async, idempotent, auditable job** (already specified in the Background Jobs runbook), not a synchronous request-time operation. **Holds as an async job**; monitored by `account_deletion_failures` (must be zero).

### 3.5 Feature activation (dormant -> live)
The core promise of the dormant-hooks design. Validated per feature:
- **Household/voting (F17/F24):** tables exist empty; activation = start writing `household_member`/`meal_plan_vote`. Because personalization + events are already user-keyed, **no re-key, no migration.** Holds.
- **Cooking diary (F25):** table exists; activation = start writing entries + emit `cooked` `signal_event`. The event-source enum already includes `cooked`. **No migration.** Holds.
- **Grocery (F22):** aggregates ingredients from finalized `meal_plan_entry` via `dish_ingredient` (carbs are dishes, so their ingredients aggregate too). **No migration.** Holds.
- **dish_macro (F03):** empty 1:1 table; populate when a source lands; engine swaps proxy->real grams behind the same Q15 form. **No migration.** Holds.
- **Push/devices (F18):** the one deferred-not-built item; adding two isolated tables later touches nothing else. **Zero-retrofit, confirmed.**

**Every dormant feature activates by writing to an existing table - the design's central bet validates.**

### 3.6 Failure recovery
Walked against the fail-closed vs degrade matrix: config missing -> fail closed at boot; KB mismatch -> fail closed; weather down -> degrade to neutral, rec still valid; timeout -> serve cached/reduced-compute; partial catalogue (missing phi) -> exclude those dishes; unmapped ingredient -> exclude dish (safety). Each path is defined and monitored. **Holds** - and the safety-invariant metrics (Group 1) prove it in production.

---

## 4. Bottlenecks found (ranked, with mitigations)

| # | Bottleneck | Where | Nature | Mitigation | Needs schema change? |
|---|---|---|---|---|---|
| 1 | recommendation_plate breakdown storage at ~1M DAU | event storage | cost | shorten hot window (config) / sample breakdowns (v2) / compact encoding / TOAST | **No** |
| 2 | Pairing combinatorics O(D x L) | engine app-layer | latency | cap dry/liquid pools pre-pairing (top-N) | **No** |
| 3 | Account-deletion anonymize across partitions | deletion flow | latency/ops | async idempotent job (already specified) | **No** |
| 4 | analytics_event raw volume | event storage | cost | 3mo retention + rollup (already) + client-side sampling | **No** |
| 5 | Event-write load on latency path | hot path | latency | batch/async writes (buffer + bulk insert) | **No** |

**Every bottleneck is either an app-layer algorithm choice or a storage/cost tuning dial. None is a schema flaw. None requires a structural redesign.**

---

## 5. Improvements to fold into the engine build (not the schema)
These are Phase 2-engine implementation notes surfaced by validation - recorded so they are not lost:
1. **Cap candidate pools before pairing** (top-N dry x top-N liquid); expose N as config.
2. **Batch/async event writes** so logging never sits on the recommendation latency path.
3. **Async, idempotent account-deletion job** (already in the runbook; reaffirmed).
4. **Plan the breakdown-sampling lever for v2** (100% picked + sampled unpicked) so the hot-storage cost is controllable before it matters.
5. **Compact breakdown encoding** (fixed module order -> arrays) if/when storage tuning is needed.

---

## 6. Final verdict

- **Catalogue axis:** validated to 500k dishes (50x the product ceiling). Over-provisioned by design; the only strain is an app-layer pairing cap the engine wants anyway.
- **User/event axis:** validated to the 5M-user / ~1M-DAU ambition. The partition + retention + two-family design carries it; the one cost driver (per-plate breakdown hot storage) has clean, config-level mitigations and is monitored.
- **Operational flows:** onboarding, recommendation, safety cache-invalidation, DPDP deletion, feature activation, and failure recovery all hold. The dormant-hooks bet (activate by writing, never migrate) is confirmed feature by feature.
- **Structural changes required:** **none.** All five bottlenecks are engine-implementation or cost-tuning concerns, not schema flaws.

**Phase 4 conclusion: the frozen Phase 3 schema is VALIDATED for production.** Proceed to migrations (the DB-build thread) with the five engine-build notes carried into Phase 2-engine, and the safety-critical background jobs + Group-1 monitoring in place before beta.

---

## 6a. Validation sign-off matrix (at-a-glance)

A single re-checkable checklist. Each row was walked against the frozen schema in the sections above.

| Scenario | Result | Notes |
|---|---|---|
| New user onboarding | PASS | one-time writes; profile + allergen cache + calibration signals (3.1) |
| Recommendation generation | PASS | under 300ms p95 with pairing cap + async logging (3.2) |
| Ad-hoc filters | PASS | logged as events; standing profile never mutated |
| Meal selection | PASS | SELECTED live in v1; mutable trail in events (3.5 write path) |
| Cache invalidation | PASS | safety rule enforced; allergen edit -> invalidate top-7 (3.3) |
| Recommendation explainability | PASS | why_payload stored per plate; monitored (must be zero failures) |
| Recommendation history | PASS | append-only events; current-state rule A1 |
| Cooking diary activation | PASS | write to existing table; emits cooked hard signal; no migration (3.5) |
| Grocery generation | PASS | aggregates dish ingredients incl. carb-dish; no migration (3.5) |
| Household activation | PASS | user-keyed already; no re-key (3.5) |
| Account deletion | PASS | async idempotent job; hard-delete PII + anonymize events (3.4) |
| Recommendation rebuild (phi/IDF) | PASS | generated artifact; batch job; fail-closed on bad vector |
| Background jobs | PASS | full runbook incl. 4 safety-critical jobs (Phase 3.5) |
| Monitoring | PASS | dashboards defined; Group-1 safety invariants must be zero |
| Failure recovery | PASS | fail-closed on safety/correctness, degrade on enhancers (3.6) |
| 500 dishes | PASS | trivial |
| 5,000 dishes (product home) | PASS | trivial |
| 50,000 dishes | PASS | needs pairing pool cap (app-layer) |
| 500,000 dishes | PASS | needs pairing pool cap; DB reads still fine |
| 5M users | PASS | partitioned events; breakdown hot-storage is the tunable cost driver |

**All scenarios: PASS. No structural change required at any tier.**

---

## 7. What Phase 4 explicitly did NOT test (honest boundaries)
- **Real benchmarks** - these are engineering estimates; the thin-slice validation (10-15 archetypes) + a load test on seeded data during the build will confirm the latency budget empirically.
- **The recommendation MATH** - frozen separately; validated as a spec, not re-derived here.
- **v2/v3 learning performance** - out of scope until behaviour data exists; the schema's job was to make the data available cleanly, which sections 2-3 do.

*End Phase 4. The four-phase database engagement (Understand -> Gap Analysis -> Architecture -> Validation) is complete. Deliverables: Phase 1 Requirements, Phase 2 Final (gap + governance), Phase 3 Sections 1-4 + Amendments/Freeze, Phase 3.5 Background Jobs, Monitoring, and this validation. The schema is frozen and validated; the natural next step is the DB-build thread (migrations -> seed -> validate) and the Phase 2-engine implementation reading the config layer.*
