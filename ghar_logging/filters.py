"""Injects the request id and defaults the structured fields on every record.

- `request_id`: taken from the contextvar (spec §7) unless a call site set it via
  `extra=`. MUST run on the emitting side (the QueueHandler), not the listener
  thread, so the correct request context is captured — see config.py.
- `category` (spec §5) and `duration_ms` (spec §3): defaulted so records that omit
  them never raise in the formatter.
"""
import logging

from .context import get_request_id


class ContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if not getattr(record, "request_id", None):
            record.request_id = get_request_id()
        if not hasattr(record, "category"):
            record.category = "GENERAL"
        if not hasattr(record, "duration_ms"):
            record.duration_ms = None
        return True
