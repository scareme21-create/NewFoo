# Ghar DB — Phase 2 Final: Gap Analysis Resolution + Data Governance (v1-FINAL)

*The complete, closed record of Phase 2 (Understand -> **Gap Analysis** -> Architecture -> Validation). Every decision from gap-analysis Rounds 1-4 and the nine-item governance review, consolidated, with all prior open flags resolved. This is the single source of truth Phase 3 (schema) builds against, alongside Phase 1 Requirements Understanding v1.*

*Status: Phase 2 CLOSED (100%). All items locked.*

---

# PART A — Gap Analysis Resolution (Rounds 1-4)

## Round 1 - Identity & Scale

| # | Decision | Locked outcome |
|---|---|---|
| 1 | Catalogue size ceiling | ~5k dishes, 10k max. Small and bounded. Do NOT over-engineer catalogue tables for 500k. |
| 2 | Real growth axis | Users & events, ambition ~1M+ (HealthifyMe-class). Engineering effort goes here. |
| 3 | Recommendation target | USER-primary. Personalization & events key to user. Household = shared rollup ("what A eats is what the household eats"), a grouping layer added Phase 3. No re-key ever. |
| 4a | Identity | UUID PKs on entities; slug as a separate unique human-readable column only where it earns its place (dishes, reference tables). Users/households = UUID only. Old bigint PK convention superseded. |
| 4b | Log-table keys | UUIDv7 (time-ordered) for high-volume event/log tables. |
| 5 | Global vs tenant | Global shared reference (dishes, ingredients, cuisines, tags, KB, sig, config) vs per-tenant (profiles, events, meal plans, pantry, diary). User diary dishes are per-user, never global catalogue entries. |

**Scale consequence (critical):** event/analytics tables time-partitioned from migration 001. Everything else plain.

## Round 2 - Scoring / Log / Explainability Core

| # | Decision | Locked outcome |
|---|---|---|
| 1 | Dish feature vector phi | Materialized; refreshed on catalogue/IDF change (batch job); read flat at scoring time. |
| 2 | Scoring parameters | Stay in config (source of truth), loaded->validated->frozen in memory, immutable at runtime. DB does not read weights per request. |
| 2b | Config audit | Config-snapshot registry table archives the parameter set per version; every rec stamped spine/kb/config version. |
| 3a | Log grain | Per-plate: 7 rows per pull, each markable picked/not. |
| 3b | Log depth | Option 2 - full score component breakdown per plate (BASE + each module + GAIN + pairing). Enables explainability AND lets v2 generalize over tag dimensions. Bounded by partitioning + retention. |
| 4 | Explainability | Stored structured why-payload per shown plate, captured at rec time; shown-7 only. |
| 5 | theta provenance | Current-theta-only, no historical versioning; full per-field metadata (value, confidence, source, kind, stability, version, timestamp) preserved. |
| 6 | DYNAMIC theta | Computed in-engine per request, never persisted as profile state; captured only in the event context snapshot. |

## Round 3 - Deferred-Feature Schema Hooks

| # | Decision | Locked outcome |
|---|---|---|
| 1 | Dish variants | CORRECTED: no dish-variant link table. Butter Paneer is its own first-class dish; "(Jain)" is another dish. Any relationship is metadata/tag, never a "variant-of" link. |
| 1b | Ingredient substitution | Retained as a thin dormant link: within dish X, ingredient I -> substitute J, reason (allergen/preference), scoped to the dish. Powers almond->cashew "clear allergen, keep dish". |
| 2 | Meal-plan backbone | meal_plan_entry spine (user[/household], date, slot, dish, state, chosen-by). States RECOMMENDED -> SELECTED -> COOKED. Grocery/Voting/Diary are satellites. Stand-alone with optional link to sourcing recommendation. |
| 2b | SELECTED live in v1 | Absent Cooking Diary, the finalized selection = assumed-cooked = primary soft signal in v1-v2. SELECTED state + logging ship in v1. |
| 2c | Selection mutability | Mutable, full trail logged. Latest per (user,date,slot) = assumed cooked. Superseded picks retained as partial-affirmative signal. |
| 3 | Recipe storage | Both kinds, dormant: canonical recipe per dish (founder-authored) + user private recipe (image or text). Social sharing gated to future social stage. |
| 4 | Household model | Single user <-> single household (at most one; no many-to-many). Household+membership+role dormant; solo users have none in v1; lights up Phase 3. Nothing re-keys. |
| 5 | Pantry | Per-household, off the engine path entirely. Simple pantry_item linked to ingredients. Built with Grocery at v3. |

## Round 4 - Final Loose Ends

