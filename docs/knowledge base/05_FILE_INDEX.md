# 05 — File Index

By-file lookup for "if I touch this, what does it affect?". Frontend files built
so far for the entry + onboarding flow. (Layer: UI = screen/route, UI-lib = shared
component, State = context, Data = reference/util.) No change dates — git owns those.

## Routes (`foofoo/src/app/`)
| File | Layer | Purpose | Feature | Key deps |
|---|---|---|---|---|
| `_layout.tsx` | UI | Root linear Stack; loads Fraunces/Mukta; wraps ThemeProvider | all | theme, expo-router, expo-font |
| `index.tsx` | UI | Splash 1; auto-advances. **Temp** `DEV_START_AT_ONBOARDING` flag jumps to onboarding | F-001 | expo-router |
| `splash-2.tsx` | UI | Splash 2; entry to sign-in/up | F-001 | theme |
| `sign-in.tsx` | UI | Live Supabase email+password; sign-up→create-id, sign-in→authed | F-001 | lib/supabase |
| `create-id.tsx` | UI | Display name → auth metadata; continues to onboarding step-1 | F-001 | lib/supabase, theme |
| `authed.tsx` | UI | Temporary post-sign-in landing (throwaway) | F-001 | lib/supabase |
| `onboarding/_layout.tsx` | UI | Mounts `OnboardingProvider` + headerless stack | F-002 | OnboardingContext, theme |
| `onboarding/step-1.tsx` | UI | Household + working professionals; auto-scroll | F-002 | Context, Header |
| `onboarding/step-2.tsx` | UI | Home-state picker + deferred location | F-002 | Context, Header, indianStates |
| `onboarding/step-3.tsx` | UI | Diet + conditional follow-ups; auto-scroll | F-002 | Context, Header, Chips |
| `onboarding/step-4.tsx` | UI | Allergies + medical conditions (+ Others free-text) | F-002 | Context, Header, Chips |

## Onboarding module (`foofoo/src/onboarding/`)
| File | Layer | Purpose | Consumed by |
|---|---|---|---|
| `OnboardingContext.tsx` | State | Shared answer bag (Q1–Q15); `useOnboarding()`, `setAnswers`, `reset`, `isSplitAgeHousehold` | all onboarding screens |
| `OnboardingHeader.tsx` | UI-lib | `StepHeader` — "N of 5" progress + Back | step-1..4 |
| `OnboardingChips.tsx` | UI-lib | `ChipGroup` multi-select pills | step-3, step-4 |
| `indianStates.ts` | Data | States+UTs list; spellings match engine `STATE_ZONE` | step-2 |

## Foundations
| File | Layer | Purpose |
|---|---|---|
| `theme/index.tsx` | UI-lib | Token registry + `useTheme()`/`useThemeControls()`; Ghar theme #1 |
| `lib/supabase.ts` | Data | Supabase client (in-memory session for now) |
| `config.ts` | Data | `API_BASE_URL` for the FastAPI meal API + `CLOUDINARY_CLOUD_NAME` (dish images; blank = off) |
| `lib/images.ts` | Data | `dishImageUrl(publicId, size)` — builds a sized Cloudinary URL from a Plate's `image_public_id`; null when unavailable (D-009) |

**Ops scripts:** `scripts/reconcile_dish_images.py` — backfill media_asset with real Cloudinary
hero public_ids (idempotent; Admin API; see D-009).

**Backend touchpoints (not modified by the frontend build):**
`ghar_api/app/onboarding.py` (payload→engine mapping), `db.py`
(`resolve_allergen_ids`, profile upsert), `ghar_re/reference.py` (`STATE_ZONE`),
`ghar_re/profile.py` (`derive_theta` keys).

## Logging package (`ghar_logging/`) — see F-003
| File | Layer | Purpose |
|---|---|---|
| `__init__.py` | logging | Public API: `get_logger` (→ ghar.* namespaces), `init_logging`, `shutdown_logging` |
| `config.py` | logging | Reads GHAR_LOG_* settings; builds QueueHandler→QueueListener + daily gzip rotation |
| `formatter.py` | logging | §3 line layout with IST timestamps |
| `context.py` | logging | request-id contextvar (async-safe) |
| `filters.py` | logging | Injects request-id; defaults category/duration |
| `middleware.py` | logging | Pure-ASGI request START/COMPLETE + REQ- id |
| `tests/test_logging.py` | test | §14 suite (stdlib unittest) |

**Backend files now logging-instrumented:** `ghar_api/app/main.py` (lifespan
init/shutdown, middleware, recommendation + `/health`), `ghar_api/app/db.py`
(pool + `health_counts`).

