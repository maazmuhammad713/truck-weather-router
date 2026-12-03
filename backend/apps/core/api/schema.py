from typing import Any

from apps.core.api.fields import ErrorResponseSerializer


def error_responses(*statuses: int) -> dict[int, Any]:
    """OpenAPI response entries for the given error statuses, all using the shared envelope."""
    return dict.fromkeys(statuses, ErrorResponseSerializer)
