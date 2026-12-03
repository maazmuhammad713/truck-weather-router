from datetime import timedelta

import pytest
from django.core.cache.backends.locmem import LocMemCache

from apps.core.geo import Coordinate
from apps.integrations.caching import (
    CachedGeocodingProvider,
    CachedRoutingProvider,
    CachedWeatherProvider,
)
from apps.integrations.ports.geocoding import Place
from apps.integrations.ports.routing import RouteRequest
from tests.fakes import (
    NOW,
    FakeGeocodingProvider,
    FakeRoutingProvider,
    FakeWeatherProvider,
    make_route,
)

A = Coordinate(lat=39.0, lng=-105.0)
B = Coordinate(lat=40.0, lng=-105.0)


@pytest.fixture
def backend() -> LocMemCache:
    store = LocMemCache("caching-tests", {})
    store.clear()
    return store


def test_routing_is_cached_per_request(backend: LocMemCache) -> None:
    inner = FakeRoutingProvider([make_route((39.0, -105.0), (40.0, -105.0))])
    routing = CachedRoutingProvider(inner, timeout_seconds=60, backend=backend)

    first = routing.routes(RouteRequest(origin=A, destination=B))
    second = routing.routes(RouteRequest(origin=A, destination=B))
    routing.routes(RouteRequest(origin=A, destination=B, gross_weight_lbs=60_000))

    assert first == second
    assert len(inner.requests) == 2


def test_place_lookups_ignore_case_and_spacing(backend: LocMemCache) -> None:
    inner = FakeGeocodingProvider([Place(label="Denver, CO, USA", coordinate=A)])
    geocoding = CachedGeocodingProvider(inner, timeout_seconds=60, backend=backend)

    geocoding.autocomplete("Denver", limit=5)
    geocoding.autocomplete("  denver ", limit=5)
    geocoding.search("denver", limit=5)

    assert inner.queries == [("Denver", 5), ("denver", 5)]


def test_weather_fetches_only_points_missing_from_cache(backend: LocMemCache) -> None:
    inner = FakeWeatherProvider()
    weather = CachedWeatherProvider(inner, timeout_seconds=60, backend=backend)
    window = {"start": NOW, "end": NOW + timedelta(hours=3)}
    nearly_a = Coordinate(lat=39.00001, lng=-105.00001)

    weather.hourly_forecasts([A], **window)
    forecasts = weather.hourly_forecasts([nearly_a, B], **window)

    assert [call[0] for call in inner.calls] == [1, 1]
    # The cached entry is returned for the caller's own coordinate.
    assert [f.coordinate for f in forecasts] == [nearly_a, B]
    assert len(forecasts[0].hours) == 4


def test_weather_fully_cached_request_skips_the_provider(backend: LocMemCache) -> None:
    inner = FakeWeatherProvider()
    weather = CachedWeatherProvider(inner, timeout_seconds=60, backend=backend)
    window = {"start": NOW, "end": NOW + timedelta(hours=3)}

    first = weather.hourly_forecasts([A, B], **window)
    second = weather.hourly_forecasts([B, A], **window)

    assert len(inner.calls) == 1
    assert second == first[::-1]


def test_weather_cache_is_keyed_by_window(backend: LocMemCache) -> None:
    inner = FakeWeatherProvider()
    weather = CachedWeatherProvider(inner, timeout_seconds=60, backend=backend)

    weather.hourly_forecasts([A], start=NOW, end=NOW + timedelta(hours=3))
    weather.hourly_forecasts([A], start=NOW, end=NOW + timedelta(hours=6))

    assert len(inner.calls) == 2
    assert weather.forecast_horizon == inner.forecast_horizon


def test_weather_does_not_cache_points_the_provider_could_not_forecast(
    backend: LocMemCache,
) -> None:
    inner = FakeWeatherProvider(available=False)
    weather = CachedWeatherProvider(inner, timeout_seconds=60, backend=backend)
    window = {"start": NOW, "end": NOW + timedelta(hours=3)}

    weather.hourly_forecasts([A], **window)
    weather.hourly_forecasts([A], **window)

    assert len(inner.calls) == 2
