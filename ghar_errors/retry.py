"""Bounded-backoff retry for TRANSIENT errors only (Resilience spec §6).

Retries `fn` only while `is_transient(exc)` is True (connection timeout, pool
exhaustion, reset). Deterministic failures (validation, constraint, bad SQL,
anything under SafetyError) are NEVER retried — retrying them only wastes time.
Bounded: `max_attempts` (default 3) with ~100ms → 300ms → 1s backoff; each retry
logs at WARNING with the attempt number (the request_id is injected by the logging
filter). Standard library only — no retry dependency.
"""
import time
from collections.abc import Callable
from typing import TypeVar

from ghar_logging import get_logger

log = get_logger("ghar.database")
T = TypeVar("T")

_DEFAULT_BACKOFF = (0.1, 0.3, 1.0)  # seconds between attempts (spec §6)


def retry_transient(
    fn: Callable[[], T],
    *,
    is_transient: Callable[[BaseException], bool],
    max_attempts: int = 3,
    backoff: tuple[float, ...] = _DEFAULT_BACKOFF,
    label: str = "operation",
    category: str = "DATABASE",
) -> T:
    last: BaseException | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return fn()
        except BaseException as e:  # noqa: BLE001 — predicate decides transient vs not
            if not is_transient(e):
                raise  # deterministic — never retry (§6)
            last = e
            if attempt >= max_attempts:
                break
            delay = backoff[min(attempt - 1, len(backoff) - 1)]
            log.warning(
                f"transient failure on {label}, retry {attempt}/{max_attempts - 1} in {int(delay * 1000)}ms",
                extra={"category": category},
            )
            time.sleep(delay)
    assert last is not None
    raise last  # attempts exhausted — surface to the caller (§6)
