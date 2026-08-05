# Why this branch exists

Testing the Recommendation Engine has been blocked for ~2 days by local
network plumbing between the Android test device and the Macbook running
`ghar_api`, across three different networks in one session:

1. Home Wi-Fi — `config.ts`'s `API_BASE_URL` had gone stale (old IP).
2. Office Wi-Fi — same class of problem, new IP.
3. iPhone Personal Hotspot — turned out to **isolate connected devices from
   each other** (a built-in iOS behavior, not fixable from this codebase).
   Confirmed via a direct browser test on the phone ("site can't be reached"
   even though the API was demonstrably up and reachable from the Mac itself).

USB (`adb reverse tcp:8080 tcp:8080` + `tcp:8081 tcp:8081`) was set up as a
network-independent workaround, but the app still didn't come up cleanly
(white screen after the Metro rebuild) — undiagnosed at time of writing.

Rather than keep chasing local network topology, we're trying a Vercel
deployment: a hosted URL means the phone only needs normal internet, no
shared LAN/hotspot with the Mac at all. This branch is a checkpoint of
everything in flight before making Vercel-specific changes, so `main` and
this experiment don't get tangled together.

## Important finding from today, not a new bug

`final-dish.tsx` and `plan.tsx` used to fall back to hardcoded placeholder
dishes whenever `/v1/recommend` was unreachable, so a dead connection looked
identical to a working one — no error, just quiet sample data. That fallback
was removed in this session's work (see commit "Onboarding/Plan: show
error+retry instead of fake dishes when unreachable"). **This likely explains
why a full test 3-4 days ago looked fine** — connectivity may have already
been fragile then, just silently masked. Today's errors are the app being
honest for the first time, not a new regression.

## State of this branch vs. `main`

Everything below was uncommitted working-tree state carried over from the
previous session, now committed here as separate commits (not yet on `main`):

- **RFC-DBCONN-001** — DB connection pool now validates liveness and discards
  dead connections instead of silently recycling them (Supabase's pooler kills
  idle connections; this was causing full-app outages requiring a manual
  restart). Applied, tests passing (`tests/test_resilience.py` 13/13).
- **Account display-name sync** — `create-id.tsx` now denormalizes the
  Supabase Auth display name into `app_user.display_name` via a new
  `POST /v1/account/display-name` endpoint (best-effort, fire-and-forget).
- **Placeholder removal** (above) on `final-dish.tsx` / `plan.tsx`.
- **`foofoo/src/config.ts`** — `API_BASE_URL` currently points at
  `http://localhost:8080` for USB/adb-reverse testing. This is a local-dev
  value tied to today's machine/cable setup — it is **not** meant to persist
  once a hosted backend URL exists; update it again (or remove the need for
  it entirely) once Vercel is live.

## What's new on top, for the Vercel attempt

- `requirements.txt` (repo root) — dependency list for Vercel's Python
  builder, derived from the venv's actual installed packages.
- `api/index.py` — thin adapter re-exporting the existing FastAPI `app` from
  `ghar_api/app/main.py`. No logic duplicated; exists only because Vercel's
  Python builder expects a file under `api/`.
- `vercel.json` — routes all paths to `api/index.py`.

## Known risk, flagged in advance

`ghar_api` was built to run as a long-lived process with a persistent
`psycopg2` connection pool (`SimpleConnectionPool`, min 1 / max 8) and an
in-memory frozen catalogue/config loaded once at startup. Vercel runs Python
as serverless functions — no persistent process, connections and loaded state
don't survive between invocations the same way. It should still work for
manual testing purposes, but expect to iterate once (e.g. on `GHAR_CONFIG_DIR`
resolving to a relative path, or `GHAR_LOG_DIR` needing to point at `/tmp`
since Vercel's filesystem is read-only outside `/tmp`). This is a testing
unblock, not a production architecture decision — no RFC is being raised for
this, since it doesn't change any frozen spec or engine behavior.

## Next step

Founder has signed up for Vercel via GitHub. Pending: `vercel login`, set env
vars (`SUPABASE_DB_URL`, `GHAR_CONFIG_DIR`, `GHAR_LOG_DIR=/tmp`,
`AUTH_REQUIRED=false` — mirroring `ghar_settings.txt`), then deploy.
