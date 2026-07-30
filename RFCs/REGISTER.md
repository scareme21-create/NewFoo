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

## Status legend
- **DRAFT** — authored, not yet approved.
- **APPROVED — IN EXECUTION** — founder-approved; steps landing per the RFC's §4 execution order.
- **APPLIED** — fully landed and validated (green suite / committed).
- **SUPERSEDED / REVERTED** — rolled back or replaced (link the replacement).
