import logging
from typing import Any

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.http import Http404
from rest_framework import exceptions as drf_exceptions
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

from apps.core.api.errors import error_body, status_for
from apps.core.exceptions import ApplicationError, ProviderError

logger = logging.getLogger(__name__)


def api_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """Render every API error in the `{"error": {code, message, details}}` shape."""
    if isinstance(exc, ApplicationError):
        return _application_error_response(exc)

    response = drf_exception_handler(exc, context)
    if response is not None:
        code, message, details = _describe_framework_error(exc, response.data)
        response.data = error_body(code, message, details)
        return response

    if settings.DEBUG:
        return None  # Let Django render its debug page.

    logger.exception("Unhandled error while processing %s", context.get("view"), exc_info=exc)
    return Response(error_body("server_error", "An unexpected error occurred."), status=500)


def _application_error_response(exc: ApplicationError) -> Response:
    if isinstance(exc, ProviderError):
        logger.warning("Provider %r failed: %s", exc.provider, exc.message)
    return Response(error_body(exc.code, exc.message, exc.details), status=status_for(exc))


def _describe_framework_error(exc: Exception, data: Any) -> tuple[str, str, dict[str, Any]]:
    if isinstance(exc, drf_exceptions.ValidationError):
        details = data if isinstance(data, dict) else {"non_field_errors": data}
        return "invalid_request", "The request has invalid or missing fields.", details

    message = str(data.get("detail", "")) if isinstance(data, dict) else str(data)
    if isinstance(exc, drf_exceptions.APIException):
        return str(exc.default_code), message, {}
    if isinstance(exc, Http404):
        return "not_found", message, {}
    # DRF only builds a response for APIException, Http404 and PermissionDenied.
    assert isinstance(exc, PermissionDenied)
    return "permission_denied", message, {}