| # | Decision | Locked outcome |
|---|---|---|
| 1 | Cold-Start Calibration | 3 slots x 5 dishes = 15. Per slot: 3 expected-positives + 2 planted-negatives (engine design, invisible). Tap = like; target ~8-10 taps. Ignored planted-negatives confirm negative; tapping one triggers a follow-up probe. Logged event_source=calibration with cell_role + tapped + optional follow-up. |
| 2 | Latency target | <300ms p95 pull; <150ms re-rank ("instant-feeling"). Stress-tested Phase 4 at 1M users. |
| 3 | Ad-hoc filter | Logged as own event (event_source=adhoc_filter); standing profile never silently mutated; promotion-to-standing is v2. |
| 4 | Search history | search_event: query + filters snapshot + results + timestamp; zero-result captured (catalogue-gap signal); event_source=search. |
| 5 | Device/notification | Added later, NOT pre-built (isolated, zero retrofit cost). |

## Event-source taxonomy (drives the log schema)

| event_source | Strength | Ships | Meaning |
|---|---|---|---|
| calibration | seed | v1 | Onboarding 3x5 tap-to-like (with planted-negative role flag) |
| selection | soft (PRIMARY v1 signal) | v1 | Finalized plate = assumed cooked; latest per slot effective; superseded = partial-affirmative |
| adhoc_filter | contextual | v1 | Session-temporary filter deviation |
| like/dislike/swipe/dwell/share | soft (passive) | v2 | App-analytics (F21) |
| search | soft | v2 | Catalogue search incl. zero-result (F20) |
| cooked | HARD | v3 | Cooking Diary explicit confirmation (F25) |

---

# PART B — Data Governance & Operational Policy

## B1. Entity Ownership Classification

Classes: Global (founder-curated reference) . Config (tunables/knowledge engine reads) . Tenant (user/household-owned) . Derived (engine-produced, regenerable) . Event (rec lifecycle + explicit feedback, training-grade) . Analytics (passive UX telemetry, high-volume) . Cache (ephemeral) . Runtime (in-memory per-request) . Temporary (request-scoped).

| Entity | Class |
|---|---|
| Dish; Ingredient; Cuisine/group/tag; hidden-allergen map; ingredient-substitution link; dish_macro; canonical recipe; festive collection | Global |
| Signature scores; KB namespaces; community_priors; config snapshot registry | Config |
| Frozen config in memory (7 YAML tunables) | Runtime |
| Materialized phi; derived theta (STABLE) | Derived |
| derived theta (DYNAMIC) | Runtime (captured in event snapshot) |
| User; household/membership/role; meal_plan_entry; user private recipe; pantry; grocery list; family voting; cooking diary; device/notif | Tenant |
| recommendation_event; selection/calibration/adhoc_filter/feedback events | Event |
| App-analytics (swipe/dwell/share/pageview); search_event | Analytics |
| Redis: theta cache, top-7, phi vectors, autocomplete, pair candidates | Cache |
| Per-request candidate pools | Temporary |

## B2. Data Ownership Matrix

| Entity | Source of Truth | Updated By | Versioned | Mutable |
|---|---|---|---|---|
| Dish / Ingredient / Cuisine / Tag | Founder (catalogue) | Founder/import | Yes (catalogue ver) | Yes (is_active + edits) |
| Materialized phi | Engine | Rebuild job | By catalogue ver | Regenerated |
| Signature scores | Founder + auto-draft | Curation/generator | Yes (KB ver) | Yes (curated) |
| KB namespaces | Founder | Founder/import | Yes (KB ver) | Yes (living) |
| Config (7 YAML) | Git files | Founder/release | Yes (config ver) | Immutable at runtime |
| Config snapshot | Release pipeline | Release pipeline | Yes | Append-only |
| User / profile | User | User | No (current) | Yes |
| Derived theta | Engine | Engine | Logic ver stamp | Recomputed |
| meal_plan_entry | User | User (+engine seeds) | No | Yes (transitions) |
| Cooking diary | User | User | No | Yes (soft) |
| Recommendation event | Engine | Engine | Stamped | Immutable (append) |
| Analytics event | App | App | No | Immutable (append) |

Principle: engine output = regenerable or append-only; human-authored = versioned; user-owned = mutable but governed by soft-delete + retention.

## B3. Retention & Archival Policy (LOCKED - conservative starter, all config dials)

| Data | Hot (full detail) | Then | Long-term |
|---|---|---|---|
| recommendation_event (breakdown + why-payload) | **6 months** | Compress: drop breakdown, keep outcome+score+refs+version stamps | ~5 yrs compressed then archive |
| selection / cooked / calibration (the GOLD) | **Indefinite** | - | Retain (tiny volume, irreplaceable) |
| adhoc_filter | 6 months | Aggregate to per-user deviation stats | Drop raw |
| App-analytics (swipe/dwell/share) | **3 months** | Roll up to daily/user aggregates | Drop raw |
| search_event | **3 months** | Keep zero-result queries aggregated (catalogue-gap report) | Drop raw |
| Global / Config / Config-snapshot | Forever | - | Source of truth / audit |
| Tenant (active account) | While active | - | See B6 on deletion |

