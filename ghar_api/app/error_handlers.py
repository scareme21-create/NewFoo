"""Central FastAPI exception handlers (Resilience spec §11).

One place maps exception type → HTTP status + response, so try/except isn't
scattered across endpoints. Each error is logged once with its code + request_id;
tracebacks/SQL are never leaked to clients. Response detail is gated by GHAR_ENV
(local adds detail+trace; prod stays generic).
"""
import traceback

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from ghar_errors import GharError
from ghar_logging import get_logger
from ghar_logging.context import get_request_id
from .settings import settings

log = get_logger(__name__)  # -> ghar.api


def _body(code: str, message: str, *, detail: str | None = None, trace: str | None = None) -> dict:
    err = {"code": code, "message": message, "request_id": get_request_id()}
    if settings.GHAR_ENV == "local":  # dev diagnostics only; never in prod (§11)
        if detail is not None:
            err["detail"] = detail
        if trace is not None:
            err["trace"] = trace
    return {"error": err}


async def _handle_ghar_error(_request: Request, exc: GharError) -> JSONResponse:
    # Expected, handled outcome (§18): log once at a level matching severity — no
    # traceback (it's not a bug). 2xx outcomes (e.g. empty pool) log at INFO.
    level = "info" if exc.http_status < 400 else ("warning" if exc.http_status < 500 else "error")
    getattr(log, level)(f"{exc.code} {exc.message}", extra={"category": "API"})
    return JSONResponse(_body(exc.code, exc.message, detail=exc.detail), status_code=exc.http_status)


async def _handle_validation(_request: Request, exc: RequestValidationError) -> JSONResponse:
    # Pydantic boundary validation (§9) -> our VAL001/400 shape, not FastAPI's default 422.
    log.warning("VAL001 request validation failed", extra={"category": "API"})
    return JSONResponse(
        _body("VAL001", "One or more fields are missing or invalid.", detail=str(exc.errors())),
        status_code=400,
    )


async def _handle_unexpected(_request: Request, exc: Exception) -> JSONResponse:
    # Unexpected bug (§18): the ONE place that logs the traceback; SYS001 / generic 500.
    log.exception("unhandled exception", extra={"category": "API"})
    return JSONResponse(
        _body("SYS001", "An unexpected error occurred.", detail=str(exc), trace=traceback.format_exc()),
        status_code=500,
    )


def install_error_handlers(app) -> None:
    app.add_exception_handler(RequestValidationError, _handle_validation)
    app.add_exception_handler(GharError, _handle_ghar_error)
    app.add_exception_handler(Exception, _handle_unexpected)
