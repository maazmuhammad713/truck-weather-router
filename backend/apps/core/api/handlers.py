"""JSON replacements for Django's HTML 404/500 pages, used for requests outside DRF views."""

from django.http import HttpRequest, JsonResponse

from apps.core.api.errors import error_body


def not_found(request: HttpRequest, exception: Exception) -> JsonResponse:  # noqa: ARG001
    return JsonResponse(
        error_body("not_found", f"No endpoint matches {request.path!r}."), status=404
    )


def server_error(request: HttpRequest) -> JsonResponse:  # noqa: ARG001
    return JsonResponse(error_body("server_error", "An unexpected error occurred."), status=500)
