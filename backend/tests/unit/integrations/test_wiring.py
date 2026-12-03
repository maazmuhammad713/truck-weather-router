from collections.abc import Callable, Iterator
from typing import Any, cast

import pytest
from pytest_django.fixtures import Settings

from apps.corridor.dependencies import corridor_forecaster
from apps.corridor.services import CorridorForecaster
from apps.integrations import factory
from apps.integrations.caching import (
    CachedGeocodingProvider,
    CachedRoutingProvider,
    CachedWeatherProvider,
)
from apps.integrations.checks import check_provider_credentials
from apps.integrations.fallback import FallbackWeatherProvider
from apps.integrations.nws.weather import NwsWeather
from apps.integrations.open_meteo.weather import OpenMeteoWeather
from apps.integrations.openrouteservice.geocoding import OpenRouteServiceGeocoding
from apps.integrations.openrouteservice.routing import OpenRouteServiceRouting
from apps.trips.dependencies import trip_planner
from apps.trips.services.trip_planner import TripPlanner


@pytest.fixture(autouse=True)
def fresh_factory() -> Iterator[None]:
    providers = (
        factory.routing_provider,
        factory.geocoding_provider,
        factory.weather_provider,
        factory._openrouteservice_client,
    )
    for provider in providers:
        provider.cache_clear()
    yield
    for provider in providers:
        provider.cache_clear()


@pytest.mark.parametrize(
    ("build", "cache_type", "provider_type"),
    [
        (factory.routing_provider, CachedRoutingProvider, OpenRouteServiceRouting),
        (factory.geocoding_provider, CachedGeocodingProvider, OpenRouteServiceGeocoding),
        (factory.weather_provider, CachedWeatherProvider, FallbackWeatherProvider),
    ],
)
def test_factory_builds_cached_configured_providers(
    build: Callable[[], object], cache_type: type, provider_type: type
) -> None:
    provider: Any = build()

    assert isinstance(provider, cache_type)
    assert isinstance(cast(Any, provider)._inner, provider_type)


def test_weather_falls_back_from_open_meteo_to_nws() -> None:
    combined: Any = cast(Any, factory.weather_provider())._inner

    assert isinstance(combined._primary, OpenMeteoWeather)
    assert isinstance(combined._fallback, NwsWeather)


def test_factory_reuses_instances() -> None:
    assert factory.routing_provider() is factory.routing_provider()


def test_services_are_assembled_from_the_factory_providers() -> None:
    planner = trip_planner()
    forecaster = corridor_forecaster()

    assert isinstance(planner, TripPlanner)
    assert isinstance(forecaster, CorridorForecaster)
    assert cast(Any, forecaster)._weather is factory.weather_provider()


def test_missing_api_key_is_reported(settings: Settings) -> None:
    settings.OPENROUTESERVICE = {**settings.OPENROUTESERVICE, "API_KEY": ""}

    (warning,) = check_provider_credentials(None)

    assert warning.id == "integrations.W001"


def test_configured_api_key_passes_check() -> None:
    assert check_provider_credentials(None) == []
