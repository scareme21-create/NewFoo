# Ghar RFC Register

Tracks RFC-gated changes to frozen / spec-level layers (engine, config, contract).
Silent edits to frozen layers are not allowed — each lands as an RFC recorded here.

| RFC | Title | Type | Status | Date | Touches |
|-----|-------|------|--------|------|---------|
| [RFC-TUNE-001](RFC-TUNE-001_palette_vs_pairing.md) | Palette-vs-Pairing weight tuning (migrant households) | parameter tune | APPLIED (config v1.1) | 2026-07-07 | `base_weights.yaml`, `pairing_rules.yaml` |
| [RFC-ONBOARD-001](RFC-ONBOARD-001_onboarding_contract_reconciliation.md) | Reconcile onboarding contract to canonical 5-screen flow | spec correction | APPLIED (16/16 green) | 2026-07-10 | `ghar_re/`, `config/filters.yaml`, `ghar_api/`, DB profile storage, validation harness |
| [RFC-ERR-001](RFC-ERR-001_fail_closed_safety_filters.md) | Fail-closed error handling inside the RE safety filters | frozen-layer change (error path) | DRAFT | 2026-07-24 | `ghar_re/engine.py`, `ghar_re/filters.py` |

## Status legend
- **DRAFT** — authored, not yet approved.
- **APPROVED — IN EXECUTION** — founder-approved; steps landing per the RFC's §4 execution order.
- **APPLIED** — fully landed and validated (green suite / committed).
- **SUPERSEDED / REVERTED** — rolled back or replaced (link the replacement).
