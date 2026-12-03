from collections.abc import Iterator

import pytest
from pytest_django.fixtures import Settings

from apps.integrations import factory
from apps.integrations.checks import check_provider_credentials
from apps.integrations.open_meteo.weather import OpenMeteoWeather
from apps.integrations.openrouteservice.geocoding import OpenRouteServiceGeocoding
from apps.integrations.openrouteservice.routing import OpenRouteServiceRouting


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


def test_factory_builds_configured_providers() -> None:
    assert isinstance(factory.routing_provider(), OpenRouteServiceRouting)
    assert isinstance(factory.geocoding_provider(), OpenRouteServiceGeocoding)
    assert isinstance(factory.weather_provider(), OpenMeteoWeather)


def test_factory_reuses_instances() -> None:
    assert factory.routing_provider() is factory.routing_provider()


def test_missing_api_key_is_reported(settings: Settings) -> None:
    settings.OPENROUTESERVICE = {**settings.OPENROUTESERVICE, "API_KEY": ""}

    (warning,) = check_provider_credentials(None)

    assert warning.id == "integrations.W001"


def test_configured_api_key_passes_check() -> None:
    assert check_provider_credentials(None) == []
