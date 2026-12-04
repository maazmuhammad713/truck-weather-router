"""Serializer fields shared by the API.

Single points are `{"lat": .., "lng": ..}` objects. Lines are arrays of GeoJSON positions
(`[lng, lat]`), the order map libraries expect, so geometry can be drawn without conversion.
Large numeric payloads use custom fields that build plain lists directly; DRF's generic
`ListField` costs a Python call per number, which dominates response time for big grids.
"""

from collections.abc import Sequence
from datetime import datetime
from typing import TYPE_CHECKING, Any, ClassVar

from django.utils import timezone
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.core.geo import Coordinate

if TYPE_CHECKING:
    from django_stubs_ext import StrPromise


class LatLngSerializer(serializers.Serializer[Any]):
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lng = serializers.FloatField(min_value=-180, max_value=180)


class AwareDateTimeField(serializers.DateTimeField):
    """A date-time that must carry its UTC offset.

    DRF would read a bare `2026-12-04T06:00:00` in the server's time zone (UTC), silently
    moving a trip by the client's offset. Requiring the offset removes the guess.
    """

    default_error_messages: ClassVar[dict[str, str | StrPromise]] = {
        "naive": "Include a UTC offset, e.g. 2026-12-04T06:00:00-07:00.",
    }

    def enforce_timezone(self, value: datetime) -> datetime:
        if timezone.is_naive(value):
            self.fail("naive")
        return super().enforce_timezone(value)


@extend_schema_field(LatLngSerializer)
class CoordinateField(serializers.Field):  # type: ignore[type-arg]
    default_error_messages: ClassVar[dict[str, str | StrPromise]] = {
        "invalid": "Expected an object with numeric `lat` and `lng`.",
        "out_of_range": "{reason}",
    }

    def to_internal_value(self, data: Any) -> Coordinate:
        if not isinstance(data, dict):
            self.fail("invalid")
        try:
            lat, lng = _number(data["lat"]), _number(data["lng"])
        except KeyError, TypeError, ValueError:
            self.fail("invalid")
        try:
            return Coordinate(lat=lat, lng=lng)
        except ValueError as exc:
            self.fail("out_of_range", reason=str(exc))

    def to_representation(self, value: Coordinate) -> dict[str, float]:
        return {"lat": round(value.lat, 6), "lng": round(value.lng, 6)}


@extend_schema_field(
    {
        "type": "array",
        "items": {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 2},
        "description": "Positions as [lng, lat] pairs.",
    }
)
class PositionsField(serializers.Field):  # type: ignore[type-arg]
    default_error_messages: ClassVar[dict[str, str | StrPromise]] = {
        "invalid": "Expected an array of [lng, lat] number pairs.",
        "too_short": "At least {min_points} positions are required.",
        "too_long": "At most {max_points} positions are allowed.",
        "out_of_range": "{reason}",
    }

    def __init__(self, *, min_points: int = 2, max_points: int | None = None, **kwargs: Any):
        self.min_points = min_points
        self.max_points = max_points
        super().__init__(**kwargs)

    def to_internal_value(self, data: Any) -> tuple[Coordinate, ...]:
        if not isinstance(data, list):
            self.fail("invalid")
        if len(data) < self.min_points:
            self.fail("too_short", min_points=self.min_points)
        if self.max_points is not None and len(data) > self.max_points:
            self.fail("too_long", max_points=self.max_points)
        try:
            pairs = [(_number(item[0]), _number(item[1])) for item in data if len(item) == 2]
        except TypeError, ValueError, IndexError:
            self.fail("invalid")
        if len(pairs) != len(data):
            self.fail("invalid")
        try:
            return tuple(Coordinate(lat=lat, lng=lng) for lng, lat in pairs)
        except ValueError as exc:
            self.fail("out_of_range", reason=str(exc))

    def to_representation(self, value: Sequence[Coordinate]) -> list[list[float]]:
        return [[round(point.lng, 5), round(point.lat, 5)] for point in value]


@extend_schema_field(
    {
        "type": "array",
        "items": {"type": "array", "items": {"type": "number", "nullable": True}},
    }
)
class NumberMatrixField(serializers.Field):  # type: ignore[type-arg]
    """Read-only rows of numbers (or nulls), rounded to `decimals` places."""

    def __init__(self, *, decimals: int = 2, **kwargs: Any):
        self.decimals = decimals
        kwargs["read_only"] = True
        super().__init__(**kwargs)

    def to_representation(
        self, value: Sequence[Sequence[float | None]]
    ) -> list[list[float | None]]:
        digits = self.decimals
        return [[None if v is None else round(v, digits) for v in row] for row in value]


def _number(value: Any) -> float:
    # bool is an int subclass; `true` is not a coordinate.
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise TypeError("Not a number.")
    return float(value)


class ErrorDetailSerializer(serializers.Serializer[Any]):
    code = serializers.CharField()
    message = serializers.CharField()
    details = serializers.DictField(child=serializers.JSONField())


class ErrorResponseSerializer(serializers.Serializer[Any]):
    """The shape of every error response; used for API documentation."""

    error = ErrorDetailSerializer()
