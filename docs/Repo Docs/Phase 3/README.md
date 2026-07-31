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
- `POST /v1/recommend` → 7 ranked plates, each with `why` + `explain`, plus `pull_id`, `config_stamp`, `theta`.
  Body: `{profile: {Q1..Q15}, context: {slot,date|month,weather,modes,calorie_target}, k}`.
  (`user_id` lookup replaces inline `profile` once the onboarding/persistence slice lands.)

## Deploy
One **always-on** long-lived container, **colocated with your Supabase region**:
- Supabase in India → **Fly.io `bom`**, `min_machines_running = 1` (no scale-to-zero).
- Supabase in Singapore → **Render Starter (Singapore), always-on**.
Avoid free tiers that spin down — a spin-down reloads all 810 dishes on the next request.
`Dockerfile` included; build context = repo root.

## Not in this slice (next: persistence + logging)
- `user_id` → stored-θ lookup (needs the onboarding/profile table).
- Batched `recommendation_pull` + `recommendation_plate` writes; `signal_event` from `/feedback`.
- These need the exact DDL from migrations 001–031 to avoid schema drift.
