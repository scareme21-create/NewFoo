"""Central logging configuration (spec §9). Standard library only.

Configured ONCE via init_logging() at startup:
  - a QueueHandler on the `ghar` logger enqueues records (with the ContextFilter
    applied on the *emitting* side, so the request-id contextvar is captured
    correctly — the QueueListener runs on another thread where it would be lost);
  - a QueueListener owns the console + daily-rotating file handlers on a
    background thread, keeping file I/O off the async request path.
shutdown_logging() stops the listener (call from FastAPI lifespan shutdown).

Settings are read once from env vars with safe defaults (spec §15); env is used
(not a dotfile) to respect the non-admin, no-hidden-files environment.
"""
import gzip
import logging
import os
import shutil
from logging.handlers import QueueHandler, QueueListener, TimedRotatingFileHandler
from queue import SimpleQueue

from .filters import ContextFilter
from .formatter import GharFormatter

# Best-effort: honour GHAR_LOG_* placed in the visible settings file.
try:
    from dotenv import load_dotenv
    load_dotenv("ghar_settings.txt")
    load_dotenv()
except Exception:
    pass

_listener: QueueListener | None = None
_configured = False


def _bool_env(name: str, default: bool) -> bool:
    return os.environ.get(name, str(default)).strip().lower() == "true"


def _settings() -> dict:
    return {
        "level": os.environ.get("GHAR_LOG_LEVEL", "INFO").upper(),
        "dir": os.environ.get("GHAR_LOG_DIR", "./logs"),
        "retention_days": int(os.environ.get("GHAR_LOG_RETENTION_DAYS", "180")),
        "console": _bool_env("GHAR_LOG_CONSOLE", True),
    }


def _gzip_rotator(source: str, dest: str) -> None:
    """On rollover, gzip the finished file into archive/ (spec §9)."""
    with open(source, "rb") as f_in, gzip.open(dest + ".gz", "wb") as f_out:
        shutil.copyfileobj(f_in, f_out)
    os.remove(source)


def _archive_namer(archive_dir: str):
    def namer(default_name: str) -> str:
        # TimedRotatingFileHandler proposes "<dir>/ghar.log.2026-07-24";
        # redirect the rolled file into archive/ (the rotator appends ".gz").
        return os.path.join(archive_dir, os.path.basename(default_name))
    return namer


def init_logging() -> None:
    """Build the handlers once and start the queue listener. Idempotent."""
    global _listener, _configured
    if _configured:
        return
    s = _settings()
    archive_dir = os.path.join(s["dir"], "archive")
    os.makedirs(archive_dir, exist_ok=True)

    fmt = GharFormatter()

    file_handler = TimedRotatingFileHandler(
        os.path.join(s["dir"], "ghar.log"),
        when="midnight", utc=False, backupCount=s["retention_days"], encoding="utf-8",
    )
    file_handler.setFormatter(fmt)
    file_handler.rotator = _gzip_rotator
    file_handler.namer = _archive_namer(archive_dir)

    sink_handlers: list[logging.Handler] = [file_handler]
    if s["console"]:
        console = logging.StreamHandler()
        console.setFormatter(fmt)
        sink_handlers.append(console)

    # ContextFilter goes on the QueueHandler (emitting side) so the request-id
    # contextvar is read in the request's context, not on the listener thread.
    queue: SimpleQueue = SimpleQueue()
    queue_handler = QueueHandler(queue)
    queue_handler.addFilter(ContextFilter())

    root = logging.getLogger("ghar")
    root.setLevel(s["level"])
    root.handlers.clear()
    root.addHandler(queue_handler)
    root.propagate = False  # don't double-log through Python's root logger

    _listener = QueueListener(queue, *sink_handlers, respect_handler_level=True)
    _listener.start()
    _configured = True


def shutdown_logging() -> None:
    """Flush and stop the background listener, closing its handlers (lifespan shutdown)."""
    global _listener, _configured
    if _listener is not None:
        _listener.stop()
        for handler in _listener.handlers:
            try:
                handler.close()
            except Exception:
                pass
        _listener = None
    logging.getLogger("ghar").handlers.clear()
    _configured = False
