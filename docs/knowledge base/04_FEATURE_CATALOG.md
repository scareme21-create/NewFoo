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
on the **account** (auth metadata), not the onboarding profile.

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
  (RFC-ONBOARD-001 §3 GAP5). `city_tier` is intentionally left unset (no
  city→tier classification list exists anywhere in the frozen spec/config yet);
  backend defaults it to `tier2` (`ghar_re/profile.py`) until one is supplied.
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
