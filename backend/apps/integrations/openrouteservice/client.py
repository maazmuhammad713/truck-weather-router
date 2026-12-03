import logging
from typing import Any

import httpx

from apps.core.exceptions import ApplicationError, ProviderError
from apps.core.http.client import BaseHttpClient
from apps.integrations.openrouteservice.schemas import ErrorDetail, ErrorResponse
from apps.integrations.ports.routing import RouteNotFoundError, TripTooLongError

logger = logging.getLogger(__name__)

# Internal error codes documented for the directions service.
ROUTE_NOT_FOUND = 2009
POINT_NOT_FOUND = 2010
LIMIT_EXCEEDED = 2004


class OpenRouteServiceClient(BaseHttpClient):
    provider_name = "openrouteservice"

    def __init__(self, *, api_key: str, base_url: str, **kwargs: Any):
        # The gateway enforces content negotiation, and GeoJSON directions are served as
        # application/geo+json; a plain JSON Accept header is refused with 406.
        super().__init__(
            base_url=base_url,
            headers={"Authorization": api_key, "Accept": "application/json, application/geo+json"},
            **kwargs,
        )

    def error_for_response(self, response: httpx.Response) -> ApplicationError:
        if response.status_code in (401, 403):
            logger.error("OpenRouteService rejected the API key (HTTP %s).", response.status_code)
            return ProviderError(
                "The routing service is not configured correctly.", provider=self.provider_name
            )

        code = _error_code(response)
        if code == ROUTE_NOT_FOUND:
            return RouteNotFoundError()
        if code == POINT_NOT_FOUND:
            return RouteNotFoundError("A location is too far from a road that trucks can use.")
        if code == LIMIT_EXCEEDED:
            return TripTooLongError()
        return super().error_for_response(response)


def _error_code(response: httpx.Response) -> int | None:
    try:
        body = ErrorResponse.model_validate(response.json())
    except ValueError:  # Includes pydantic's ValidationError.
        return None
    return body.error.code if isinstance(body.error, ErrorDetail) else None
