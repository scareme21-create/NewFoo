# 04 — Feature Catalog

One entry per **implemented** feature (the code we have), organised by feature.
The engine/API features are defined by the frozen specs; they are cataloged here
only as their code is built/touched.

---

## F-001 — Auth & Create ID (entry flow)

**Purpose.** Get a new user from launch to a named account before onboarding.
**Status.** Built. **Spec.** Flow PDF (User Journey).
**Flow.** Splash 1 (`index.tsx`, auto-advance) → Splash 2 (`splash-2.tsx`) →
Sign in/up (`sign-in.tsx`, live Supabase email+password) → sign-up routes to
Create ID (`create-id.tsx`, display name saved to auth metadata) → onboarding.
Sign-in routes to the (temporary) `authed.tsx` landing.
**Notes.** Supabase session is in-memory (reload drops login). Display name lives
on the **account** (auth metadata) — never part of the onboarding profile/θ — but
is also denormalized (best-effort, fire-and-forget) into `app_user.display_name`
via `POST /v1/account/display-name` (`db.upsert_display_name`), so app-side
queries/features never need a Supabase Auth Admin API call just to show a user's
name. The account-side `auth.updateUser` save is the source of truth; a failure
of the denormalized copy never blocks onboarding (2026-08-05, addresses the
`app_user.display_name` column — present since frozen migration 009 — having
been unused until now).

---

## F-002 — Onboarding flow (Screens 1–5)

**Purpose.** Capture the household profile the engine needs, as a calm 5-step
flow, then submit once at the end. **Status.** Screens 1–4 built; Screen 5 and the
`/v1/onboarding` submit pending. **Specs.** Flow PDF; `RFC-ONBOARD-001`;
RE Core Spine / D1–D7 (how answers become θ). Visual: `docs/UI: UX/ui ux.pdf`.

**Shared state.** `src/onboarding/OnboardingContext.tsx` accumulates all answers
across screens (a single submit at the end — not router params). UI field names
map to the backend `/v1/onboarding` keys; three fields are mapped at submit-time,
not renamed (documented in the file): `meatPreferences` (a preference, not an
exclusion — founder ruling), `eatOutFrequency` → `eat_out_per_week`,
`cookingObjective` → `objective`.

**Screens**
- **1 — Household** (`step-1.tsx`): household type (6 cards, label→enum locked)
  + conditional working-professionals (hidden for Single; {1,2} or {1,2,3+→3}).
  Auto-scrolls to the earner question on select.
- **2 — Location** (`step-2.tsx`): searchable home-state picker over all states+UTs
  (`indianStates.ts`; spellings match the engine's `STATE_ZONE`). "Share my
  location" uses `expo-location` (foreground permission → GPS fix →
  `reverseGeocodeAsync`) to fill current city + region; skippable/degrades on
  permission denial or lookup failure → backend falls back to home state
  (RFC-ONBOARD-001 §3 GAP5). Backend resolves `city_tier` server-side from the
  submitted city/state against `config/city_tiers_v1.csv` (`ghar_re/city_tier.py`,
  D-022) — city exact-match first, else the state's best tier, else `tier3`.
- **3 — Diet** (`step-3.tsx`): 5-choice diet (2-column grid) + conditional
  follow-ups — Jain elements (collect-only), non-veg meat **preferences** + veg-only
  days, eggetarian veg-only days. Auto-scrolls to the follow-up on select.
- **4 — Health** (`step-4.tsx`): allergies (multi-select + "Others" free-text) and
  medical conditions (multi-select + None + "Others" free-text).
- **5 — Last details** *(pending)*: age (single or eldest+youngest by household),
  who-cooks, eat-out cadence, cooking objective. Skippable by design.

**Reusable UI.** `OnboardingHeader.tsx` (progress "N of 5" + Back),
`OnboardingChips.tsx` (multi-select pills).

**Safety-critical.** Allergen chip tokens are the live allergen-table slugs
(`peanuts`, not `peanut`) — see `06_DECISIONS` D-001. Free-text ("Others")
allergies are COLLECT-ONLY and **not enforced** by the v1 engine.

