from collections.abc import Sequence
from typing import Any

from django.apps import AppConfig
from django.conf import settings
from django.core.checks import CheckMessage, Warning


def check_cors_origins(
    app_configs: Sequence[AppConfig] | None,  # noqa: ARG001
    **kwargs: Any,  # noqa: ARG001
) -> list[CheckMessage]:
    """The web app is served from another origin, so the API must name it explicitly."""
    origins: list[str] = settings.CORS_ALLOWED_ORIGINS
    if not origins:
        return [
            Warning(
                "CORS_ALLOWED_ORIGINS is empty.",
                hint="Browsers will block the web app's requests until its origin is listed.",
                id="core.W001",
            )
        ]
    insecure = [origin for origin in origins if origin.startswith("http://")]
    if insecure:
        return [
            Warning(
                f"CORS_ALLOWED_ORIGINS includes non-HTTPS origins: {', '.join(insecure)}.",
                hint="Production origins should use https://.",
                id="core.W002",
            )
        ]
    return []
