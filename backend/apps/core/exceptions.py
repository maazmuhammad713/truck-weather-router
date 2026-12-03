from collections.abc import Mapping
from typing import Any


class ApplicationError(Exception):
    """Base for errors that are reported to API clients in a structured form.

    `code` is a stable, machine-readable identifier; `message` is safe to show to end users.
    Mapping to HTTP status codes is the API layer's concern, not the raiser's.
    """

    code = "application_error"
    default_message = "The request could not be completed."

    def __init__(self, message: str | None = None, *, details: Mapping[str, Any] | None = None):
        self.message = message or self.default_message
        self.details: dict[str, Any] = dict(details or {})
        super().__init__(self.message)


class InvalidInputError(ApplicationError):
    code = "invalid_input"
    default_message = "The request contains values that cannot be processed."


class NotFoundError(ApplicationError):
    code = "not_found"
    default_message = "The requested resource was not found."


class ProviderError(ApplicationError):
    """An upstream service answered with something we cannot use."""

    code = "provider_error"
    default_message = "An upstream service returned an unexpected response."

    def __init__(
        self,
        message: str | None = None,
        *,
        provider: str,
        details: Mapping[str, Any] | None = None,
    ):
        super().__init__(message, details=details)
        self.provider = provider


class ProviderUnavailableError(ProviderError):
    """An upstream service could not be reached or kept failing after retries."""

    code = "provider_unavailable"
    default_message = "An upstream service is temporarily unavailable. Please try again shortly."
