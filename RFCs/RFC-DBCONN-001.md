# RFC-DBCONN-001 — DB Connection Liveness Validation + Discard-on-Failure

Status: APPLIED (tests/test_resilience.py 13/13; validate.py 112/112)
Raised: 29 Jul 2026
Approved: 29 Jul 2026
Applied: 5 Aug 2026

## Problem
ghar_api/app/db.py's conn() (~lines 41-56) checks out a connection via
_pool.getconn() with no liveness validation, and its finally block
unconditionally calls _pool.putconn(c) -- even when the connection died
mid-request (caught as OperationalError, line 51-52). Supabase's session
pooler periodically kills idle pooled connections; the app never detects
this, so dead connections keep getting recycled until every DB-touching
endpoint fails. Confirmed recurring 3x (today, twice more within hours),
each requiring a manual process restart -- i.e. the app currently has NO
functioning recovery path for this failure class, only a human one.

## Spec basis (this is conformance, not a new design decision)
This failure class is already named and already has a mandated behavior in
the frozen Error Handling & Resilience Spec:
- §14: "transient (pool hiccup, timeout, reset) -> bounded retry (§6) ->
  503 if exhausted"
- §6: "Retry only transient errors: connection timeouts, pool exhaustion,
  network resets... Backoff, bounded: ~100ms -> 300ms -> 1s, max 3 attempts"
- §2 taxonomy: Infrastructure error -> 503 -> "fail cleanly after bounded
  retry"
conn() does not currently implement this contract at all -- there is no
retry, no liveness check, and dead connections are actively returned to the
pool for reuse. This RFC closes that gap; it does not invent new resilience
policy beyond what's already frozen.

## Decision
1. CONNECTION LIVENESS VALIDATION (mandatory, this RFC): conn() validates
   that a checked-out connection is actually alive before yielding it to
   the caller. This RFC freezes the BEHAVIOR, not the mechanism -- the
   specific validation technique is an implementation choice (§ below) and
   may change if the driver/library changes without requiring a new RFC.
   - Validation passes -> yield as today.
   - Validation fails -> DISCARD the connection (never return a known-dead
     connection to the pool), obtain a fresh one, retry per the §6 bounded
     backoff (100ms -> 300ms -> 1s, max 3 attempts).
   - All 3 attempts fail -> raise InfrastructureError (DB001), mapped to
     503 per the existing exception hierarchy (§4) and error-code register
     (§5) -- no new exception type or code needed, both already exist.
2. DISCARD-ON-MID-REQUEST-FAILURE (mandatory, this RFC): the finally block
   must distinguish connection state. If the OperationalError (line 51-52)
   was caught during the request (connection died mid-use, not at
   checkout), the finally block must discard the connection -- NOT return
   it to the pool. Only a connection confirmed healthy at release time
   goes back to the pool. This is the second half of the same bug: even if
   (1) catches dead connections at checkout, a connection can still die
   mid-request, and today's code re-pools it anyway.
3. POOL REPLACEMENT: discarding a connection (via close()) removes it
   permanently from the active pool and allows the pool implementation to
   replace it according to its own configured minimum/maximum size on the
   next checkout request. No manual pool-slot bookkeeping is required in
   application code.
4. POOLER MODE (Session -> Transaction): NOT part of this RFC. Scoped as a
   separate, optional follow-up evaluation (see Rationale for why Session
   mode was originally chosen, and what a switch would need to account
   for). (1) and (2) are required regardless of pooler mode -- a live
   connection can still die between checkout and use under ANY mode.

