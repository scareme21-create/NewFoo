"""The GharError hierarchy (Error Handling & Resilience Spec §4).

One root so the central FastAPI handler maps cleanly and safety errors are treated
specially. Anything UNDER GharError is an *expected, handled* outcome; anything not
under it is an *unexpected bug* (§18) → SYS001 / 500.

Each class carries its registered `code` (§5) and `http_status` (§2). The base
asserts the code is registered, so an unregistered code fails loudly in dev rather
than leaking an ad-hoc code (§19).
"""
from . import codes


class GharError(Exception):
    """Root of all expected, handled errors."""
    code: str = "SYS001"
    http_status: int = 500

    def __init__(self, message: str | None = None, *, code: str | None = None, detail: str | None = None):
        if code is not None:
            self.code = code
        assert codes.is_registered(self.code), f"unregistered error code: {self.code}"
        self.message = message or codes.meaning(self.code)
        self.detail = detail
        super().__init__(self.message)


class GharValidationError(GharError):
    """Bad input caught at the boundary."""
    code = "VAL001"; http_status = 400


class GharNotFoundError(GharError):
    """A requested resource does not exist."""
    code = "RES001"; http_status = 404


class GharConfigError(GharError):
    """Missing/invalid config — startup abort (no HTTP; process refuses to boot)."""
    code = "CFG001"; http_status = 500


class GharDataError(GharError):
    """Catalogue/DB inconsistency discovered at runtime."""
    code = "SYS001"; http_status = 500


class SafetyError(GharError):
    """Base for safety errors (§1)."""
    code = "SAFE001"; http_status = 503


class SafetyFilterError(SafetyError):
    """Per-dish safety evaluation failed → force-exclude the dish and continue.
    Caught INSIDE the filter step; must never bubble as a 500 (§4)."""
    code = "SAFE003"; http_status = 500  # http_status unused — this is caught, not returned


class SafetyUnavailableError(SafetyError):
    """Safety subsystem unavailable (e.g. allergen cache missing) → refuse the
    request; we cannot guarantee any dish is safe (§1 corner case)."""
    code = "SAFE001"; http_status = 503


class EmptyCandidatePoolError(GharError):
    """A legitimately empty/thin pool — a handled 200 under-fill, not a 5xx (§13)."""
    code = "REC001"; http_status = 200


class InfrastructureError(GharError):
    """DB/pool unavailable → 503 after bounded retry (§14)."""
    code = "DB001"; http_status = 503


class ExternalServiceError(GharError):
    """Soft external dependency (weather/media) failed → degrade, still return (§7)."""
    code = "EXT001"; http_status = 200


# --- Dormant until Supabase Auth ships (§2); defined for consistency, not wired. ---
class GharAuthError(GharError):
    """Invalid/absent authentication."""
    code = "AUTH001"; http_status = 401


class GharForbiddenError(GharError):
    """Authenticated but not permitted."""
    code = "AUTH003"; http_status = 403
