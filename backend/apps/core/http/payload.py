"""Validation of provider response bodies.

Each adapter declares the slice of a provider's payload it relies on as a `ProviderPayload`
schema. Anything that does not match surfaces as a `ProviderError` at the boundary instead of
a `KeyError` deep inside business logic.
"""

from collections.abc import Hashable
from functools import cache
from typing import Any, cast

from pydantic import BaseModel, ConfigDict, TypeAdapter, ValidationError

from apps.core.exceptions import ProviderError


class ProviderPayload(BaseModel):
    """Base for provider schemas: immutable and tolerant of fields we do not use."""

    model_config = ConfigDict(frozen=True, extra="ignore")


@cache
def _adapter(schema: Any) -> TypeAdapter[Any]:
    return TypeAdapter(schema)


def parse_payload[T](schema: type[T], data: Any, *, provider: str) -> T:
    try:
        # Schemas are classes or generic aliases such as list[Model], all hashable at runtime.
        parsed: T = _adapter(cast(Hashable, schema)).validate_python(data)
    except ValidationError as exc:
        raise ProviderError(
            f"{provider} returned a payload in an unexpected format.", provider=provider
        ) from exc
    return parsed