## Plan page — see F-008 (core flow), F-005 (cuisine filter)
| File | Layer | Purpose |
|---|---|---|
| `foofoo/src/app/plan.tsx` | UI | Day view: `/v1/recommend` per slot → main+options; positional swap → `/v1/feedback`; like → `/v1/analytics`; cuisine filter fetched from `getCuisines()` and sent live on every recommend call |
| `foofoo/src/lib/gharApi.ts` | Data | `getRecommendation`, `sendFeedback`, `sendAnalytics`, `getCuisines()` |
| `foofoo/src/lib/images.ts` | Data | `dishImageUrl()` — sized Cloudinary URL from a Plate's `image_public_id` |
| `ghar_api/app/main.py` | API | `GET /v1/cuisines`; `/v1/recommend` threads `cuisine_groups` into `ctx` + logs `adhoc_filter` |
| `ghar_api/app/db.py` | Data | `list_cuisine_groups()` — active `cuisine_group` rows, `display_order` |
| `ghar_api/app/models.py` | API | `RecommendRequest.cuisine_groups`; `CuisineGroup`/`CuisinesResponse` |
| `ghar_re/scoring.py` | Engine | `m_cuisine_pref` module + context-aware `conf_palette` damping in `base_score` |
| `ghar_re/profile.py` | Engine | `Theta.selected_cuisine_groups` (session-scoped, from `ctx["cuisine_groups"]`) |
| `config/base_weights.yaml` | Config | `W_CUISINE_PREF`, `PALETTE_DAMP_ON_CUISINE` |

## Weather comfort-hero gate — see F-006
| File | Layer | Purpose |
|---|---|---|
| `ghar_re/scoring.py` | Engine | `_comfort_set()`; `m_weather` gates its 3 positive branches on it |
| `ghar_re/reference.py` | Engine | `SUBZONE_OF_STATE` (KB §R3's named sub-zone keys) |
| `ghar_re/profile.py` | Engine | `Theta.current_state` (raw Q4 state, for `m_weather`'s local-side resolution) |

## Cold-start calibration grid — see F-007
| File | Layer | Purpose |
|---|---|---|
| `ghar_re/distance.py` | Engine | Core Spine §1 meal-class distance `d(a,b)` / `sim(a,b)` — new shared infra |
| `ghar_re/calibration.py` | Engine | `assemble_calibration` — the calibration mode's assembler + planted-negative selector |
| `config/calibration.yaml` | Config | `sig_floor`, `negative_palette_ceiling`, `theta_calib_sep`, grid counts |
| `ghar_re/catalogue.py` | Engine | 6 new `Dish` fields for `distance.py` (texture/mouthfeel/aroma_profile/serving_temp/fermentation/course_all) |
| `ghar_api/app/main.py` | API | `/v1/recommend` `mode: 'calibration'` branch; `_calibration_plate_dicts` |
| `ghar_api/app/db.py` | Data | `upsert_user_and_profile`'s `calibration_completed_at` stamp |
| `foofoo/src/app/onboarding/final-dish.tsx` | UI | Calibration grid: fetch, tap→`/v1/feedback`, skippable Finish |

## Error-handling package (`ghar_errors/`) — see F-004
| File | Layer | Purpose |
|---|---|---|
| `__init__.py` | errors | Public API: exception classes, `ERROR_CODES`, `retry_transient` |
| `exceptions.py` | errors | GharError hierarchy (§4); each carries code + http_status |
| `codes.py` | errors | Governed error-code register (§5) |
| `retry.py` | errors | `retry_transient` bounded-backoff util (§6) |
| `ghar_api/app/error_handlers.py` | API | Central exception→response handlers; GHAR_ENV gating |
| `tests/test_resilience.py` | test | §20 negative-path suite |

**Backend files now resilience-wired:** `ghar_api/app/main.py` (handlers installed,
startup fail-fast), `ghar_api/app/db.py` (retry + timeout + psycopg2→taxonomy),
`ghar_api/app/settings.py` (`GHAR_ENV`).

## Crash reporting — see F-009
| File | Layer | Purpose |
|---|---|---|
| `foofoo/src/lib/errorReporting.ts` | Data | `initErrorReporting()`, re-exports Sentry's `ErrorBoundary` |
| `foofoo/src/app/_layout.tsx` | UI | Calls `initErrorReporting()` at module scope; wraps the app in `ErrorBoundary` |
| `foofoo/src/config.ts` | Data | `SENTRY_DSN` (hand-edited, `""` = off) |
| `foofoo/app.json` | Config | `@sentry/react-native` plugin (auto-added by `expo install`) |
