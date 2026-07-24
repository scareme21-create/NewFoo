"""Public error API for Ghar (Error Handling & Resilience Spec §4/§5).

Shared by the API and the engine without coupling the engine to the API (same
pattern as ghar_logging). Import the exception classes + the code register here:

    from ghar_errors import GharValidationError, SafetyUnavailableError, ERROR_CODES
"""
from .codes import ERROR_CODES, is_registered, meaning
from .retry import retry_transient
from .exceptions import (
    GharError,
    GharValidationError,
    GharNotFoundError,
    GharConfigError,
    GharDataError,
    SafetyError,
    SafetyFilterError,
    SafetyUnavailableError,
    EmptyCandidatePoolError,
    InfrastructureError,
    ExternalServiceError,
    GharAuthError,
    GharForbiddenError,
)

__all__ = [
    "ERROR_CODES", "is_registered", "meaning", "retry_transient",
    "GharError", "GharValidationError", "GharNotFoundError", "GharConfigError",
    "GharDataError", "SafetyError", "SafetyFilterError", "SafetyUnavailableError",
    "EmptyCandidatePoolError", "InfrastructureError", "ExternalServiceError",
    "GharAuthError", "GharForbiddenError",
]
