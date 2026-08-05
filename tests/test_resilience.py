"""Negative-path tests for the resilience framework (Resilience spec §20).

Standard-library unittest (pytest/httpx not installed). Covers the paths testable
without a live DB/engine: boundary validation, the exception→response mapping and
GHAR_ENV gating, the retry policy, startup fail-fast, the code register, and (via a
fake connection pool -- no live DB needed) db.py's connection-liveness/discard
behavior (RFC-DBCONN-001).

Engine-dependent negatives (per-dish safety exclude, safety-cache-missing at
runtime, weather degrade) need an integration environment; they're listed in §20
and exercised there, not duplicated here.

Run:  PYTHONPATH=. .venv/bin/python tests/test_resilience.py
"""
import asyncio
import json
import os
import tempfile
import unittest

os.environ.setdefault("GHAR_LOG_DIR", tempfile.mkdtemp())
os.environ.setdefault("GHAR_LOG_CONSOLE", "false")
os.environ.setdefault("SUPABASE_DB_URL", "")

from ghar_logging import init_logging
init_logging()

import psycopg2

import ghar_api.app.main as main
from ghar_api.app import db
from ghar_api.app import error_handlers as H
from ghar_api.app.settings import settings
from fastapi.exceptions import RequestValidationError
import ghar_errors as E


def run(coro):
    return asyncio.run(coro)


class ExceptionMappingTest(unittest.TestCase):
    def test_ghar_errors_map_to_their_status(self):
        settings.GHAR_ENV = "local"
        for exc, status, code in [
            (E.GharValidationError("x"), 400, "VAL001"),
            (E.GharNotFoundError(), 404, "RES001"),
            (E.EmptyCandidatePoolError(), 200, "REC001"),
            (E.SafetyUnavailableError(), 503, "SAFE001"),
            (E.InfrastructureError(), 503, "DB001"),
        ]:
            r = run(H._handle_ghar_error(None, exc))
            self.assertEqual(r.status_code, status)
            self.assertEqual(json.loads(r.body)["error"]["code"], code)

    def test_validation_returns_val001_400(self):
        r = run(H._handle_validation(None, RequestValidationError([])))
        self.assertEqual(r.status_code, 400)
        self.assertEqual(json.loads(r.body)["error"]["code"], "VAL001")

    def test_unexpected_is_generic_500_and_prod_hides_trace(self):
        settings.GHAR_ENV = "prod"
        r = run(H._handle_unexpected(None, KeyError("household_type")))
        body = json.loads(r.body)["error"]
        self.assertEqual(r.status_code, 500)
        self.assertEqual(body["code"], "SYS001")
        self.assertNotIn("trace", body)          # never leak in prod
        self.assertNotIn("household_type", json.dumps(body))
        settings.GHAR_ENV = "local"
        r = run(H._handle_unexpected(None, KeyError("x")))
        self.assertIn("trace", json.loads(r.body)["error"])


class RetryPolicyTest(unittest.TestCase):
    def test_retries_transient_then_succeeds(self):
        calls = {"n": 0}
        def flaky():
            calls["n"] += 1
            if calls["n"] < 2:
                raise ValueError("transient")
            return "ok"
        out = E.retry_transient(flaky, is_transient=lambda e: isinstance(e, ValueError), backoff=(0, 0, 0))
        self.assertEqual((out, calls["n"]), ("ok", 2))

    def test_bounded_and_never_retries_deterministic(self):
        n1 = {"n": 0}
        def always_transient():
            n1["n"] += 1
            raise ValueError("transient")
        with self.assertRaises(ValueError):
            E.retry_transient(always_transient, is_transient=lambda e: True, backoff=(0, 0, 0))
        self.assertEqual(n1["n"], 3)  # max 3 attempts

        n2 = {"n": 0}
        def deterministic():
            n2["n"] += 1
            raise KeyError("k")
        with self.assertRaises(KeyError):
            E.retry_transient(deterministic, is_transient=lambda e: isinstance(e, ValueError), backoff=(0, 0, 0))
        self.assertEqual(n2["n"], 1)  # not retried


class StartupFailFastTest(unittest.TestCase):
    def test_empty_catalogue_aborts_boot(self):
        settings.SUPABASE_DB_URL = ""
        original = main.load_catalogue
        main.load_catalogue = lambda *a, **k: {}
        try:
            async def boot():
                async with main.lifespan(main.app):
                    return True
            with self.assertRaises(E.GharConfigError) as ctx:
                run(boot())
            self.assertEqual(ctx.exception.code, "CFG002")
        finally:
            main.load_catalogue = original


class FakeCursor:
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def execute(self, *a): pass


