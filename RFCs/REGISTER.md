# Ghar RFC Register

Tracks RFC-gated changes to frozen / spec-level layers (engine, config, contract).
Silent edits to frozen layers are not allowed — each lands as an RFC recorded here.

| RFC | Title | Type | Status | Date | Touches |
|-----|-------|------|--------|------|---------|
| [RFC-TUNE-001](RFC-TUNE-001_palette_vs_pairing.md) | Palette-vs-Pairing weight tuning (migrant households) | parameter tune | APPLIED (config v1.1) | 2026-07-07 | `base_weights.yaml`, `pairing_rules.yaml` |
| [RFC-ONBOARD-001](RFC-ONBOARD-001_onboarding_contract_reconciliation.md) | Reconcile onboarding contract to canonical 5-screen flow | spec correction | APPLIED (16/16 green) | 2026-07-10 | `ghar_re/`, `config/filters.yaml`, `ghar_api/`, DB profile storage, validation harness |
| [RFC-ERR-001](RFC-ERR-001_fail_closed_safety_filters.md) | Fail-closed error handling inside the RE safety filters | frozen-layer change (error path) | APPLIED (validate.py 17/17) | 2026-07-29 | `ghar_re/engine.py`, `ghar_re/validate.py` |
| [RFC-DERIV-001](RFC-DERIV-001_d4_slot_blend.md) | Apply D4's per-slot blend (`blend_slot`), currently dead config | spec correction | APPLIED (validate.py 20/20) | 2026-07-29 | `ghar_re/profile.py` |
| [RFC-CADENCE-001](RFC-CADENCE-001.md) | Wire `non_veg_cadence` (D6) as a soft BASE module `m_cadence` | new BASE module (frozen-layer addition) | APPLIED (validate.py 26/26) | 2026-07-29 | `ghar_re/profile.py`, `ghar_re/scoring.py`, `config/base_weights.yaml`; also filed as Core Spine SP-F19 + D1–D7 D-F8 |
| [RFC-PAIR-001](RFC-PAIR-001.md) | Pairing gate: conform to frozen S4 + set coherence strictness deliberately (Rev 2) | spec correction + product decision | APPLIED (validate.py 37/37; theta_region=0.5 interim, eval deferred by founder) | 2026-07-29 | `ghar_re/pairing.py`, `config/pairing_rules.yaml`; supersedes `RFC-PAIR-001_cuisine_dist_correction.md` |
| [RFC-KB-001](RFC-KB-001.md) | Wire `region_slot_prior` (KB §R2) into BASE as `PRIOR[zone][slot](x)` | new BASE module (frozen-layer addition) | APPLIED (validate.py 49/49) | 2026-07-30 | `ghar_re/scoring.py`; consumes `config/knowledge_base.yaml` (D-011) |
| [RFC-CUISINE-002](RFC-CUISINE-002.md) | Serve the Plan cuisine filter from the live `cuisine_group` master (`GET /v1/cuisines`) | new read endpoint + frontend wiring | APPLIED | 2026-07-31 | `ghar_api/app/main.py`, `ghar_api/app/db.py`, `ghar_api/app/models.py`, `foofoo/src/app/plan.tsx`, `foofoo/src/lib/gharApi.ts` |
| [RFC-CUISINE-001](RFC-CUISINE-001.md) | Request-time cuisine preference as a soft BASE module `m_cuisine_pref` + context-aware `conf_k` damping on `m_palette` | new BASE module (frozen-layer addition) | APPLIED (validate.py 61/61) | 2026-07-31 | `ghar_re/scoring.py`, `ghar_re/profile.py`, `config/base_weights.yaml`, `ghar_api/app/models.py`, `ghar_api/app/main.py`; also filed as Core Spine SP-F21 |
| [RFC-KB-002](RFC-KB-002.md) | Wire `comfort_hero` (KB §R3) into `m_weather` as the regional comfort-set gate | behavior change to an existing BASE module (frozen-layer) | APPLIED (validate.py 75/75; large intentional narrowing, see §5) | 2026-07-31 | `ghar_re/scoring.py`, `ghar_re/profile.py`, `ghar_re/reference.py`; also filed as Core Spine SP-F22 |
| [RFC-CALIB-001](RFC-CALIB-001.md) | Cold-start calibration grid (3 expected-positive + 2 planted-negative per slot) | new engine mode + generator (v1-inert) | APPLIED (validate.py 87/87) | 2026-07-31 | new `ghar_re/distance.py` (§1 `d(a,b)`, built fresh), new `ghar_re/calibration.py`, `config/calibration.yaml`, `ghar_re/catalogue.py`, `ghar_api/app/main.py`+`db.py`, `foofoo/.../final-dish.tsx`; also filed as Core Spine SP-F23 |
| [RFC-DIETFILTER-001](RFC-DIETFILTER-001.md) | Session Meal-Type Filter (`session_diet_scope`, hard exclude, tighten-only within the onboarding diet ceiling) | new hard filter (frozen-layer addition) + frontend wiring | APPLIED (validate.py 112/112) | 2026-08-04 | `ghar_re/filters.py`, `ghar_re/profile.py`, `ghar_re/engine.py`, `ghar_api/app/models.py`, `ghar_api/app/main.py`, `foofoo/src/lib/gharApi.ts`, `foofoo/src/app/plan.tsx`; also filed as Core Spine SP-F24 |
| [RFC-DBCONN-001](RFC-DBCONN-001.md) | DB connection liveness validation + discard-on-failure in `conn()` (conformance to already-frozen Error Handling Spec §6/§14, not a new policy) | resilience conformance fix | APPLIED (tests/test_resilience.py 13/13; validate.py 112/112) | 2026-08-05 | `ghar_api/app/db.py`; also filed as Error Handling & Resilience Spec ERR-F7 |

## Status legend
- **DRAFT** — authored, not yet approved.
- **APPROVED — IN EXECUTION** — founder-approved; steps landing per the RFC's §4 execution order.
- **APPLIED** — fully landed and validated (green suite / committed).
- **SUPERSEDED / REVERTED** — rolled back or replaced (link the replacement).
