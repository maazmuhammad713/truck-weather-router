from collections.abc import Mapping
from typing import Any

from apps.core.exceptions import (
    ApplicationError,
    InvalidInputError,
    NotFoundError,
    ProviderError,
    ProviderUnavailableError,
)

# Most specific classes first: the first match wins.
_STATUS_BY_ERROR: tuple[tuple[type[ApplicationError], int], ...] = (
    (ProviderUnavailableError, 503),
    (ProviderError, 502),
    (NotFoundError, 404),
    (InvalidInputError, 422),
)
_DEFAULT_STATUS = 400


def status_for(error: ApplicationError) -> int:
    for error_type, status_code in _STATUS_BY_ERROR:
        if isinstance(error, error_type):
            return status_code
    return _DEFAULT_STATUS


def error_body(code: str, message: str, details: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The single error shape every API response uses."""
    return {"error": {"code": code, "message": message, "details": dict(details or {})}}