Rationale: retention is asymmetric - the gold (selection/cooked) is low-volume and kept forever; the fat (raw analytics, breakdown blobs) is high-volume and trimmed early. Lean now; raise via config as funding allows. At MVP scale storage is trivial regardless.

## B4. Meal-Plan State Transition Matrix

States: RECOMMENDED . SELECTED . COOKED. **Rated = optional attribute/feedback on an entry, NOT a lifecycle state** (locked).

| From \ To | RECOMMENDED | SELECTED | COOKED | (abandoned) |
|---|---|---|---|---|
| new (search/browse) | no | yes | no | - |
| new (engine) | yes | - | - | - |
| RECOMMENDED | - | yes | no | yes |
| SELECTED | no (can't un-show) | yes (re-select; trail kept) | yes (explicit or assumed-cooked) | yes |
| COOKED | no | yes (explicit user correction only) | - | no |

Rules: SELECTED can exist without RECOMMENDED (optional link back). SELECTED mutable; superseded = partial-affirmative; latest per slot = assumed cooked. SELECTED never reverts to RECOMMENDED (it's a historical fact). COOKED->SELECTED only as explicit user correction. Rating attaches once SELECTED/COOKED; it's feedback, not a transition.

## B5. Soft-Delete Philosophy (by class)

| Class | Policy |
|---|---|
| Global catalogue | Never hard-delete. Retire via is_active. Historical events reference dishes forever. |
| Config / KB / snapshots | Never delete a version; supersede. |
| Tenant (user data) | Soft-delete (is_deleted/valid_to) for recoverable actions; hard-delete/anonymize on account deletion (B6). |
| Recipe / diary | Soft-delete (restorable). |
| Event / Analytics | No row-level soft-delete; governed by time-based retention (B3). |

## B6. Referential Integrity & Account-Deletion (LOCKED)

Within global/reference: FK RESTRICT (can't delete an ingredient still used; use is_active). Dishes never hard-deleted -> event refs never dangle.

Account deletion (DPDP Act 2023, India) = **anonymize-and-audit** (locked):

| On deletion | Action |
|---|---|
| Profile, personal recipes, diary photos, pantry, device tokens (PII) | Hard-delete |
| meal_plan_entry, feedback/selection events, analytics, recommendation events | Anonymize - sever user link (irreversible surrogate), retain de-identified for aggregate/cohort + audit |
| Full hard-delete of everything | On explicit legal request |

Cascade handled by application-level deletion logic, not blind DB ON DELETE CASCADE (we deliberately retain de-identified rows). Doubles as the audit trail. (Common DPDP-aligned pattern; a pre-launch legal check is advisable.)

## B7. Configuration Ownership

| Config | Where | Class |
|---|---|---|
| 7 YAML tunables | Files only (git), loaded->frozen in memory | Files (SoT) |
| IDF weights; materialized phi; auto-draft sig (744) | Generated from catalogue | Generated |
| KB namespaces; curated sig; community_priors | DB-resident living data, KB-versioned | DB reference |
| Config snapshot (per release) | DB, append-only; archives effective values + spine/KB versions | DB audit |

## B8. Cache Boundaries (Redis)

| Cacheable | TTL | Invalidate on |
|---|---|---|
| Materialized phi vectors | Long | Catalogue-version bump |
| Search autocomplete index | Long | Catalogue-version bump |
| theta STABLE fields (per user) | Medium | Profile/constraint edit |
| Top-7 (per user x slot x context-hash) | Short (mins) | ANY filter/mode/context/profile change; config bump |
| Pair-candidate sets | Short | Pool change (optional) |

Never cache: DYNAMIC theta (weather/mode/slot); anything on the write path.
**Safety-critical rule:** any hard-constraint change (diet/allergen/Jain/weaning/fasting) MUST immediately invalidate the user's top-7 cache. Correctness over latency on safety.

## B9. Failure Strategy / Fallback Matrix

Principle: fail closed on safety/correctness; degrade gracefully on transient enhancers.

| Failure | Behaviour | Class |
|---|---|---|
| Config missing / invalid at load | Fail closed - refuse to boot on invalid config; serve maintenance/last-known-good | Correctness |
| KB version mismatch | Fail closed at boot - refuse mismatched KB; log | Correctness |
| Weather API unavailable | Degrade - m_weather -> neutral (0), stamp weather=unavailable; recs still valid (weather is a boost, never a filter) | Enhancer |
| Recommendation timeout | Serve best-available - cached top-7 or reduced-compute (skip diversify; top-scored + no-dup); never hang; log | Enhancer |
| Partial catalogue / phi missing | Exclude dishes lacking valid phi; serve rest; log gap. Never score a broken vector | Correctness |
| Unknown/unmapped ingredient | Fail closed on that dish - breaks allergen derivation (safety); exclude until ingredient join resolved | Safety |

---

*End Phase 2 Final. Phase 3 (Architecture) builds every table with its ownership class, lifecycle, integrity, cache, and failure behaviour from this document. Phase 4 validates at 500/5k/50k/500k dishes and up to 5M users.*