class FakeConn:
    """Minimal psycopg2-connection double. alive=False makes cursor()/rollback() behave
    like a connection Supabase's pooler already killed (RFC-DBCONN-001's actual bug)."""
    def __init__(self, name, alive=True):
        self.name, self.alive = name, alive
        self.committed = self.rolled_back = False

    def cursor(self):
        if not self.alive:
            raise psycopg2.OperationalError("server closed the connection unexpectedly")
        return FakeCursor()

    def commit(self):
        self.committed = True

    def rollback(self):
        if not self.alive:
            raise psycopg2.OperationalError("server closed the connection unexpectedly")
        self.rolled_back = True


class FakePool:
    """Minimal SimpleConnectionPool double: getconn() hands out a scripted queue of
    connections; putconn(close=...) records whether each was discarded or returned,
    so tests can assert a dead connection is never silently re-pooled."""
    def __init__(self, conns):
        self._queue = list(conns)
        self.returned = []  # [(conn, close), ...] in call order

    def getconn(self):
        return self._queue.pop(0)

    def putconn(self, conn, key=None, close=False):
        self.returned.append((conn, close))


class DbConnLivenessTest(unittest.TestCase):
    """RFC-DBCONN-001: conn() validates liveness at checkout and discards (never
    re-pools) a connection that's dead at checkout or dies mid-request."""

    def tearDown(self):
        db._pool = None  # never leak a fake pool into another test

    def test_healthy_connection_is_returned_to_pool_no_regression(self):
        c = FakeConn("c1", alive=True)
        db._pool = FakePool([c])
        with db.conn() as got:
            self.assertIs(got, c)
        self.assertTrue(c.committed)
        self.assertEqual(db._pool.returned, [(c, False)])

    def test_poisoned_pooled_connection_is_discarded_and_a_fresh_one_used(self):
        dead, fresh = FakeConn("dead", alive=False), FakeConn("fresh", alive=True)
        db._pool = FakePool([dead, fresh])
        with db.conn() as got:
            self.assertIs(got, fresh)
        self.assertEqual(db._pool.returned, [(dead, True), (fresh, False)])

    def test_exhausted_retries_raise_infrastructure_error_db001(self):
        db._pool = FakePool([FakeConn(f"d{i}", alive=False) for i in range(3)])
        with self.assertRaises(E.InfrastructureError) as ctx:
            with db.conn():
                pass
        self.assertEqual(ctx.exception.code, "DB001")
        self.assertEqual(len(db._pool.returned), 3)
        self.assertTrue(all(close for _, close in db._pool.returned))  # none re-pooled

    def test_connection_dying_mid_request_is_discarded_not_repooled(self):
        c = FakeConn("c1", alive=True)
        db._pool = FakePool([c])
        with self.assertRaises(E.InfrastructureError) as ctx:
            with db.conn():
                raise psycopg2.OperationalError("server closed the connection unexpectedly")
        self.assertEqual(ctx.exception.code, "DB004")
        self.assertEqual(db._pool.returned, [(c, True)])  # discarded, never re-pooled

    def test_rollback_failure_on_a_connection_that_died_mid_request_still_discards(self):
        # A connection that dies mid-request may also fail its own rollback -- finally
        # must still discard it rather than skip putconn() entirely.
        c = FakeConn("c1", alive=True)
        db._pool = FakePool([c])
        def kill_and_fail():
            c.alive = False
            raise psycopg2.OperationalError("server closed the connection unexpectedly")
        with self.assertRaises(psycopg2.OperationalError):
            with db.conn():
                kill_and_fail()
        self.assertEqual(db._pool.returned, [(c, True)])  # still discarded

    def test_repeated_identical_failure_reproduces_identically(self):
        for _ in range(3):
            db._pool = FakePool([FakeConn(f"d{i}", alive=False) for i in range(3)])
            with self.assertRaises(E.InfrastructureError) as ctx:
                with db.conn():
                    pass
            self.assertEqual(ctx.exception.code, "DB001")
            self.assertEqual(len(db._pool.returned), 3)
            self.assertTrue(all(close for _, close in db._pool.returned))


class CodeRegisterTest(unittest.TestCase):
    def test_every_exception_code_is_registered(self):
        for cls in (E.GharError, E.GharValidationError, E.SafetyUnavailableError,
                    E.EmptyCandidatePoolError, E.InfrastructureError, E.GharConfigError):
            self.assertTrue(E.is_registered(cls().code))
        with self.assertRaises(AssertionError):
            E.GharError(code="NOPE999")   # ad-hoc code rejected


if __name__ == "__main__":
    unittest.main(verbosity=2)
