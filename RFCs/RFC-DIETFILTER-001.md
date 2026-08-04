# RFC-DIETFILTER-001 — Session Meal-Type Filter

Status: APPLIED (2026-08-04, validate.py 112/112, zero regressions)
Raised: 29 Jul 2026
Supersedes: earlier draft of this RFC scoped as a "diet filter" with new
has_egg/meat_types derived data — that scope is DROPPED. meat_exclusions
(no-mutton/no-beef within non_veg) is split into a separate future RFC.

## Problem
A user's onboarding diet (theta.diet) sets the CEILING of what they can see
(veg / veg+egg / veg+egg+non_veg), but a normal pull mixes everything within
that ceiling. There is no way to temporarily narrow a single pull to one
category — e.g. a non_veg user who wants "only egg dishes for today's lunch."

This is NOT a change to the user's diet. theta.diet is STABLE (D1-D7 SS1.3)
and must never be mutated by this feature. This is a DYNAMIC, session-scoped
narrowing of the candidate pool for the current pull only — same class as
ctx.weather or ctx.active_modes, and the same shape as the existing cuisine
filter's request-scoped, non-persisted pattern.

## Decisions (founder-confirmed)
1. NAME: "Session Meal-Type Filter" in product language, NOT "Diet Filter" --
   avoids implying the user's dietary profile changed.
2. FIELD NAME: `session_diet_scope`, values: ALL | VEG | EGG | NON_VEG.
   (Rejected `diet_narrow` as an implementation-flavored name for a
   product-level concept.)
3. NO NEW ENGINE DATA: filters on the EXISTING dish.diet field
   (Core Spine SS1 Group D: diet in {veg, egg, non_veg}). No migration, no
   catalogue re-derivation, no has_egg/meat_types work -- that machinery is
   NOT needed for this feature.
4. ALLOWED-SCOPES TABLE (tighten-only; validated server-side, client input
   never trusted to self-restrict):

   | theta.diet   | Allowed session_diet_scope values |
   |--------------|------------------------------------|
   | veg          | ALL, VEG  (ALL==VEG; no real narrowing possible) |
   | eggetarian   | ALL, VEG, EGG |
   | non_veg      | ALL, VEG, EGG, NON_VEG |

   A requested scope outside the allowed set is REJECTED (fail closed --
   ignore the invalid scope and fall back to ALL for that pull; log the
   invalid attempt), never silently upgraded or downgraded to something else.

5. API SHAPE: `session_diet_scope` is always present in the /v1/recommend
   request payload, default ALL, for every user including veg (Group D
   confirmed above: ALL==VEG for a veg user, so this is a no-op, not a
   redundant field). Frontend hides the selector entirely for veg users;
   backend contract stays identical for every diet type.
6. MECHANISM: hard exclude, applied as a new PART A predicate alongside
   A1-A6 (order among predicates is irrelevant per Core Spine S2A -- all
   are AND-ed). Predicate:
     pass_session_diet_scope(x, scope) =
         TRUE                      if scope == ALL
         (dish.diet == scope.lower()) otherwise
   Runs AFTER the standing A1 diet filter, not instead of it -- both must
   pass.
7. LOGGING: event_source='adhoc_filter', same channel and shape as the
   existing cuisine_groups session filter. theta.diet is never mutated.
8. OUT OF SCOPE (separate future RFC): meat_exclusions (no-beef/no-mutton/
   no-pork within non_veg) -- needs ingredient-level meat ontology,
   aliases, and derived data. Do not block this RFC on that work.

## Implementation outline
1. ghar_re/filters.py: add pass_session_diet_scope() as described in
   Decision 6; wire into the PART A predicate chain.
2. API (/v1/recommend): accept session_diet_scope (default ALL); validate
   against the Decision 4 table server-side; reject/log-and-ignore invalid
   requests rather than erroring the whole request (consistent with
   Error Handling Spec SS9 boundary validation -- this is a value-range
   check, not a schema-shape failure, so treat out-of-range as "ignore and
   default to ALL" rather than a 400, unless the founder prefers a 400 --
   OPEN ITEM below).
3. Frontend: add the "This Meal" / meal-type selector on the Plan page,
   identical interaction pattern to the existing cuisine filter (pick ->
   refresh only that slot's pull). Hide entirely for veg users.
4. Tests: unit test the allowed-scopes table (all 3 diet types x all 4
   scope values, including rejected combinations); unit test ALL == no
   filtering for every diet type; integration test session filter +
   standing A1 both applying (non_veg user, scope=VEG, confirm zero
   non_veg/egg dishes returned); regression test confirming an unfiltered
   pull (scope=ALL) is byte-identical to pre-change output.

## Open items for founder confirmation before build
- RESOLVED (2026-08-04, founder-confirmed): invalid/out-of-range
  session_diet_scope silently defaults to ALL and logs the anomaly (not a
  400) -- the backend controls the full option set via the UI, so an
  out-of-range value is most likely a client bug, not hostile input, and the
  request should still succeed.
- RESOLVED (2026-08-04, founder-confirmed): if the scope narrows the pool to
  zero eligible dishes for a slot, this follows the existing honest
  under-fill behavior (Error Handling Spec S13 -- return fewer than 7 / a
  "no matches" state), never a silent fallback to an unfiltered pull.

## Result (2026-08-04)
Implemented exactly per the Decisions above — no scope drift.
- `ghar_re/filters.py`: `SESSION_DIET_SCOPES` table + `session_diet_scope_allowed()`; `pass_filters`
  gates on `A1_session_scope` right after the standing `A1_diet` check.
- `ghar_re/profile.py`: `Theta.session_diet_scope` (request-scoped, default `ALL`); `derive_theta`
  validates the requested scope against the diet ceiling, defaulting to `ALL` + flagging
  `meta.session_diet_scope_rejected`/`_requested` when out of range.
- `ghar_re/engine.py`: a rejected scope surfaces a human-readable entry in `recommend()`'s
  `warnings` list (same mechanism as the existing fasting-mode degrade), never a hard error.
- `ghar_api/app/models.py` / `main.py`: `RecommendRequest.session_diet_scope` (default `ALL`);
  threaded into `ctx`; logged via the existing `adhoc_filter` `signal_event` channel (only when
  != `ALL`, using the validated `th.session_diet_scope`, not the raw request); `ThetaStamp.diet`
  added so the client can gate the filter UI.
- `foofoo/src/lib/gharApi.ts` / `plan.tsx`: `getRecommendation(..., sessionDietScope)`; a
  single-select "Meal Type" dropdown next to Cuisine, hidden entirely for veg users, options
  gated client-side by the same allowed-scopes table (server re-validates independently).
- Tests: `ghar_re/validate.py` checks 82-91 (allowed-scopes table, ALL-is-no-op regression,
  VEG/EGG/NON_VEG narrowing, fail-closed rejection + warning, safety precedence with an active
  allergen, determinism). Suite: **112/112, zero regressions**.
- Frontend: `tsc --noEmit` clean; existing jest suite (25/25) still green.

## Future / RFC register entry (to add on close)
| ID | Tag | Item | Trigger | Status |
|---|---|---|---|---|
| SP-F24 | RFC | Session Meal-Type Filter (session_diet_scope, hard exclude on existing dish.diet) -- RFC-DIETFILTER-001 | founder sign-off | APPLIED (2026-08-04) |
| SP-F25 | later | meat_exclusions standing-filter fix (spec-code gap: filters.yaml/Core Spine already mandate it, ghar_re/filters.py doesn't implement it) -- separate future RFC | ingredient meat-ontology work | OPEN |
