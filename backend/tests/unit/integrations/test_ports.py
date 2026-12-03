from datetime import UTC, datetime, timedelta

import pytest

from apps.core.geo import Coordinate
from apps.integrations.ports.routing import Route, RouteRequest
from apps.integrations.ports.weather import HourlyWeather, LocationForecast

A = Coordinate(lat=39.0, lng=-105.0)
B = Coordinate(lat=40.0, lng=-105.0)
NOON = datetime(2026, 12, 3, 12, tzinfo=UTC)


def hour(at: datetime) -> HourlyWeather:
    return HourlyWeather(time=at, wind_mph=10, gust_mph=15, rain_in_per_hr=0, snow_in_per_hr=0)


class TestRouteRequest:
    def test_waypoints_include_via_points_in_order(self) -> None:
        via = Coordinate(lat=39.5, lng=-105.5)

        assert RouteRequest(origin=A, destination=B, via=(via,)).waypoints == (A, via, B)

    @pytest.mark.parametrize(
        ("fields", "message"),
        [({"alternatives": 0}, "At least one route"), ({"gross_weight_lbs": 0}, "positive")],
    )
    def test_rejects_invalid_values(self, fields: dict[str, float], message: str) -> None:
        with pytest.raises(ValueError, match=message):
            RouteRequest(origin=A, destination=B, **fields)  # type: ignore[arg-type]


class TestRoute:
    @pytest.mark.parametrize(
        ("geometry", "elapsed", "message"),
        [
            ((A,), (0.0,), "at least two points"),
            ((A, B), (0.0,), "one entry per geometry point"),
            ((A, B), (10.0, 5.0), "never decrease"),
        ],
    )
    def test_rejects_inconsistent_data(
        self, geometry: tuple[Coordinate, ...], elapsed: tuple[float, ...], message: str
    ) -> None:
        with pytest.raises(ValueError, match=message):
            Route(geometry=geometry, elapsed_seconds=elapsed, distance_miles=1, duration_seconds=1)


class TestLocationForecast:
    @pytest.fixture
    def forecast(self) -> LocationForecast:
        hours = tuple(hour(NOON + timedelta(hours=n)) for n in range(3))
        return LocationForecast(coordinate=A, hours=hours)

    @pytest.mark.parametrize(
        ("moment", "expected_offset_hours"),
        [
            (NOON, 0),
            (NOON + timedelta(minutes=29), 0),
            (NOON + timedelta(minutes=31), 1),
            (NOON - timedelta(minutes=45), 0),
            (NOON + timedelta(hours=3), 2),
        ],
    )
    def test_returns_nearest_hour(
        self, forecast: LocationForecast, moment: datetime, expected_offset_hours: int
    ) -> None:
        nearest = forecast.at(moment)

        assert nearest is not None
        assert nearest.time == NOON + timedelta(hours=expected_offset_hours)

    def test_returns_none_outside_tolerance(self, forecast: LocationForecast) -> None:
        assert forecast.at(NOON + timedelta(hours=5)) is None
        assert forecast.at(NOON - timedelta(hours=2)) is None

    def test_empty_forecast_has_no_hours(self) -> None:
        assert LocationForecast(coordinate=A, hours=()).at(NOON) is None

    def test_rejects_unsorted_hours(self) -> None:
        with pytest.raises(ValueError, match="increasing time order"):
            LocationForecast(coordinate=A, hours=(hour(NOON), hour(NOON)))
