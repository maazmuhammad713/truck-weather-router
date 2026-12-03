from collections.abc import Sequence
from datetime import datetime, timedelta

import pytest

from apps.core.exceptions import ProviderError, ProviderUnavailableError
from apps.core.geo import Coordinate
from apps.integrations.fallback import FallbackWeatherProvider
from apps.integrations.ports.weather import LocationForecast
from tests.fakes import NOW, FakeWeatherProvider

A = Coordinate(lat=39.0, lng=-105.0)
B = Coordinate(lat=40.0, lng=-105.0)
WINDOW = {"start": NOW, "end": NOW + timedelta(hours=2)}


class FailingWeatherProvider:
    forecast_horizon = timedelta(days=16)

    def __init__(self, error: ProviderError):
        self.error = error
        self.calls = 0

    def hourly_forecasts(
        self,
        points: Sequence[Coordinate],  # noqa: ARG002
        *,
        start: datetime,  # noqa: ARG002
        end: datetime,  # noqa: ARG002
    ) -> list[LocationForecast]:
        self.calls += 1
        raise self.error


class PartlyAvailable(FakeWeatherProvider):
    """Forecasts every point except `missing`."""

    def __init__(self, missing: Coordinate):
        super().__init__()
        self._missing = missing

    def hourly_forecasts(
        self, points: Sequence[Coordinate], *, start: datetime, end: datetime
    ) -> list[LocationForecast]:
        forecasts = super().hourly_forecasts(points, start=start, end=end)
        return [
            LocationForecast(coordinate=f.coordinate, hours=())
            if f.coordinate == self._missing
            else f
            for f in forecasts
        ]


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def unavailable() -> ProviderUnavailableError:
    return ProviderUnavailableError(provider="primary", details={"status": 429})


def test_uses_only_the_primary_when_it_forecasts_everything() -> None:
    fallback = FakeWeatherProvider()
    provider = FallbackWeatherProvider(FakeWeatherProvider(), fallback)

    forecasts = provider.hourly_forecasts([A, B], **WINDOW)

    assert all(f.hours for f in forecasts)
    assert fallback.calls == []
    assert provider.forecast_horizon == timedelta(days=16)


def test_fills_only_the_points_the_primary_missed() -> None:
    fallback = FakeWeatherProvider()
    provider = FallbackWeatherProvider(PartlyAvailable(missing=B), fallback)

    forecasts = provider.hourly_forecasts([A, B], **WINDOW)

    assert [f.coordinate for f in forecasts] == [A, B]
    assert all(f.hours for f in forecasts)
    assert [call[0] for call in fallback.calls] == [1]


def test_keeps_the_gaps_when_the_fallback_fails_too() -> None:
    provider = FallbackWeatherProvider(
        PartlyAvailable(missing=B), FailingWeatherProvider(unavailable())
    )

    a, b = provider.hourly_forecasts([A, B], **WINDOW)

    assert a.hours
    assert b.hours == ()


def test_skips_an_unavailable_primary_until_the_cooldown_ends() -> None:
    clock = Clock()
    primary = FailingWeatherProvider(unavailable())
    fallback = FakeWeatherProvider()
    provider = FallbackWeatherProvider(
        primary, fallback, cooldown=timedelta(minutes=5), clock=clock
    )

    assert all(f.hours for f in provider.hourly_forecasts([A], **WINDOW))
    clock.now += 299
    provider.hourly_forecasts([A], **WINDOW)
    assert primary.calls == 1

    clock.now += 2
    provider.hourly_forecasts([A], **WINDOW)
    assert primary.calls == 2
    assert len(fallback.calls) == 3


def test_other_primary_failures_fall_back_without_a_cooldown() -> None:
    primary = FailingWeatherProvider(ProviderError("Bad payload.", provider="primary"))
    provider = FallbackWeatherProvider(primary, FakeWeatherProvider())

    provider.hourly_forecasts([A], **WINDOW)
    provider.hourly_forecasts([A], **WINDOW)

    assert primary.calls == 2


def test_raises_when_both_providers_fail() -> None:
    provider = FallbackWeatherProvider(
        FailingWeatherProvider(unavailable()),
        FailingWeatherProvider(ProviderError("Down.", provider="fallback")),
    )

    with pytest.raises(ProviderError, match="Down"):
        provider.hourly_forecasts([A], **WINDOW)
