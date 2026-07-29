# RFC-DERIV-001 — Apply D4's per-slot blend (`blend_slot`), currently dead config

- **Status:** APPLIED (2026-07-29 — founder sign-off given; `validate.py` 20/20, see PKB D-012)
- **Author:** Claude Code
- **Date:** 2026-07-29
- **Type:** Spec correction (implementation was missing a piece of an already-frozen derivation)
- **Affects:** `ghar_re/profile.py` (`derive_theta`, D4 section)
- **Related:** D1–D7 FROZEN §4 D4 (line 140), `config/derivation_params.yaml` (`D4_blend.slot_offsets`)

---

## 1. Why this RFC exists

The frozen D1–D7 spec's D4 derivation defines the origin↔local blend as **per meal-slot**, not a
single value:

```
blend_slot[breakfast]=max(blend,0.80) ; blend_slot[lunch]=blend-0.10 ; blend_slot[dinner]=blend
```

`config/derivation_params.yaml` already carries the exact numbers (`D4_blend.slot_offsets:
{breakfast_min: 0.80, lunch_delta: -0.10, dinner_delta: 0.0}`), but `ghar_re/profile.py::derive_theta()`
never reads them — `Theta.blend` is set once from the base D4 formula and used as-is by
`m_palette()` (`ghar_re/scoring.py`) for every slot. This is a straight implementation gap against
an already-frozen rule (not a new rule), found in the 2026-07-29 RE audit.

## 2. Proposed change (additive to Theta construction, no formula rewrite)

After the existing D4 base-`blend` computation (unchanged — D3's adventurousness still reads the
base `blend`, per spec, not the slot-adjusted one), compute the slot-adjusted value using
`ctx["slot"]` and `D4_blend.slot_offsets`, and use *that* as `Theta.blend` (the field `m_palette`
actually consumes):

```python
so = d4["slot_offsets"]; slot = ctx["slot"]
if slot == "breakfast": blend_slot = max(blend, so["breakfast_min"])
elif slot == "lunch":   blend_slot = min(max(blend + so["lunch_delta"], 0.0), 1.0)
else:                   blend_slot = min(max(blend + so["dinner_delta"], 0.0), 1.0)  # dinner
```
`Theta.blend` becomes `round(blend_slot, 4)` (was `round(blend, 4)`). The pre-adjustment value is
kept in `meta["blend_base"]` for explainability/debugging — nothing else about D4 changes.

## 3. Real, measured impact (not hypothetical — computed against the live catalogue)

Example household: migrant, home_state=Punjab, current_state=Maharashtra (base blend = 0.745,
identical across all 3 slots today — the bug).

| Dish | Slot | `m_palette` today | after fix | blend used |
|---|---|---|---|---|
| Sarson Ka Saag (Punjab, home) | breakfast | 0.783 | **0.830** | 0.745 → 0.80 |
| Sarson Ka Saag (Punjab, home) | lunch | 0.783 | **0.698** | 0.745 → 0.645 |
| Sarson Ka Saag (Punjab, home) | dinner | 0.783 | 0.783 (unchanged) | 0.745 → 0.745 |
| Puran Poli (Maharashtra, local) | breakfast | 0.367 | **0.320** | 0.745 → 0.80 |
| Puran Poli (Maharashtra, local) | lunch | 0.367 | **0.452** | 0.745 → 0.645 |
| Puran Poli (Maharashtra, local) | dinner | 0.367 | 0.367 (unchanged) | 0.745 → 0.745 |

Direction matches the spec's intent: breakfast leans home-palette (tradition-bound), lunch leans
more local (adapts faster), dinner is unaffected. **This also affects non-migrant households** —
their base blend is 1.0, but lunch still becomes `1.0 - 0.10 = 0.90`, i.e. every household gets a
small local-palette allowance at lunch specifically; breakfast and dinner are unaffected for
non-migrants (`max(1.0, 0.80)=1.0`, `1.0+0=1.0`).

**Not determinism-preserving in the RFC-ERR-001 sense** — unlike item 1, this intentionally changes
scoring for real (well-formed) requests at breakfast and lunch. The acceptance gate here is
*directional correctness*, not byte-for-byte regression: `validate.py`'s existing checks must still
pass (none of them assert an exact palette score that this would break), and a new check should
confirm `blend` now varies by slot instead of being constant.

## 4. Non-goals

- No change to the D4 base-blend formula, `local_palette`, or `region` derivation.
- No change to D3 (adventurousness) — it continues reading the base (pre-slot) `blend`.
- No change to any other BASE module or to GAIN_Q15/pairing.

## 5. Acceptance criteria

- [x] `blend` varies by slot for a migrant household (breakfast ≥ base ≥ lunch, matching the spec's
      `max`/`-0.10` rule); dinner equals the base value. Verified: breakfast=0.80, base=0.745,
      lunch=0.645, dinner=0.745.
- [x] `validate.py`'s existing 17 checks all still pass unchanged.
- [x] New checks (18-20): blend varies by slot; dinner == base; home-aligned dish's `m_palette` is
      higher at breakfast than lunch, local-aligned dish is the reverse. Suite now 20/20.

## 6. Rollback

Revert `Theta.blend` to the base (non-slot) value. Purely a formula-input change inside
`derive_theta`; no schema/API/config shape changes, so rollback is a one-line revert.
