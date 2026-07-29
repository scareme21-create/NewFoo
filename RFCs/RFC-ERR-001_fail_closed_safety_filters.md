# RFC-ERR-001 — Fail-closed error handling inside the RE safety filters

- **Status:** APPLIED (2026-07-29 — founder sign-off given; `validate.py` 17/17, see PKB D-010)
- **Author:** Claude Code
- **Date:** 2026-07-24
- **Type:** Frozen-layer change (engine error path only — no behavioural/scoring change)
- **Affects:** `ghar_re/engine.py` (the filter loop), `ghar_re/filters.py` (per-dish eval)
- **Related:** Error Handling & Resilience Spec §1, §2, §21 step 5; `ghar_errors.SafetyError`

---

## 1. Why this RFC exists

The Resilience Spec's Principle 1 (§1) requires: **safety fails closed**. If evaluating
a hard/safety filter for a dish errors, that dish must be **excluded** (never included),
and the run continues; if the safety subsystem as a whole can't be evaluated, the
**request is refused** (503). Today `engine.py`'s filter loop calls
`filt.pass_filters(d, th)` unguarded — a malformed dish or an unexpected error there
would **bubble as a 500**, i.e. fail *open* on the request (no result) rather than
failing *closed* on the dish (drop it, keep going). That contradicts §1/§2.

Because `engine.py`/`filters.py` are frozen, this correction is RFC-gated (per CLAUDE.md
change-discipline) rather than a silent edit.

## 2. Proposed change (additive, error-path only)

In `engine.py` step 1 (the per-dish filter/score loop), wrap the per-dish safety
evaluation:

```
try:
    ok, reason = filt.pass_filters(d, th)
except Exception:
    # fail closed: exclude this dish, log SAFE003, continue (Resilience §1)
    filtered_out += 1
    continue
if not ok:
    filtered_out += 1
    continue
```

And, where the safety *inputs* themselves are unusable (e.g. the allergen set can't be
resolved at all), raise `SafetyUnavailableError` (SAFE001) so the request is refused
(503) rather than served unfiltered — this pairs with the startup safety-reference
check already added in §21 step 3.

## 3. Determinism (the key guarantee)

The wrapper changes behaviour **only on the error path**. For a well-formed catalogue no
exception is raised, so the eligible set, scores, ordering, and the assembled 7 are
**byte-for-byte identical**. Therefore the fixed-input regression (`ghar_re/validate.py`,
currently 16/16) must remain green with this change — that is the acceptance gate.

## 4. Non-goals

- No change to any filter rule, threshold, diet/allergen/Jain logic, or scoring.
- No change to `assemble-7`, pairing, or BASE/GAIN.
- Does not introduce per-hard-filter removal *counts* (that is a separate, also-RFC-gated
  addition — see the logging note in PKB D-004).

## 5. Acceptance criteria

- [x] `validate.py` stays 16/16 (determinism preserved) — now 17/17 with the new check.
- [x] A synthetic malformed dish is **excluded**, not surfaced as a 500 (new negative test).
- [x] Unresolvable safety inputs → `SafetyUnavailableError` (503), never an unfiltered pool
      (pre-existing startup check, `ghar_api/app/main.py:66` — unaffected by this change).

## 6. Rollback

Remove the try/except wrapper and the `SafetyUnavailableError` raise. Purely additive, so
rollback restores the exact prior behaviour.
