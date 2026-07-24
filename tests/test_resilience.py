"""Negative-path tests for the resilience framework (Resilience spec §20).

Standard-library unittest (pytest/httpx not installed). Covers the paths testable
without a live DB/engine: boundary validation, the exception→response mapping and
GHAR_ENV gating, the retry policy, startup fail-fast, and the code register.

DB/engine-dependent negatives (per-dish safety exclude, safety-cache-missing at
runtime, DB down, weather degrade) need an integration environment; they're listed
in §20 and exercised there, not duplicated here.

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

import ghar_api.app.main as main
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


class CodeRegisterTest(unittest.TestCase):
    def test_every_exception_code_is_registered(self):
        for cls in (E.GharError, E.GharValidationError, E.SafetyUnavailableError,
                    E.EmptyCandidatePoolError, E.InfrastructureError, E.GharConfigError):
            self.assertTrue(E.is_registered(cls().code))
        with self.assertRaises(AssertionError):
            E.GharError(code="NOPE999")   # ad-hoc code rejected


if __name__ == "__main__":
    unittest.main(verbosity=2)
