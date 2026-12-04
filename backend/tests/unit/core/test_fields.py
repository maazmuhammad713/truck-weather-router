from datetime import UTC
from typing import Any

import pytest
from rest_framework import serializers

from apps.core.api.fields import (
    AwareDateTimeField,
    CoordinateField,
    NumberMatrixField,
    PositionsField,
)
from apps.core.geo import Coordinate


class TestAwareDateTimeField:
    @pytest.mark.parametrize(
        ("value", "utc_hour"),
        [("2026-12-04T06:00:00-07:00", 13), ("2026-12-04T06:00:00Z", 6)],
    )
    def test_keeps_the_given_offset(self, value: str, utc_hour: int) -> None:
        parsed = AwareDateTimeField().to_internal_value(value)

        assert parsed.astimezone(UTC).hour == utc_hour

    def test_rejects_times_without_an_offset(self) -> None:
        with pytest.raises(serializers.ValidationError, match="Include a UTC offset"):
            AwareDateTimeField().to_internal_value("2026-12-04T06:00:00")


class TestCoordinateField:
    def test_parses_and_renders(self) -> None:
        field = CoordinateField()

        point = field.to_internal_value({"lat": 39.7, "lng": -104.9})

        assert point == Coordinate(lat=39.7, lng=-104.9)
        assert field.to_representation(point) == {"lat": 39.7, "lng": -104.9}

    @pytest.mark.parametrize(
        ("value", "message"),
        [
            ([39.7, -104.9], "Expected an object"),
            ({"lat": 39.7}, "Expected an object"),
            ({"lat": "39.7", "lng": -104.9}, "Expected an object"),
            ({"lat": True, "lng": -104.9}, "Expected an object"),
            ({"lat": 91, "lng": 0}, "Latitude must be within"),
        ],
    )
    def test_rejects_invalid_input(self, value: Any, message: str) -> None:
        with pytest.raises(serializers.ValidationError, match=message):
            CoordinateField().to_internal_value(value)


class TestPositionsField:
    def test_parses_lng_lat_pairs(self) -> None:
        line = PositionsField().to_internal_value([[-105.0, 39.0], [-104.5, 39.5]])

        assert line == (Coordinate(lat=39.0, lng=-105.0), Coordinate(lat=39.5, lng=-104.5))

    def test_renders_rounded_positions(self) -> None:
        rendered = PositionsField().to_representation([Coordinate(lat=39.1234567, lng=-105.0)])

        assert rendered == [[-105.0, 39.12346]]

    @pytest.mark.parametrize(
        ("value", "message"),
        [
            ("not a list", "Expected an array"),
            ([[-105.0, 39.0]], "At least 2 positions"),
            ([[-105.0, 39.0]] * 4, "At most 3 positions"),
            ([[-105.0, 39.0], [-105.0]], "Expected an array"),
            ([[-105.0, 39.0], ["x", 39.0]], "Expected an array"),
            ([[-105.0, 39.0], 7], "Expected an array"),
            ([[-105.0, 39.0], [-200.0, 39.0]], "Longitude must be within"),
        ],
    )
    def test_rejects_invalid_input(self, value: Any, message: str) -> None:
        with pytest.raises(serializers.ValidationError, match=message):
            PositionsField(max_points=3).to_internal_value(value)


def test_number_matrix_rounds_and_keeps_nulls() -> None:
    field = NumberMatrixField(decimals=1)

    assert field.read_only
    assert field.to_representation([[1.26, None], [0.0, 3.0]]) == [[1.3, None], [0.0, 3.0]]