## Implementation outline
1. ghar_api/app/db.py: add a small retry helper (per Error Handling Spec §6
   -- bounded backoff, max 3 attempts, WARNING-level log per attempt with
   the request_id, per Logging Spec's existing conventions) around the
   getconn() + liveness-validation step.
2. Liveness validation: one acceptable implementation is a minimal
   `cur.execute("SELECT 1")` on a fresh cursor immediately after checkout,
   before the connection is handed to the caller. On failure: close() the
   connection (discard, do not putconn), retry. If the driver/ORM in use
   exposes a native liveness check (e.g. is_valid()/ping()), that may be
   used instead -- the behavior in Decision 1 is what's frozen, not this
   specific call.
3. conn()'s finally block: track whether the connection is known-bad
   during the request (the existing OperationalError catch at line ~51-52).
   If bad -> close(). If healthy -> _pool.putconn(c) as today.
4. Exhausted retries: raise the existing InfrastructureError / DB001 (no
   new exception type or error code -- both already exist in the frozen
   Error Handling Spec §4/§5). Central handler already maps this to 503.
5. Logging: per Logging Spec §10 (Database row) -- log retry attempts at
   WARNING (attempt number + request_id, per §6's existing rule), and the
   final exhausted-retry failure at ERROR via logger.exception(),
   category=DATABASE. No new log category or event type needed.

## Acceptance Criteria
- [x] No manual process restart required to recover from a dead pooled
      connection.
- [x] Stale/dead pooled connections are never returned to the caller and
      never re-enter the pool via putconn().
- [x] Healthy pooled connections continue to be reused exactly as today
      (no regression on the common path).
- [x] Recovery follows the existing bounded retry policy (§6: 100ms/300ms/
      1s, max 3 attempts) -- no unbounded or unconditional retries (reused
      the existing `retry_transient` helper unchanged).
- [x] Exhausted retries surface as DB001 -> 503, via the existing exception
      hierarchy and central handler (no new error code).
- [x] No material change to successful-request latency beyond the cost of
      the chosen liveness-validation mechanism (one extra `SELECT 1` per
      checkout on the common/healthy path).

## Tests (per Error Handling Spec §20, already-specified negative paths)
- DB unavailable -> 503 (DB001)
- transient DB timeout/dead-connection -> retried then 503 if exhausted
  (the specific new coverage this RFC adds -- today untested because the
  behavior didn't exist)
- a healthy connection is still returned via putconn() (no regression)
- a connection that dies mid-request is discarded, not re-pooled
  (regression test for the exact bug reported)
- a poisoned pooled connection (killed by the pooler while idle) is
  detected and discarded on next checkout, not just a fully-down DB
  (the actual bug -- distinct from "database unavailable")
- determinism guard: repeated identical failure reproduces identically
  (Error Handling Spec §20's existing determinism requirement)

## Open item for founder confirmation
- Pooler-mode switch (Session -> Transaction) is explicitly OUT of this
  RFC's scope, per Decision 4. Confirm you want it tracked as a separate,
  lower-priority follow-up (ERR-F8 below) rather than evaluated now.

## Rationale / Appendix
- Session pooler was originally chosen over Direct connection specifically
  to work around IPv6/IPv4 incompatibility on the non-admin macOS account.
  Transaction mode runs through the same IPv4-compatible Supavisor pooler,
  so switching would NOT reopen that issue -- but Transaction mode does not
  preserve session-level state across statements on the same logical
  connection (prepared-statement caching, SET session variables, advisory
  locks), so it needs its own audit of db.py's query patterns before any
  switch is considered. This is background for the future pooler-mode
  evaluation (ERR-F8), not part of this RFC's decision.
- Future improvement (not this RFC): pool health metrics (connections
  checked out, connections discarded, retry_count, pool_recreation_count)
  would give observability into how often this path fires in production.
  Pure observability; not needed for this fix to be correct.

## Future / RFC register entry (added on close)
Filed in the Error Handling & Resilience Spec's own register (`docs/Code - Assisstance/
ghar_error_handling_resilience_spec_v1.md`), per the project's per-file-register convention:

| ID | Tag | Item | Trigger | Status |
|---|---|---|---|---|
| ERR-F7 | RFC | DB connection liveness validation + discard-on-failure in conn() (closes a conformance gap against already-frozen §6/§14) -- RFC-DBCONN-001 | founder sign-off | DONE (2026-08-05) |
| ERR-F8 | later | Evaluate Session -> Transaction pooler mode (reduce failure frequency; needs a db.py query-pattern audit for session-state dependencies first) | pooler-mode audit | OPEN |
| ERR-F9 | later | Pool health metrics (connections_checked_out, connections_discarded, retry_count, pool_recreation_count) -- pure observability | telemetry sink chosen | OPEN |

## Implementation notes (added on close, 2026-08-05)
- `ghar_api/app/db.py`: new `_checkout_live_conn()` helper does `getconn()` + a `SELECT 1`
  liveness probe as one unit, passed to the existing `retry_transient` (unchanged — same
  100ms/300ms/1s bounded backoff, same WARNING-per-attempt logging). A probe failure discards
  via `_pool.putconn(c, close=True)` before re-raising, so the pool's own accounting reclaims
  the slot (no manual bookkeeping, per Decision 3).
- `conn()`'s body sets a local `bad` flag the instant an `OperationalError` is caught
  mid-request (before calling `c.rollback()`, since Python's `finally` always runs even if
  that rollback itself raises on the now-dead connection) and the `finally` block passes
  `close=bad` to `putconn()` — implements Decision 2 exactly.
- Logging: reused the existing architecture rather than adding a new `logger.exception()`
  call in `db.py` as the outline sketched — `retry_transient` already logs each retry at
  WARNING, and the central `_handle_ghar_error` handler already logs every raised `GharError`
  exactly once (by design, per its own docstring: "no traceback, it's not a bug" for expected/
  typed errors like `InfrastructureError`). Adding a second log call in `db.py` would have
  double-logged the same failure against the existing "logged once" contract — this satisfies
  the RFC's logging intent through the established pattern rather than literally.
- Pooler mode (Session vs Transaction) untouched, per Decision 4 — tracked as ERR-F8.
- Tests: `tests/test_resilience.py`'s new `DbConnLivenessTest` (6 cases, via a fake
  connection/pool double — no live DB needed) covers every case in this RFC's Tests section:
  healthy-path no-regression, poisoned-pooled-connection discard, exhausted-retries → DB001,
  mid-request death discard, rollback-failure-during-discard, and the determinism guard.
  `tests/test_resilience.py` 13/13, `ghar_re/validate.py` 112/112, live smoke test against the
  running API (`GET /v1/cuisines` round-trip) after restart.
