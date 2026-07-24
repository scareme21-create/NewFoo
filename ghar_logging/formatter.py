"""The frozen §3 log-line layout, with IST timestamps.

    <IST timestamp> | <LEVEL> | <module> | <request_id> | <CATEGORY> | <message> | <duration_ms?>

Timestamps are always Asia/Kolkata via zoneinfo — never the OS/server timezone —
and suffixed literally with `IST` (spec §3).
"""
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

_IST = ZoneInfo("Asia/Kolkata")


class GharFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        ts = datetime.fromtimestamp(record.created, _IST).strftime("%Y-%m-%d %H:%M:%S IST")
        # request_id / category / duration_ms are defaulted by ContextFilter, but we
        # re-default defensively so a stray record without the filter still formats.
        request_id = getattr(record, "request_id", "-") or "-"
        category = getattr(record, "category", "GENERAL")
        duration = getattr(record, "duration_ms", None)
        duration_s = f"{duration}ms" if duration not in (None, "-") else "-"

        line = (f"{ts} | {record.levelname} | {record.name} | {request_id} | "
                f"{category} | {record.getMessage()} | {duration_s}")
        if record.exc_info:
            line += "\n" + self.formatException(record.exc_info)
        if record.stack_info:
            line += "\n" + self.formatStack(record.stack_info)
        return line
