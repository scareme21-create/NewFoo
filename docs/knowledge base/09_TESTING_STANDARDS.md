# 09 — Testing Standards

Implementation doc (evolves with the code) — spun out of `CLAUDE.md` 2026-07-31 once the
suite was substantial enough to earn its own page (`ghar_re/validate.py` at 87 checks across
engine/config/DB-backed fixtures). Never restates the frozen specs' own required-test lists
(Error-Handling Spec §20, Logging Spec §14, execution-roadmap Phase 4) — read those for what
MUST be covered; this page is about how testing is organised and run day to day.

## Two levels
- **Unit tests** — individual functions/modules: each D1–D7 derivation, each BASE scoring
  module, filters, config load/validate/freeze.
- **Integration tests** — cross-layer behaviour: onboarding → θ → filter → score → pair →
  assemble-7, API endpoints, the seed loader.
- **Regression tests** — fixed-input, for the engine's deterministic contract: identical
  (profile + context) must produce byte-identical output; any refactor is verified against
  this before/after, never assumed safe.

## Where tests live
- `ghar_re/validate.py` — the engine's own functional + regression suite (deterministic
  obedience checks: Jain/veg/allergen/weather/fasting, plus one check-block per applied RFC).
  Not pytest — a standalone script with its own `check()`/PASS-FAIL counter, run via
  `python -m ghar_re.validate` (needs `SUPABASE_DB_URL` set, e.g. via `ghar_settings.txt`, to
  read the live catalogue+config).
- `tests/` — `test_logging.py`, `test_resilience.py` (stdlib `unittest`, run via
  `python -m unittest discover -s tests`). API/resilience-layer behaviour, not engine scoring.
- Frontend (Plan swap, Final Dish, `metaLine`, render smoke) — not yet built (tracked on the
  founder's task list; no test runner wired into `foofoo/` yet beyond `tsc --noEmit`).

## Safety rules are never optional
Allergen / Jain / veg-day / fasting / child / elder floors are enforced in code AND covered by
tests — never left to guidance alone, never weakened or skipped to make a change pass. Every
RFC that touches a safety-adjacent path (e.g. RFC-CALIB-001's planted-negative selector) gets
an explicit safety-invariant test, not an assumption that "it should be fine because filters
run first."

## Cadence (founder-set)
- Run the relevant **unit** tests after each step — fast, and a task isn't done until they
  pass with nothing previously green regressed.
- The heavier **integration / regression / safety** suite (`validate.py` in full) runs before
  a commit that touches the engine or shared logic — say it's running first. Pure-UI commits
  skip it.
- **E2E / visual** runs only on request. Never spin up the heavy suites on every small change.
- If a change legitimately alters expected output, update the affected snapshot/assertion in
  the same change and flag it for review in the summary — never edit a test only to silence a
  failure.

## Writing a new check in `validate.py`
Follow the existing pattern: one `check(name, cond)` call per assertion, named by
`AREA: what it proves` (e.g. `CUISINE: frozen invariant -- ...`), grouped under a numbered
comment block per RFC/feature. Prefer testing against the **live catalogue** (real dish names,
real config values) over synthetic fixtures where possible — several bugs this project has
caught (e.g. a stale `W_PALETTE` assumption, an empty `dish_feature_vector` table) were only
visible by asserting against real data, not idealized inputs.
