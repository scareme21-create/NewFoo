# RFC-CUISINE-002 — Serve the Plan cuisine filter from the live cuisine_group master (`GET /v1/cuisines`)

- **Status:** APPLIED (2026-07-31) — `GET /v1/cuisines` live; `plan.tsx` renders from it, static `CUISINE_GROUPS` removed
- **Author:** Claude.ai design, for Claude Code implementation
- **Date:** 2026-07-30
- **Type:** new read endpoint + frontend wiring (no engine change, no scoring impact)
- **Affects:** `ghar_api/` (new `GET /v1/cuisines`), `foofoo/src/app/plan.tsx` (render filter from
  live fetch; delete the static `CUISINE_GROUPS` mirror)
- **Related:** cuisine_group master table (live Supabase); RFC-CUISINE-001 (the engine boost that
  consumes selected groups — SEPARATE RFC, not this one)

## 1. Why this RFC exists
The Plan page cuisine filter is populated from a hand-maintained static list (`CUISINE_GROUPS` in
`plan.tsx`) that mirrors the live Supabase `cuisine_group` master (~20–30 rows). The static copy can
drift from the table. This RFC replaces it with a live fetch. Scope is deliberately minimal: fetch
active groups and render them. It does NOT touch the recommendation engine (the request-time cuisine
boost is RFC-CUISINE-001's job).

## 2. Scope (minimal — deferred refinements named explicitly)
IN scope:
- A read-only `GET /v1/cuisines` endpoint returning the active cuisine groups from the master table.
- `plan.tsx` renders the filter options from that endpoint; the static `CUISINE_GROUPS` list is deleted.

OUT of scope (deferred, do NOT build now):
- Any popular/"others" two-bucket grouping or curated popularity flag.
- Any handling of groups that have zero matching dishes behind them — **acceptable for v1**, backfilled
  later.
- The engine-side cuisine preference boost (`m_cuisine_pref`) — RFC-CUISINE-001.

## 3. Implementation

### 3.1 Verify the live schema FIRST (fail-safe, do not assume column names)
Before writing the query, read the live `cuisine_group` table schema. The project CSV
(`cuisine_groups_v4.csv`) suggests columns `name`, `display_name`, `display_order`, `is_active` — but
the LIVE table is authoritative and may differ. Confirm the real column names for: the active flag,
the display-order column, and the user-facing label. If any expected column is absent, STOP AND REPORT
rather than guessing.

### 3.2 Endpoint
- `GET /v1/cuisines` — read-only, no auth (consistent with current v1 endpoints).
- Query: active rows only, ordered by the table's own display-order column, e.g.
  `SELECT <fields> FROM cuisine_group WHERE is_active = true ORDER BY display_order` (use the VERIFIED
  column names from §3.1).
- Response: a simple list of `{ name/slug, display_name }` (whatever the UI needs to render + send back
  as the filter value). Do not invent fields the table doesn't have.
- Per the logging spec, log START/COMPLETE with a count (e.g. "returned 24 active cuisine groups"),
  category `API`. Per the error spec, DB unreachable → 503 (fail cleanly); this is a soft read, so no
  special degrade logic beyond the standard handler.

### 3.3 Frontend
- `plan.tsx` fetches `/v1/cuisines` and renders the filter from the result.
- **Delete** the static `CUISINE_GROUPS` array — no static mirror remains.
- Render in the order the endpoint returns (the table's `display_order`); no client-side re-sorting or
  grouping.
- Loading/empty handling: show a simple loading state while fetching; if the endpoint returns an empty
  list or errors, the filter shows nothing (or a neutral "cuisines unavailable" state) — it must not
  crash the Plan page, since the filter is non-essential to generating a plan.

## 4. Non-goals
- No change to `RecommendRequest`, the engine, or any scoring path (that's RFC-CUISINE-001).
- No popularity/two-bucket ordering, no new column, no migration.
- No filtering of groups by whether dishes exist behind them.

## 5. Acceptance criteria
- [ ] Live `cuisine_group` schema verified before the query is written (§3.1); real column names used.
- [ ] `GET /v1/cuisines` returns only `is_active = true` groups, ordered by the table's display-order
      column.
- [ ] `plan.tsx` renders the cuisine filter entirely from the endpoint; the static `CUISINE_GROUPS`
      array is deleted and no static mirror remains.
- [ ] Retiring a group in the master (set inactive) removes it from the Plan filter with no code change
      (proves the drift bug is fixed).
- [ ] Endpoint logs START/COMPLETE with a count (category API); DB-down → 503 via the standard handler.
- [ ] Plan page does not crash on an empty/errored cuisines response (filter degrades to empty/neutral).
- [ ] No change to any engine/scoring path; recommend output unaffected.

## 6. Rollback
Remove the `GET /v1/cuisines` endpoint and restore the static `CUISINE_GROUPS` render in `plan.tsx`.
No schema/migration change was made, so rollback is code-only.

## 7. Follow-up items (not this RFC)
- Popular/"others" two-bucket ordering of the filter, via a founder-curated table flag — deferred; only
  if desired later.
- Handling/empty-state for cuisine groups with no dishes behind them — deferred.
- RFC-CUISINE-001 — the request-time cuisine preference boost (`m_cuisine_pref`) that consumes the
  groups this filter sends.
