from dataclasses import replace
from datetime import timedelta
from typing import Any

import pytest

from apps.core.exceptions import InvalidInputError
from apps.core.geo import Coordinate
from apps.corridor.services import CorridorForecaster, CorridorRequest
from apps.risk.levels import RiskLevel
from tests.fakes import NOW, FakeWeatherProvider, windy_north_of

PATH = (Coordinate(lat=39.7, lng=-105.0), Coordinate(lat=40.5, lng=-105.0))


BASE_REQUEST = CorridorRequest(
    paths=(PATH,), start_at=NOW + timedelta(minutes=20), hours=6, load_lbs=45_000
)


def request(**changes: Any) -> CorridorRequest:
    return replace(BASE_REQUEST, **changes)


def forecaster(weather: FakeWeatherProvider) -> CorridorForecaster:
    return CorridorForecaster(weather, clock=lambda: NOW, half_width_miles=15, max_cells=200)


def test_frames_cover_every_hour_and_cell() -> None:
    result = forecaster(FakeWeatherProvider()).forecast(request())

    assert result.times[0] == NOW
    assert len(result.times) == 7
    assert result.times[-1] - result.times[0] == timedelta(hours=6)
    for series in (result.levels, result.wind_mph, result.rain_in_per_hr, result.snow_in_per_hr):
        assert len(series) == 7
        assert all(len(frame) == len(result.cells) for frame in series)
    assert result.cell_size_degrees == 0.1


def test_levels_account_for_the_load() -> None:
    # 40 mph is High, but Severe above 40,000 lb.
    weather = FakeWeatherProvider(windy_north_of(40.0, wind=40))

    light = forecaster(weather).forecast(request(load_lbs=20_000))
    heavy = forecaster(weather).forecast(request(load_lbs=45_000))

    assert max(level for level in light.levels[0] if level is not None) == RiskLevel.HIGH
    assert max(level for level in heavy.levels[0] if level is not None) == RiskLevel.SEVERE
    assert max(w for w in heavy.wind_mph[0] if w is not None) == 40


def test_hours_without_forecast_are_null() -> None:
    result = forecaster(FakeWeatherProvider(available=False)).forecast(request())

    assert all(level is None for frame in result.levels for level in frame)
    assert all(value is None for frame in result.snow_in_per_hr for value in frame)


def test_does_not_request_beyond_the_forecast_horizon() -> None:
    weather = FakeWeatherProvider()
    start = NOW + timedelta(days=16) - timedelta(hours=2)

    forecaster(weather).forecast(request(start_at=start, hours=6))

    assert weather.calls[0][2] == NOW + timedelta(days=16)


def test_rejects_start_beyond_the_forecast_horizon() -> None:
    with pytest.raises(InvalidInputError, match="beyond the available forecast"):
        forecaster(FakeWeatherProvider()).forecast(request(start_at=NOW + timedelta(days=17)))
