# RFC-CALIB-001 — Implement the cold-start calibration grid (apply calibration_matrix_spec v1)

- **Status:** APPLIED (2026-07-31, validate.py 87/87) — required building the frozen §1 distance
  `d(a,b)` fresh (`ghar_re/distance.py`, never existed before); see `06_DECISIONS.md` D-021
- **Author:** Claude.ai spec review (design), for Claude Code implementation
- **Date:** 2026-07-30
- **Type:** new engine mode + generator (v1-inert; banks v2 training data only)
- **Affects:** `ghar_re/` (calibration assembler + planted-negative selector), `ghar_api/` (calibration
  mode on the recommend surface), `final-dish.tsx` (post cell-role tap payload), config (new thresholds)
- **Applies (authoritative spec — READ FIRST):**
  `Code/docs/Repo Docs/01 Recommendation Engine/ghar_calibration_matrix_spec_v1_FROZEN -- todo.md`
  (path updated 2026-07-31 — consolidated from the old sibling `Repo/Docs/` repo)
- **Related:** Core Spine §1 §4 (frozen shown-not-tapped rule), §2A (hard filters A1–A6), DB Phase 2
  (3+2 grid), migration 011 (`calibration_completed_at`), SP-F1 (v2 consumer), models.py/db.py
  (`FeedbackRequest` → `signal_event`, already generic across `calibration|selection|adhoc_filter|cooked`)

> **Read the frozen calibration spec above before implementing.** This RFC does not restate the
> mechanics — it wires them. If code and spec disagree, the spec wins: STOP and report.

## 1. Why this RFC exists
`final-dish.tsx` today shows 15 top-ranked `/v1/recommend` dishes — all good fits, no planted
negatives, no `cell_role`, and no writes (confirmed: 0 `event_source='calibration'` rows in live
`signal_event`). The frozen calibration spec (just authored) defines the 3×5 grid, the safety
invariant, the selection constraints, and completion semantics. This RFC implements them.

## 2. What is already solved (no work)
- **Write path:** `/v1/feedback` → `signal_event` via `db.log_signal` is already generic and accepts an
  arbitrary `payload` — `cell_role`/`slot`/`tapped`/`timestamp` fit with **zero backend schema change**
  (verified models.py + db.py). No `/v1/calibration` endpoint is created.
- **Expected positives:** top-N-by-`BASE×GAIN` already exists; calibration adds only the §3.1 diversity
  constraint on top.
- **`calibration_completed_at`:** column exists live (migration 011), currently NULL — just needs the
  §6 write rule.

## 3. What this RFC builds
1. **Calibration mode on the recommend surface** (spec §5): same filters→BASE→GAIN pipeline; a new
   assembler produces the §3 grid of **single heroes** (pairing/assemble-7 bypassed). Mode enum
   extensible; preview/debug NOT built (CALIB-F2).
2. **Planted-negative selector** (spec §3.2): from the post-hard-filter pool, pick 2 dishes that are
   slot-appropriate (`m_slot>0`), pass the recognizability floor (`sig ≥ sig_floor`, non-experimental),
   are low `m_palette`, are diverse across regions, and satisfy `d(neg, each pos) ≥ theta_calib_sep`
   (reusing the frozen §1 `d(a,b)`). Deterministic.
3. **Expected-positive diversity** (spec §3.1): ≤1 dish per cuisine cluster among the 3 positives.
4. **Cell-role tap payload** (spec §4/§5): `final-dish.tsx` posts each tap to `/v1/feedback` with
   `event_source='calibration'`, `payload={cell_role, slot, tapped, timestamp}`.
5. **Completion write** (spec §6): stamp `calibration_completed_at` on finish/skip; bank
   `tap_count`/coverage as soft signals. No tap-count gate; screen stays skippable.
6. **New config thresholds:** `sig_floor`, negative `m_palette` ceiling, `theta_calib_sep`, role counts
   (3/2) — named config keys, loaded→validated→frozen. No hard-coding.

## 4. Safety invariant (spec §2 — enforced + tested)
Every calibration dish (both roles) passes ALL hard filters A1–A6 for the household. Selection reads
BASE only on the post-filter eligible pool. A planted negative is a taste miss, never a
safety/constraint exception. This is a required safety test, not guidance.

## 5. Non-goals
- No new learning algorithm — the shown-not-tapped soft-negative rule is frozen (Core Spine §1 §4);
  this RFC generates+banks+labels only.
- No `/v1/calibration` endpoint (mode on recommend instead).
- No follow-up probe in v1 (deferred CALIB-F1) — a genuine cross-regional like re-expresses in live
  behaviour and v2 learns it then; probe is analytics-gated friction, not built now.
- No tap-count completion gate; no change to `S_pref` (v1-inert).
- No change to assemble-7 / normal-mode output.

## 6. Acceptance criteria
- [ ] Normal-mode `recommend()` output is **byte-identical** before/after this RFC (touches nothing in
      the live scoring path — prove it).
- [ ] Calibration mode returns exactly 3 slots × 5 dishes; 3 expected-positive + 2 planted-negative per
      slot; roles assigned server-side, not surfaced in the response's user-visible fields.
- [ ] **Safety:** every one of the 15 dishes passes A1–A6 for the household — tested on a strict fixture
      (e.g. Jain + peanut-allergy + veg household: no planted negative violates any filter).
- [ ] Planted negatives satisfy `sig ≥ sig_floor`, non-experimental, low `m_palette`,
      `d(neg, each pos) ≥ theta_calib_sep`; the 2 negatives are cross-region diverse.
- [ ] Expected positives are ≤1 per cuisine cluster.
- [ ] Generation deterministic: same profile+context → identical 15 dishes and roles across 10 runs.
- [ ] Taps post to `/v1/feedback` with `event_source='calibration'` and the §5 payload; rows land in
      `signal_event`. No backend schema change.
- [ ] `calibration_completed_at` stamped on finish/skip; screen skippable; no tap-count gate.
- [ ] New thresholds live in config (loaded→validated→frozen); nothing hard-coded.
- [ ] `validate.py`: passes, zero regressions against the pre-RFC green baseline.

## 7. Rollback
Revert `final-dish.tsx` to the plain top-15 fetch; remove the calibration mode + planted-negative
selector; drop the new config keys. No schema/API-shape change (feedback channel and column pre-exist),
so rollback is code-only.

## 8. Follow-up items (not this RFC)
- **CALIB-F1** — follow-up probe on a planted-negative tap, if analytics later justify the friction.
  (Lives in the calibration spec's register.)
- **SP-F1** — v2 `S_pref` activation is the consumer of this banked data (Core Spine register).
- **CALIB-F2** — engine preview/debug modes reusing the mode seam.
