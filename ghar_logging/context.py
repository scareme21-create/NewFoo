"""Request-scoped context for logging — async-safe via contextvars (spec §7).

The API middleware sets a request id here; a logging filter (filters.py) injects
it into every record emitted within that request, so call sites never pass it
around manually. This is the async-safe equivalent of thread-local storage,
required because FastAPI is async.
"""
from contextvars import ContextVar, Token

# "-" is the out-of-request sentinel the §3 format expects.
_request_id: ContextVar[str] = ContextVar("ghar_request_id", default="-")


def get_request_id() -> str:
    return _request_id.get()


def set_request_id(value: str) -> Token:
    """Set the current request id; returns a token to pass to reset_request_id()."""
    return _request_id.set(value)


def reset_request_id(token: Token) -> None:
    _request_id.reset(token)
