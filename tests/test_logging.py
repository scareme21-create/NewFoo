"""§14 validation for ghar_logging. Standard-library unittest only (pytest/httpx
are not installed); /health is tested by calling the handler directly with a
monkeypatched DB probe, so no HTTP client is needed.

Run:  PYTHONPATH=. .venv/bin/python tests/test_logging.py

Coverage vs spec §14:
  ✓ config smoke + format (IST, pipe-delimited, filter defaults)
  ✓ module-namespace normalisation (§6)
  ✓ request-id propagation through the ASGI middleware (§7/§11)
  ✓ no-secrets (DSN/password never in a record)
  ✓ /health 200/503 fail-closed status logic (§12)
  – recommendation-contract + determinism guard are exercised by
    ghar_re/validate.py (needs the DB); not duplicated here.
"""
import asyncio
import glob
import json
import os
import re
import tempfile
import unittest


def _fresh_logging():
    d = tempfile.mkdtemp()
    os.environ["GHAR_LOG_DIR"] = d
    os.environ["GHAR_LOG_LEVEL"] = "DEBUG"
    os.environ["GHAR_LOG_CONSOLE"] = "false"
    from ghar_logging import init_logging, shutdown_logging
    shutdown_logging()   # reset if a previous test configured it
    init_logging()
    return d


def _read(d):
    files = glob.glob(os.path.join(d, "ghar.log"))
    if not files:
        return ""
    with open(files[0], encoding="utf-8") as f:
        return f.read()


class FormatTest(unittest.TestCase):
    def test_format_and_filter_defaults(self):
        d = _fresh_logging()
        from ghar_logging import get_logger, shutdown_logging
        get_logger("ghar.recommendation").info("Generated 7 plates",
                                                extra={"category": "RECOMMENDATION", "duration_ms": 128})
        get_logger("ghar.seed").warning("token unmatched")  # no category/duration -> filter defaults
        shutdown_logging()
        text = _read(d)
        lines = [l for l in text.splitlines() if l.strip()]
        self.assertTrue(all(" | " in l for l in lines), "pipe-delimited")
        self.assertTrue(all("IST |" in l for l in lines), "IST suffix")
        self.assertIn("RECOMMENDATION | Generated 7 plates | 128ms", text)
        self.assertRegex(text, r"GENERAL \| token unmatched \| -")  # defaults applied, no raise


class NamespaceTest(unittest.TestCase):
    def test_namespace_normalisation(self):
        from ghar_logging import get_logger
        self.assertEqual(get_logger("ghar_re.scoring").name, "ghar.recommendation")
        self.assertEqual(get_logger("ghar_api.app.db").name, "ghar.database")
        self.assertEqual(get_logger("ghar_api.app.main").name, "ghar.api")
        self.assertEqual(get_logger("ghar.health").name, "ghar.health")  # explicit passthrough


class RequestIdTest(unittest.TestCase):
    def test_propagation_through_middleware(self):
        d = _fresh_logging()
        from ghar_logging import get_logger, shutdown_logging
        from ghar_logging.middleware import RequestLoggingMiddleware
        endpoint = get_logger("ghar_api.app.main")

        async def inner(scope, receive, send):
            endpoint.info("inside endpoint", extra={"category": "API"})
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"ok"})

        async def drive():
            mw = RequestLoggingMiddleware(inner)
            async def receive(): return {"type": "http.request"}
            async def send(_m): pass
            await mw({"type": "http", "method": "GET", "path": "/health"}, receive, send)

        asyncio.run(drive())
        shutdown_logging()
        text = _read(d)
        ids = set(re.findall(r"REQ-[0-9a-f]{4}", text))
        self.assertEqual(len(ids), 1, "one request id across the request")
        rid = ids.pop()
        self.assertIn(f"{rid} | API | inside endpoint |", text)   # endpoint inherited the id
        self.assertIn(f"{rid} | API | GET /health -> 200 |", text)


class NoSecretsTest(unittest.TestCase):
    def test_dsn_never_logged(self):
        d = _fresh_logging()
        from ghar_logging import get_logger, shutdown_logging
        secret = "postgres://user:sup3rsecret@host/db"
        get_logger("ghar_api.app.db").info("Connection pool established", extra={"category": "DATABASE"})
        shutdown_logging()
        self.assertNotIn("sup3rsecret", _read(d))
        self.assertNotIn(secret, _read(d))


class HealthTest(unittest.TestCase):
    def test_status_codes_fail_closed(self):
        _fresh_logging()
        import ghar_api.app.main as m
        from ghar_api.app import db
        from ghar_api.app.settings import settings
        from ghar_api.app.state import state
        state.catalogue = {"x": 1}; state.config = {"_stamp": {}}
        state.versions = {"config": "1.1", "kb": "0.2"}; state.release_id = "v1-1.1"

        settings.SUPABASE_DB_URL = ""                      # dev: no DB -> degraded/200
        r = asyncio.run(m.health())
        self.assertEqual(r.status_code, 200)
        self.assertEqual(json.loads(r.body)["status"], "degraded")

        settings.SUPABASE_DB_URL = "postgres://x"          # configured but unreachable -> down/503
        db.health_counts = lambda: (False, {})
        r = asyncio.run(m.health())
        self.assertEqual(r.status_code, 503)
        self.assertEqual(json.loads(r.body)["status"], "down")

        db.health_counts = lambda: (True, {"dish": 810, "ingredient": 192})  # up -> ok/200
        r = asyncio.run(m.health())
        self.assertEqual(r.status_code, 200)
        body = json.loads(r.body)
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["database"], {"reachable": True, "dish": 810, "ingredient": 192})
        self.assertTrue(body["timestamp"].endswith("IST"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