**Parked / inert in v1 (HANDOVER §2B).** Granular Jain elements (engine uses the
strict flag); medical conditions (no engine logic — MVP intends to drop this screen
before launch); free-text allergies. None imply personalisation.

**Deferred wiring.** The single `POST /v1/onboarding` submit is built last (see the
network gotcha in `03_GETTING_STARTED`); `ghar_api/app/onboarding.py` holds the exact
payload→engine mapping.

---

## F-003 — Logging & observability (backend)

**Purpose.** Consistent, diagnosable logs across API / engine / DB so "did this
run, and why did it fail?" is answerable from the log — not a phone screenshot.
**Status.** Framework built (spec §16 steps 1–7). **Spec.** *Logging & Observability
Spec v1* — `docs/Code - Assisstance/ghar_logging_observability_spec_v1.md` (FROZEN
contract — format, levels, categories, required events); this entry does NOT
duplicate it.

**Package `ghar_logging/`** — `get_logger()` (normalises modules to the frozen
`ghar.*` namespaces), `init_logging()`/`shutdown_logging()`, an IST formatter, a
contextvar request-id, and a QueueHandler→QueueListener that keeps file I/O off the
async path with daily gzip rotation into `logs/archive/`.
**Wiring.** FastAPI lifespan calls init/shutdown; `RequestLoggingMiddleware`
(pure-ASGI) logs each request START/COMPLETE with a `REQ-` id; the DB pool and the
recommendation path are instrumented; `/health` is the §12 fail-closed payload.
**Config.** `GHAR_LOG_LEVEL/DIR/RETENTION_DAYS/CONSOLE` env vars (§15).
**Tests.** `tests/test_logging.py` (stdlib unittest). Engine determinism stays
guarded by `ghar_re/validate.py` (16/16).
**Deferred.** Per-hard-filter removal counts (diet/allergen/jain) need an additive
change in frozen `ghar_re/engine.py` → RFC. Seed/migration events aren't added
(that code lives in the read-only Repo). See `06_DECISIONS` D-002…D-004.

---

## F-004 — Error handling & resilience (backend)

**Purpose.** Fail safely and predictably — safety fails closed, soft signals degrade,
never sacrifice correctness for completeness. **Status.** Framework built (§21 steps
1–4, 6, 9); step 5 RFC-gated; steps 7/8 blocked/deferred. **Spec.** *Error Handling &
Resilience Spec v1* — `docs/Code - Assisstance/ghar_error_handling_resilience_spec_v1.md`
(FROZEN); not duplicated here.

**Package `ghar_errors/`** — the GharError hierarchy (§4), the governed error-code
register (§5), and `retry_transient` (bounded backoff, transient-only, §6).
**Wiring.** `install_error_handlers` maps exception → HTTP + a `{code,message,request_id}`
body; `GHAR_ENV` gates dev detail/trace vs generic prod messages; Pydantic validation →
VAL001/400; unexpected → generic 500/SYS001. Startup fails hard on bad config / empty
catalogue / empty allergen safety-reference (§10). DB layer: statement_timeout, retried
acquisition, psycopg2 → taxonomy (DB001/DB004/DB021); each write is one atomic
transaction (§12).
**Config.** `GHAR_ENV` (local|prod). **Tests.** `tests/test_resilience.py`.
**RFC-gated / deferred.** Fail-closed wiring inside the frozen engine filters →
`RFC-ERR-001` (DRAFT). Seed abort/warn (§15) lives in the read-only Repo; jobs +
circuit breakers deferred (§16, ERR-F1). See `06_DECISIONS` D-005/D-006.

---

## F-005 — Plan page cuisine filter + engine cuisine preference

**Part of** `F-008` (Plan page) — this entry covers only the cuisine filter;
see `F-008` for the page's core recommend/swap/like flow.

