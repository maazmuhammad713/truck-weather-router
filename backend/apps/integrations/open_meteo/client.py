import logging

import httpx

from apps.core.exceptions import ApplicationError
from apps.core.http.client import BaseHttpClient
from apps.integrations.open_meteo.schemas import ErrorResponse

logger = logging.getLogger(__name__)


class OpenMeteoClient(BaseHttpClient):
    provider_name = "open-meteo"

    def error_for_response(self, response: httpx.Response) -> ApplicationError:
        # Requests are built by this service, so a rejection is a bug worth logging in full.
        try:
            reason = ErrorResponse.model_validate(response.json()).reason
        except ValueError:
            reason = ""
        logger.warning("Open-Meteo rejected a request (HTTP %s): %s", response.status_code, reason)
        return super().error_for_response(response)
