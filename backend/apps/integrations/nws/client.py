from typing import Any

import httpx

from apps.core.exceptions import ApplicationError, NotFoundError
from apps.core.http.client import BaseHttpClient


class OutsideCoverageError(NotFoundError):
    code = "outside_coverage"
    default_message = "The National Weather Service has no forecast for this location."


class NwsClient(BaseHttpClient):
    """api.weather.gov. No key, but every request must carry an identifying User-Agent."""

    provider_name = "nws"

    def __init__(self, *, user_agent: str, **kwargs: Any):
        super().__init__(
            headers={"User-Agent": user_agent, "Accept": "application/geo+json"}, **kwargs
        )

    def error_for_response(self, response: httpx.Response) -> ApplicationError:
        # Points outside the US (or over open water) have no forecast office.
        if response.status_code == 404:
            return OutsideCoverageError()
        return super().error_for_response(response)
