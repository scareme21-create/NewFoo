"""FastAPI request-logging middleware (spec §11).

A pure-ASGI middleware (not BaseHTTPMiddleware) so the request-id contextvar set
here reliably propagates into the endpoint — BaseHTTPMiddleware runs the handler
in a separate task where contextvars can be lost.

Per request it: generates a REQ-xxxx id, sets the contextvar, logs START
(method, path), times the handler, logs COMPLETE (status_code, duration_ms), logs
any unhandled exception with traceback, and resets the contextvar in finally.
"""
import time
import uuid

from . import get_logger
from .context import reset_request_id, set_request_id

logger = get_logger("ghar_logging.middleware")  # -> ghar.api


class RequestLoggingMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = "REQ-" + uuid.uuid4().hex[:4]
        token = set_request_id(request_id)
        method = scope.get("method", "?")
        path = scope.get("path", "?")
        status = {"code": 500}

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                status["code"] = message["status"]
            await send(message)

        logger.info(f"{method} {path}", extra={"category": "API"})  # START
        started = time.perf_counter()
        try:
            await self.app(scope, receive, send_wrapper)
        except Exception:
            # Timing line only — the central exception handler owns the traceback,
            # so we don't double-log it here (§11 "log once").
            duration_ms = int((time.perf_counter() - started) * 1000)
            logger.warning(f"{method} {path} errored", extra={"category": "API", "duration_ms": duration_ms})
            raise
        else:
            duration_ms = int((time.perf_counter() - started) * 1000)
            logger.info(f"{method} {path} -> {status['code']}", extra={"category": "API", "duration_ms": duration_ms})
        finally:
            reset_request_id(token)