**Purpose.** Let the household narrow/lean the day's plates toward cuisines they
want right now — a soft PREFERENCE, never an exclusion (cuisine has no hard
filter / A7). **Status.** Built end-to-end: filter options are live, the engine
supports the boost, and `plan.tsx` sends the selection and re-fetches
immediately on every tap (no "Apply" step). **Spec.** `RFC-CUISINE-002` (live
filter options), `RFC-CUISINE-001` (the engine boost).

**Filter options (RFC-CUISINE-002).** `GET /v1/cuisines` (`ghar_api/app/main.py`)
reads active `cuisine_group` rows (`db.list_cuisine_groups`, `slug`/`display_name`,
ordered by the table's `display_order`) — no static list in the client.
`plan.tsx` fetches on mount into `cuisineGroups` state and renders the filter
dropdown from it; an empty/errored fetch degrades to a "Cuisines unavailable"
row rather than crashing the page. Retiring a group (`is_active=false`) removes
it from the filter with no code change. **Client.** `getCuisines()` in
`foofoo/src/lib/gharApi.ts`.

**Engine boost (RFC-CUISINE-001).** `RecommendRequest.cuisine_groups` (session-
scoped; never persisted to `user_profile`) flows through `ctx["cuisine_groups"]`
into `Theta.selected_cuisine_groups` (`ghar_re/profile.py`). Two BASE-layer
effects in `ghar_re/scoring.py::base_score`, both inert when the list is empty:
(1) `m_cuisine_pref` adds `+W_CUISINE_PREF` (config, default 0.90) to dishes
whose `cuisine_group` is in the selection — additive, positive-influence only,
a DIFFERENT granularity from `m_palette`'s 8-zone map; (2) a selection damps
`m_palette`'s own authority via the Core Spine §B9 `conf_k` hook
(`PALETTE_DAMP_ON_CUISINE`, default 0.60) — "for this request, care less about
my normal regional prior" — so the explicit request can materially compete with
the home-palette anchor rather than just nudge within it. Frozen invariant
(RFC §3.3, verified in `validate.py` against the live tuned `W_PALETTE=1.25`,
not the RFC's illustrative 1.00): an explicit request visibly leans the 7
toward it while the home region's dishes still appear, lower, never excluded.
Unknown/invalid group values are silently inert (soft signal fails open, no
400). Selections are banked as a `signal_event(event_source='adhoc_filter')`
row (`cuisine_groups` + selection count) — the v2 `S_pref` cuisine-affinity
training signal (SP-F1) — via the existing generic `db.log_signal`, zero schema
change.
**Frontend wiring (2026-07-31, follow-up to RFC-CUISINE-001's scope which only
covered the filter copy).** `plan.tsx`'s per-slot `/v1/recommend` calls now pass
`filters.Cuisine` as `cuisine_groups`; the load effect depends on it, so toggling
a cuisine in the dropdown re-fetches the day immediately with the new selection
applied — no separate "Apply" step.

---

## F-006 — Regional weather comfort-hero gate (`m_weather`)

**Purpose.** A same-day weather boost (rain/heatwave/cold) should surface the
household's OWN regional comfort dish (e.g. khichdi for a Bengali household in
the rain) — never a generic pan-India dish that merely carries the right tag.
**Status.** Built. **Spec.** Core Spine §B7 (frozen behavioural contract);
`RFC-KB-002` (this RFC, wires `config/knowledge_base.yaml`'s `comfort_hero`,
KB §R3).

**Wiring.** `ghar_re/scoring.py::_comfort_set(condition, home_state,
local_state, comfort_hero)` resolves each state to its comfort-hero cell via
`SUBZONE_OF_STATE` (`ghar_re/reference.py`, derived from KB §R3's own named
sub-zone keys — `West_Maharashtra`, `West_Gujarat`, `South_TamilNadu`,
`South_Kerala`, `East_Bengal`) → falls back to the broad zone → empty if
neither cell exists. The household's `comfort_set` = `UNION(home, local)` —
boolean, unweighted, deduplicated (deliberately NOT D4's blended `region`
scalar, KB-F12 stays deferred — a set membership test is a category error on
a blend). `m_weather`'s three POSITIVE branches (rain/heat-cooling/cold-warming)
now require `dish.slug in comfort_set` in addition to the existing generic tag
— a narrowing AND. Negative/demote branches are unchanged (ungated; the spec
ties no regional set to them). `Theta.current_state` (new field,
`ghar_re/profile.py`) carries the raw Q4 state so `m_weather` can resolve the
local side independently of `region_zone`/`local_palette` (which mix in city
names and aren't state-precise).
**Measured impact (RFC-KB-002 §5, live catalogue).** A large, intentional
narrowing: e.g. rain-eligible dishes per household drop from 193 (any
rainy/fried dish, any household) to 1–5 (only that household's authored
regional heroes). Some (condition, zone) cells have no authored heroes at all
(Karnataka rain; Central/Northeast summer; West/Central/Northeast cold) →
empty `comfort_set` → no positive weather boost there today — a disclosed KB
coverage gap (`KB-F13`, registered in the KB doc), not a bug.
**Tests.** `ghar_re/validate.py` KB-WEATHER block (union/dedup, cross-region
independence, non-migrant collapse, narrowing, empty-cell fail-open, KB
content guard, determinism).

---

## F-007 — Cold-start calibration grid (Final Dish)

**Purpose.** Bank gold-standard tap/not-tap training signal for v2 personalization
(`S_pref`, `SP-F1`) during onboarding, without changing any v1 recommendation.
**Status.** Built. **Spec.** `Code/docs/Repo Docs/.../ghar_calibration_matrix_spec_v1_FROZEN -- todo.md`
(frozen contract); `RFC-CALIB-001` (this RFC, applies it).

**The grid.** 3 slots (breakfast/lunch/dinner) × 5 dishes = 3 engine-predicted
**expected-positives** (top `BASE×GAIN`, ≤1 per `cuisine_group` cluster) + 2
**planted-negatives** (safety-legal, recognizable, low regional fit, meal-class-
distant from every positive). Roles are engine-assigned and NEVER surfaced to
the user — `final-dish.tsx` shows 15 plain tappable dishes; a shown-not-tapped
dish is the frozen soft-negative learning signal (Core Spine §1 §4), already
defined, not redefined here.

**Engine.** `ghar_re/calibration.py::assemble_calibration` — a MODE on the
normal recommend pipeline (`/v1/recommend` with `mode: "calibration"`), not a
separate endpoint: identical hard-filter (fail-closed, RFC-ERR-001) + `BASE×GAIN`
scoring pass as normal mode, only the assembler differs (single heroes, no
pairing/assemble-7). `ghar_re/distance.py` provides the frozen Core Spine §1
meal-class distance `d(a,b)` (φ-block deltas, `config/distance_weights.yaml`) —
built fresh for this RFC (it didn't exist anywhere before) and reused by the
separation check `d(negative, each positive) ≥ theta_calib_sep`. Thresholds
(`sig_floor`, `negative_palette_ceiling`, `theta_calib_sep`, grid counts) live in
`config/calibration.yaml`, empirically calibrated against the live catalogue.

**Write path (zero schema change).** Each tap posts to `/v1/feedback`
(`event_source='calibration'`, `payload={cell_role, slot, tapped, timestamp}`)
via the existing generic `db.log_signal`. The calibration pull itself still
logs to `recommendation_pull`/`recommendation_plate` like any normal pull — that's
the "shown" record v2 needs to ever compute shown-not-tapped from the tapped
subset. `calibration_completed_at` (`user_profile`) is stamped via the existing
`/v1/onboarding` submit (`calibration_completed: true`) on Finish OR Skip — an
engagement marker, never a tap-count gate; the screen is fully skippable.
**v1-inert:** `S_pref` stays 0; normal-mode `recommend()` output is
byte-identical (proven in `validate.py`).

**Frontend.** `foofoo/src/app/onboarding/final-dish.tsx` fetches calibration
mode per slot, tracks `cellRole`/`heroDishId` per dish (never rendered), posts
each tap, and stamps completion on Finish.

**Known data gap (flagged, not fixed here).** `dish_feature_vector` (backing
`ingredient_idf`/`base_ingredients`) is completely empty in the live DB —
`distance.py`'s ingredient-cosine block degrades to a flat constant for every
pair (harmless to threshold comparisons, but no real ingredient signal yet);
this also means the existing `pairing.py` "not_same_base" hard gate has been a
silent no-op since it was written. Catalogue/seeding fix, out of scope here.

**Tests.** `ghar_re/validate.py` DISTANCE + CALIB blocks (safety invariant on a
strict Jain+peanut fixture, exact 3+2 shape, both diversity constraints,
negative-selection constraints, determinism, normal-mode non-regression, config
frozen at load). Frontend (2026-07-31, backlog #13):
`foofoo/src/app/onboarding/__tests__/final-dish.test.tsx` — render-smoke +
placeholder degrade, the skippability regression (Finish/Skip never disabled,
at 0 or many likes), and a tap-posts-cell_role test proving the role never
renders as visible text.

---

## F-008 — Plan page (Day View, the app's Home)

**Purpose.** Show the household's ranked daily plates (breakfast/lunch/dinner)
and let them swap the decision dish or like one, live from the engine.
**Status.** Built. **Spec.** UI/UX "Plan Page" (`ui ux.pdf` slides 10-11);
no frozen RE-spec section governs the screen itself (it's a client over
`/v1/recommend`/`/v1/feedback`/`/v1/analytics` — the recommendation *logic* is
governed by the Core Spine, referenced not restated). Cuisine filter specifics:
`F-005`; Meal Type filter specifics: `F-010`. **File.** `foofoo/src/app/plan.tsx`.

**Load.** On mount (and again whenever the cuisine filter selection changes,
`F-005`): one `POST /v1/recommend` per slot (`getRecommendation`, inline
`modes: []`, live `cuisine_groups`). Rank 1 → the meal card's main dish; ranks
2..k → the swipeable "Options" row. If ANY slot fails or returns zero plates
(offline, API down, no stored profile), the whole day falls back to a
hardcoded placeholder (`PLACEHOLDER_DAY`/`DAY`) rather than a partial mix of
real and fake data — `usingSample` drives a "couldn't reach the kitchen" note.
`plateToDish()` maps a `Plate` → the card's `Dish` shape (name, `why`→desc,
tags, time/calories/difficulty, `image_public_id`, and the catalogue ids
needed for feedback).

**Swap (Options → main).** `swapMain()` is a POSITIONAL swap: the tapped
option becomes the main, and the old main takes that option's exact slot
(never jumps to the front) — options stay visually stable except for the one
cell that changed. Best-effort posts `event_source='selection'` to
`/v1/feedback` with `select={plate_type, hero_dish_id, pair_dish_id,
support_carb_dish_id, state:'selected'}`, which upserts `meal_plan_entry` —
only when live data supplies real dish ids (the placeholder day has none, so
a swap there is purely local/visual).

**Like.** `toggleLike()` flips a local `liked` set (heart fill) and, on the
transition to liked with a real dish id, posts `POST /v1/analytics`
(`event_type='like'`) — raw UX telemetry (`analytics_event`), engine-**inert**
in v1, kept apart from the trusted `signal_event` family. Un-like and the
placeholder day never post anything. Dislike is dormant (no UI, no event) —
a deliberate v1 scope decision, not an oversight.

**Cuisine filter + "Cal".** See `F-005` for the cuisine filter itself. "Cal" is
a pure display toggle (`showCal`, shows/hides calories in `metaLine()`) —
never sent to the engine; it doesn't change what's recommended, only what's
shown.

**Images.** `dishImageUrl()` (`foofoo/src/lib/images.ts`) builds a sized
Cloudinary delivery URL from each plate's `image_public_id`; absent → a muted
placeholder tile. Never load-bearing (`D-009`).

**Known gaps (tracked elsewhere, not re-tracked here).** Week view, Grocery
button, and the other bottom-tab destinations are stubs (backlog item #15).

**Tests.** `foofoo/src/app/__tests__/plan.test.tsx` (2026-07-31, backlog #13):
`metaLine` and the positional swap (`applySwap`, extracted from `swapMain` so
it's testable — same behavior, now pure + exported) are fully unit-tested; one
render-smoke test proves the page mounts and degrades to the sample day when
`/v1/recommend` is unreachable. Backend correctness (`/v1/recommend`,
`/v1/feedback`, `/v1/analytics`) is covered separately by `ghar_re/validate.py`
+ `tests/test_resilience.py`.

---

## F-009 — Crash reporting (Sentry)

**Purpose.** Know when the app crashes in the field instead of relying on the
founder (non-technical) to notice and describe it. **Status.** Code wired;
**inert until you create a Sentry project** — `SENTRY_DSN` is `""` in
`foofoo/src/config.ts`, same soft-disable convention as `CLOUDINARY_CLOUD_NAME`
(empty → feature off, no error). **Spec.** None — pure operational tooling, no
frozen spec governs it.

**Wiring.** `@sentry/react-native` (`~7.11.0`, installed via `npx expo install`
so the version matches Expo SDK 56). `foofoo/src/lib/errorReporting.ts` —
`initErrorReporting()` calls `Sentry.init()` only if `SENTRY_DSN` is set
(`sendDefaultPii: false`, matching the backend logging spec's no-PII rule;
`tracesSampleRate: 0` — crash/error reporting only, no performance tracing in
v1). Called once at the top of `foofoo/src/app/_layout.tsx`, before anything
renders, so it can catch errors from the very first frame. The whole app is
wrapped in Sentry's `<ErrorBoundary>` (outside `ThemeProvider`, so it still
catches an error inside the theme provider itself) with a plain, theme-
independent fallback screen ("Something went wrong. Please restart the app.")
instead of a white-screen crash. `npx expo install` auto-added the
`@sentry/react-native` config plugin to `app.json`'s `plugins` array (native
build integration — source maps, native crash hooks).

**Your action to activate it:**
1. Create a project at sentry.io (React Native platform).
2. Copy its DSN (Settings → Client Keys) into `SENTRY_DSN` in
   `foofoo/src/config.ts` — same file/pattern as the Cloudinary cloud name.
3. **Requires a native rebuild, not just a reload** — this touches
   `app.json`'s native plugin config, same as `expo-location`/`expo-font`
   before it. A plain Expo Go / Metro reload will NOT pick it up.

**Not done.** No performance tracing (`tracesSampleRate: 0`), no source-map
upload configuration for EAS builds (needs `SENTRY_ORG`/`SENTRY_PROJECT`/
`SENTRY_AUTH_TOKEN` as EAS build secrets once a project exists — out of scope
until then), no user-context tagging (would need care not to send PII).

---

## F-010 — Plan page Meal Type filter ("Session Meal-Type Filter")

**Part of** `F-008` (Plan page) — this entry covers only the meal-type filter;
see `F-008` for the page's core recommend/swap/like flow, and `F-005` for the
sibling Cuisine filter.

**Purpose.** Let the household narrow a single pull to one meal type — e.g. a
non_veg user who wants "only egg dishes for today's lunch" — WITHOUT changing
their onboarding diet profile (`theta.diet` stays stable). Named "Meal Type" in
product language, deliberately not "Diet Filter", so it never implies the
profile changed. **Status.** Built end-to-end. **Spec.** `RFC-DIETFILTER-001`
(also filed as Core Spine SP-F24).

**Key difference from the Cuisine filter (`F-005`).** Cuisine is a soft
PREFERENCE (never excludes). Meal Type is a HARD EXCLUDE — it is a
session-scoped, tighten-only narrowing of the existing onboarding diet
ceiling, the same class as `ctx.weather`/`ctx.active_modes`: request-scoped,
never persisted to `user_profile`.

**Allowed-scopes table (tighten-only, server-validated).** Values `ALL | VEG |
EGG | NON_VEG`; what a household may request depends on their onboarding
`theta.diet`:

| theta.diet   | Allowed session_diet_scope        |
|--------------|------------------------------------|
| veg          | ALL, VEG (ALL==VEG — no real narrowing; filter hidden client-side) |
| eggetarian   | ALL, VEG, EGG |
| non_veg      | ALL, VEG, EGG, NON_VEG |

A request outside this table is **rejected server-side** — silently defaults
to `ALL` for that pull and surfaces a warning (`RecommendResponse.warnings`),
never a 400 (a genuine out-of-range value most likely means a client bug, not
hostile input — the pull should still succeed). If the narrowed scope has zero
eligible dishes for a slot, the honest under-fill behavior applies (Error
Handling Spec §13 — fewer than 7 plates, never a silent fallback to `ALL`).

**Engine.** `ghar_re/filters.py::SESSION_DIET_SCOPES` +
`session_diet_scope_allowed()` — the allowed-scopes table above, as code.
`pass_filters` gates on a new `A1_session_scope` predicate immediately after
the standing `A1_diet` check (both must pass; EGG means STRICTLY
`dish.diet=='egg'`, not "veg-or-egg" — stricter than the eggetarian ceiling
itself). `ghar_re/profile.py::derive_theta` validates the requested scope
against the diet ceiling and sets `Theta.session_diet_scope` to the validated
(possibly-defaulted) value — never the raw, unvalidated request. A rejection
is flagged in `theta.meta` and surfaced by `ghar_re/engine.py::recommend()` as
a warning, same mechanism as the existing fasting-mode graceful-degrade.

**API.** `RecommendRequest.session_diet_scope` (`ghar_api/app/models.py`,
default `ALL`, always sent by the client) flows into `ctx["session_diet_scope"]`
and from there into `Theta`. `ThetaStamp.diet` was added so the client can
gate the filter UI. A non-`ALL` applied scope is banked as a
`signal_event(event_source='adhoc_filter', payload={session_diet_scope})` —
same channel/shape as the Cuisine filter's `adhoc_filter` row, using the
VALIDATED scope (`th.session_diet_scope`), not the raw request.

**Frontend.** `foofoo/src/app/plan.tsx` — a single-select "Meal Type" dropdown
next to Cuisine (tapping the active option clears it back to `ALL`; picking
another replaces it — never more than one at a time). Options shown are
gated client-side by the same allowed-scopes table, keyed off `userDiet`
(captured from the first live `/v1/recommend` response's `theta.diet` — the
filter stays hidden until a live response lands, rather than guessing).
**Hidden entirely for veg users** (no real narrowing possible). The server
independently re-validates every request regardless of what the client shows.
`foofoo/src/lib/gharApi.ts::getRecommendation()` gained a `sessionDietScope`
parameter (`SessionDietScope` type: `'ALL'|'VEG'|'EGG'|'NON_VEG'`).

**Out of scope (separate future RFC, Core Spine SP-F25).** `meat_exclusions`
(no-beef/no-mutton/no-pork within non_veg) — captured at onboarding but not
read by any filter today; needs an ingredient-level meat ontology + aliases,
not just this scope predicate.

**Tests.** `ghar_re/validate.py` DIETFILTER block (checks 82-91): allowed-scopes
table matches the frozen decision exactly, `ALL` is byte-identical to omitting
the field (regression, all 3 diet ceilings), VEG/EGG/NON_VEG narrowing
(non_veg household), fail-closed rejection + warning (veg/eggetarian household
requesting outside their ceiling), safety precedence unaffected (an active
peanut allergy still excludes under `scope=EGG`), determinism. Suite:
112/112, zero regressions. Frontend: `tsc --noEmit` clean; existing jest suite
unaffected (25/25).
