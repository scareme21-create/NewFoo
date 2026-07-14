# Ghar RE API — recommend + explain slice (v0.1)

FastAPI service that wraps the frozen `ghar_re` engine. Loads + freezes the catalogue (from Supabase)
and config (from disk) once at startup, then serves recommendations in-memory (~8ms). Postgres is
touched at startup (catalogue) and on writes (event logs) — never on the hot scoring path.

## Layout (expected in your repo)
```
repo/
  ghar_re/        # the frozen engine package (unchanged)
  config/         # the 7 config YAMLs (base_weights.yaml is v1.1 after RFC-TUNE-001)
  ghar_api/       # this service
```

## Env vars
| var | meaning |
|---|---|
| `SUPABASE_DB_URL` | Supabase Postgres **session pooler** URL (`postgresql://...`). Empty → falls back to engine's local DSN (dev only). |
| `SUPABASE_JWT_SECRET` | Supabase Auth JWT secret. Empty → auth disabled (dev). |
| `AUTH_REQUIRED` | `true` to reject unauthenticated calls once Auth is wired. |
| `GHAR_CONFIG_DIR` | path to the config YAMLs (default `/srv/config` in the image). |
| `BREAKDOWN_SAMPLE_RATE` | fraction of pulls whose full score breakdown is persisted (default 0.1). |

## Run locally
```
pip install -r ghar_api/requirements.txt
export SUPABASE_DB_URL="postgresql://postgres:...@...pooler.supabase.com:5432/postgres"
export GHAR_CONFIG_DIR="./config"
uvicorn ghar_api.app.main:app --reload --port 8080
```

## Endpoints
- `GET  /health` → `{ok, dishes, config_stamp}`
- `GET  /v1/modes` → the toggleable modes (fasting, veg_today, festival, weather).
- `POST /v1/onboarding` → derives theta from Q1..Q15, persists profile + allergen truth. Body `{user_id?, profile}`.
- `POST /v1/recommend` → 7 ranked plates (`why` + `explain`), plus `pull_id`, `config_stamp`, `theta`.
  Body: `{profile: {Q1..Q15}} OR {user_id}` + `{context:{slot,date|month,weather,modes,calorie_target}, k}`.
  With a `user_id` it loads the stored profile and logs the pull + 7 plates (batched, breakdown-sampled).
- `POST /v1/feedback` → writes a `signal_event`; optionally promotes a chosen plate into `meal_plan_entry`.
  Body `{user_id, event_source, dish_id?, source_plate_id?, slot?, plan_date?, strength?, payload?, select?}`.

## Deploy
One **always-on** long-lived container, **colocated with your Supabase region**:
- Supabase in India → **Fly.io `bom`**, `min_machines_running = 1` (no scale-to-zero).
- Supabase in Singapore → **Render Starter (Singapore), always-on**.
Avoid free tiers that spin down — a spin-down reloads all 810 dishes on the next request.
`Dockerfile` included; build context = repo root.

## Verified against the real schema
All writes were tested on a fresh Postgres with migrations 001–031 applied:
onboarding (user_profile + user_allergen + allergens_cache), recommend logging
(recommendation_pull + 7 recommendation_plate rows, batched, sampled), and feedback
(signal_event + meal_plan_entry with idempotent selected→cooked).

## Safety note to verify on live Supabase
Run one allergic test user (e.g. peanut) through onboarding → recommend and confirm no peanut
dish appears. The engine compares user allergen ids against each dish's `allergens_cache`;
this is the fail-closed safety path (A3) and should be spot-checked against live data.
