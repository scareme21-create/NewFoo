# Ghar DB — Monitoring & Health Metrics (v1)

*The dashboards and alerts defined BEFORE coding, so instrumentation is built into the engine rather than bolted on after an incident. Grouped by purpose. The SAFETY-INVARIANT group must read zero in normal operation - non-zero is a P1. Companion to: Phase 3 Sections 1-4 + Amendments, Background Jobs runbook.*

---

## Group 1 - SAFETY INVARIANTS (target: ZERO; non-zero = P1 alert)

These map directly onto the fail-closed and safety rules. If any is non-zero, correctness/safety is compromised.

| Metric | Meaning | Source |
|---|---|---|
| `invalid_ingredient_mappings` | dishes referencing an unmapped/inactive ingredient (would break allergen derivation) | unmapped_ingredient_check |
| `allergen_cache_mismatches` | dish/user allergen cache != normalized truth | allergen_cache_check + inline verify |
| `explainability_failures` | shown plates (in-window) lacking a valid why_payload | explainability_check |
| `config_verify_failures` | boots that hit invalid config / KB-version mismatch | verify_config |
| `state_machine_violations` | meal_plan_entry rows in an impossible state | state_machine_check |
| `account_deletion_failures` | deletion jobs that did not complete | account_deletion |

*These are not performance numbers - they are correctness guarantees expressed as metrics. Any alert here blocks recommendations for affected entities (fail-closed), not just logs.*

---

## Group 2 - LATENCY / PERFORMANCE (targets from Phase 2 R4)

| Metric | Target | Notes |
|---|---|---|
| recommendation pull latency p50 / p95 / p99 | p95 < **300ms** | full filter->score->pair->assemble-7 |
| re-rank latency p95 | < **150ms** | on filter/mode change |
| cache hit % - phi vectors | high (>95%) | rebuilt only on catalogue change |
| cache hit % - top-7 | moderate | short TTL; drops on any constraint/context change (expected) |
| cache hit % - stable profile | high | invalidated on profile edit |
| cache rebuild duration | bounded | phi/allergen/autocomplete rebuild time |
| recommendation gen_ms (from recommendation_pull) | tracks p95 | in-band telemetry already logged per pull |

---

## Group 3 - RELIABILITY / FAILURE

| Metric | Meaning |
|---|---|
| recommendation_failure_rate | timeouts + fail-closed exclusions as a share of pulls |
| weather_unavailable_rate | how often m_weather degraded to neutral (enhancer degradation, expected sometimes) |
| timeout_fallback_rate | pulls served via reduced-compute/cached fallback |
| partial_catalogue_exclusions | dishes excluded for missing phi (should trend to 0 after each rebuild) |

---

## Group 4 - CAPACITY / GROWTH / COST

| Metric | Meaning |
|---|---|
| partition sizes & row counts (per event table) | growth tracking; feeds retention tuning |
| event ingest throughput | pulls/sec, plates/sec, signals/sec, analytics/sec |
| storage by family | trustworthy vs analytics vs catalogue (validates the retention asymmetry is working) |
| compaction / rollup lag | are daily jobs keeping up |
| next-partition-exists check | early warning before month boundary (missing = insert failure) |

---

## Group 5 - DATA QUALITY

| Metric | Meaning |
|---|---|
| `orphan_media` | polymorphic media rows with no live owner (Amendment A4 check) |
| missing_hero_image | dishes with no hero media (catalogue completeness) |
| zero_result_search_rate | share of searches returning nothing (catalogue-gap signal, F20) |
| top zero-result queries | what users seek and don't find -> catalogue backlog |
| signal_event volume | is the GOLD flowing (selections/cooked)? a drop may mean a broken write path |
| auto_draft_sig_remaining | curation progress (744 -> 0 over time, F14) |

---

## Group 6 - LEARNING READINESS (pre-v2, watch only)

| Metric | Meaning |
|---|---|
| selections per active user | is there enough behaviour to justify turning on S_pref (v2 gate)? |
| like-vs-select correlation | validating whether the "like" soft signal predicts real selections (decides if likes graduate to trusted in v2) |
| calibration completion rate | are users finishing the 3x5 cold-start? seeds S_pref |

*Group 6 is not alerting - it is the evidence base for deciding WHEN v2 personalization is safe to activate.*

---

## Alerting posture

- **P1 (page):** any Group-1 safety invariant non-zero; partition_maintenance failure; account_deletion failure.
- **P2 (ticket):** latency p95 breach sustained; cache hit % collapse; compaction/rollup lag; allergen/config check warnings.
- **Watch (dashboard only):** capacity growth, data-quality trends, learning-readiness.

*Principle: safety invariants alert loudest and act (fail-closed), performance/quality alert to be triaged, growth/learning inform decisions. Instrument all of Group 1 and the latency metrics from the first engine build - they are how we prove the safety and latency contracts hold in production.*
