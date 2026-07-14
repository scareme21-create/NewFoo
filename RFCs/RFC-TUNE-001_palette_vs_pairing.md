# RFC-TUNE-001 — Palette-vs-Pairing weight tuning (migrant households)

**Date:** 2026-07-07 · **Type:** parameter tune (no spec-form change) · **Status:** proposed → awaiting sign-off
**Touches:** `base_weights.yaml` (W_PALETTE), `pairing_rules.yaml` (lambda_pair) → both bumped to config_version 1.1
**Register lines to add:** Core Spine S2 B9 (W_PALETTE) and S4 §7 (lambda_pair) both marked "tune"; record this RFC against them.

## Problem
For migrant households, foreign-region coherent plates rank in the top 7 above the household's own
home-region plates. Observed (dinner, veg, awesome_taste):
- Punjabi→Mumbai: a Bengali plate at #3 and two South plates at #4–5, above good Punjabi plates.
- Bengali→Bengaluru: only 2 of 7 plates Bengali; 5 South Indian.

## Root cause (verified against the real engine on the seeded catalogue)
1. D4 blend caps a migrant's home-palette contribution (`blend·1.0 + (1-blend)·local` ≈ 0.77 at blend 0.73,
   vs 1.0 for a non-migrant). This compresses BASE scores into a narrow band.
2. `plate_score = (s_d+s_l)·(1+lambda_pair·compat)` with lambda_pair=0.5 lets compat swing the score up to 3×
   (×0.5..×1.5). A high-compat foreign plate (veg-dry + dal_lentil liquid: b_balance+b_protein, no taste overlap → compat 0.6)
   is boosted ×1.3 and leapfrogs a home plate with modest compat (North sabzi+kadhi: same-taste penalty → compat 0.1..−0.2).
It bites migrants specifically, worst when the home cuisine's typical pairings score low compat.

## Fix (config only)
- `W_PALETTE` 1.00 → **1.25** — widen the home/local-vs-foreign gap that blend diluted.
- `lambda_pair` 0.5 → **0.30** — reduce compat leverage (still meaningful: ×0.7..×1.3).

## Evidence (top-7 zone composition: HOME / LOCAL / OTHER)
| case | baseline | after |
|---|---|---|
| Punjabi→Mumbai (mig) | 4 / 0 / **3** | 6 / 1 / 0 |
| Tamil→Pune (mig) | 6 / 0 / **1** | 6 / 1 / 0 |
| Bengali→Bengaluru (mig) | 2 / 5 / 0 | 3 / 4 / 0 |
| Punjabi→Punjab (non-mig) | 6 / – / 1 | 6 / – / 1 |
| Tamil→Chennai (non-mig) | 6 / – / 1 | 6 / – / 1 |

- Functional obedience: **11/11 pass** under the new config (identical to baseline; no regression).
- Latency: in-memory p95 ≈ 9 ms (unchanged).

## Residuals (accepted / flagged, not fixed by this RFC)
1. **Bengali→Bengaluru 3 home / 4 local.** Home now leads but local (South) still heavy — a catalogue
   depth asymmetry (more South veg dry + dal_lentil pairs than Bengali), not a scoring bug. Within
   acceptable "migrant adopts local" behaviour; forcing more home would need catalogue depth or a
   blend-aware palette term.
2. **Non-migrant rank #7 = one foreign plate** (Mochar Ghonto + Tok Dal). A single high-compat plate lands
   at the bottom of the 7 for non-Bengali households. Minor; reads as light variety.

## The properly-targeted (v2) fix
Root cause is blend diluting palette *only for migrants*, but W_PALETTE is global. The surgical fix is a
blend-aware palette confidence `conf_palette = f(blend)` (higher when migrant) — i.e. the per-signal
confidence calibration already deferred as **SP-F3**. This RFC is the pragmatic v1 global-lever stand-in.
