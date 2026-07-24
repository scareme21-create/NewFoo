"""Public logging API for Ghar (spec §8). Import from here only.

    from ghar_logging import get_logger
    logger = get_logger(__name__)
    logger.info("Generated 7 plates", extra={"category": "RECOMMENDATION", "duration_ms": 128})

get_logger normalises a module's __name__ to the frozen ghar.* namespace (§6), so
call sites stay simple. An already-"ghar.*" name is used as-is (lets instrumentation
pass an explicit category namespace).
"""
import logging

from .config import init_logging, shutdown_logging

__all__ = ["get_logger", "init_logging", "shutdown_logging"]

# Longest-prefix wins. Maps source modules to the frozen §6 namespaces.
_NAMESPACE_MAP: list[tuple[str, str]] = [
    ("ghar_api.app.db", "ghar.database"),
    ("ghar_api.app.health", "ghar.health"),
    ("ghar_api.app.auth", "ghar.auth"),
    ("ghar_logging.middleware", "ghar.api"),
    ("ghar_api", "ghar.api"),
    ("ghar_re", "ghar.recommendation"),
    ("ghar_logging", "ghar.system"),
    ("seed_ghar", "ghar.seed"),
    ("seed", "ghar.seed"),
    ("migrat", "ghar.migration"),
]


def _normalise(name: str) -> str:
    if name.startswith("ghar."):        # explicit ghar.* namespace passed in
        return name
    for prefix, namespace in sorted(_NAMESPACE_MAP, key=lambda kv: len(kv[0]), reverse=True):
        if name == prefix or name.startswith(prefix):
            return namespace
    return "ghar.general"


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(_normalise(name))
