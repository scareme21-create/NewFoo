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
- `foofoo/src/**/__tests__/*.test.tsx` — Jest + `jest-expo` preset +
  `@testing-library/react-native` (config: `foofoo/jest.config.js`; run via `npm test` from
  `foofoo/`). Pure-logic tests (e.g. `toProfilePayload`, `metaLine`, `applySwap`) need no
  mocking. Render-smoke/interaction tests do — see "Mocking a screen" below.

## Mocking a screen (render-smoke / interaction tests)
No global `jest.setup.js`/`__mocks__` exists — each test file declares its own `jest.mock()`
calls, matching `plan.test.tsx` / `final-dish.test.tsx`'s pattern:
- `react-native-reanimated` — the package's own `mock.js` pulls in native Worklets init and
  throws under `jest-expo` (no native module registered); hand-roll a stand-in instead
  (`{ default: { View: require('react-native').View }, FadeIn: { duration: () => ({}) } }`) —
  fine as long as the screen only uses `<Animated.View entering={FadeIn...}>`, nothing fancier.
- `expo-image`, `expo-router`, `react-native-safe-area-context` (`useSafeAreaInsets` **throws**
  without a provider), `@/theme` (`useTheme`) — all need a plain mock; none of these ship a
  jest-usable default.
- Mocks for `@/lib/gharApi` functions (`getRecommendation`, `sendFeedback`, etc.) must reference
  jest.fn()s whose variable names start with `mock` (case-insensitive) — `jest.mock()` factories
  are hoisted above regular `const`s, and Jest only permits `mock*`-prefixed exceptions.
- **A hook mock that returns a fresh object literal on every call will infinite-loop any effect
  that depends on it** (e.g. `useOnboarding()` returning `{ answers: {...} }` inline breaks
  `useEffect(..., [answers])` — a NEW `answers` reference every render looks like a changed
  dependency every render). Define the returned object OUTSIDE the mock factory so the same
  reference comes back every call. This crashed the whole Jest worker process (not just failed
  the test) before it was traced — if a render test's *process* dies with a cryptic React fiber
  error ("Element type is invalid... got undefined") rather than a clean test failure, suspect
  an unstable mocked hook dependency first.
- `global.IS_REACT_ACT_ENVIRONMENT = true` (top of the test file) quiets most, not all, of
  `jest-expo`'s "act() environment" warnings on async `useEffect` state updates — cosmetic; a
  test can still pass correctly with a few of these warnings printed.
- Add `afterEach(cleanup)` from `@testing-library/react-native` in any file with more than one
  render test — without it, a still-mounting async effect from a previous test's unmounted
  component can throw during the next test's run.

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
