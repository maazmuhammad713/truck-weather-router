from collections.abc import Callable

from django.http import HttpRequest, HttpResponse

from apps.core.api.views import HealthView

HEALTH_PATH = "/api/v1/health/"


class HealthCheckMiddleware:
    """Answers the health check ahead of the rest of the stack.

    Platform probes call the container by its internal address, which is not one of
    `ALLOWED_HOSTS`; host validation (and the HTTPS redirect) would otherwise turn every
    probe into an error. The response comes from the same view the API documents.
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]):
        self.get_response = get_response
        self._view = HealthView.as_view()

    def __call__(self, request: HttpRequest) -> HttpResponse:
        if request.method in ("GET", "HEAD") and request.path == HEALTH_PATH:
            response = self._view(request)
            response.render()
            return response
        return self.get_response(request)
