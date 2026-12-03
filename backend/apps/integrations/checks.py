from collections.abc import Sequence
from typing import Any

from django.apps import AppConfig
from django.conf import settings
from django.core.checks import CheckMessage, Warning


def check_provider_credentials(
    app_configs: Sequence[AppConfig] | None,  # noqa: ARG001
    **kwargs: Any,  # noqa: ARG001
) -> list[CheckMessage]:
    if settings.OPENROUTESERVICE.get("API_KEY"):
        return []
    return [
        Warning(
            "OPENROUTESERVICE_API_KEY is not set.",
            hint="Routing and place search will fail until a key is configured.",
            id="integrations.W001",
        )
    ]
