"""Builds the configured provider adapters.

The single place that knows which concrete provider backs each port. Instances are cached
for the life of the process so that HTTP connections are pooled across requests, and each
provider is wrapped in a cache so repeated lookups do not spend upstream quota.
"""

from functools import cache

from django.conf import settings

from apps.integrations.caching import (
    CachedGeocodingProvider,
    CachedRoutingProvider,
    CachedWeatherProvider,
)
from apps.integrations.open_meteo.client import OpenMeteoClient
from apps.integrations.open_meteo.weather import OpenMeteoWeather
from apps.integrations.openrouteservice.client import OpenRouteServiceClient
from apps.integrations.openrouteservice.geocoding import OpenRouteServiceGeocoding
from apps.integrations.openrouteservice.routing import OpenRouteServiceRouting
from apps.integrations.ports.geocoding import GeocodingProvider
from apps.integrations.ports.routing import RoutingProvider
from apps.integrations.ports.weather import WeatherProvider

ROUTES_TTL_SECONDS = 6 * 60 * 60  # Road networks change slowly.
PLACES_TTL_SECONDS = 24 * 60 * 60
WEATHER_TTL_SECONDS = 30 * 60  # Forecast models refresh roughly hourly.


@cache
def _openrouteservice_client(base_url_setting: str) -> OpenRouteServiceClient:
    config = settings.OPENROUTESERVICE
    return OpenRouteServiceClient(
        api_key=config["API_KEY"],
        base_url=config[base_url_setting],
        timeout_seconds=config["TIMEOUT_SECONDS"],
    )


@cache
def routing_provider() -> RoutingProvider:
    return CachedRoutingProvider(
        OpenRouteServiceRouting(_openrouteservice_client("ROUTING_BASE_URL")),
        timeout_seconds=ROUTES_TTL_SECONDS,
    )


@cache
def geocoding_provider() -> GeocodingProvider:
    return CachedGeocodingProvider(
        OpenRouteServiceGeocoding(
            _openrouteservice_client("GEOCODING_BASE_URL"), countries=settings.GEOCODING_COUNTRIES
        ),
        timeout_seconds=PLACES_TTL_SECONDS,
    )


@cache
def weather_provider() -> WeatherProvider:
    config = settings.OPEN_METEO
    return CachedWeatherProvider(
        OpenMeteoWeather(
            OpenMeteoClient(base_url=config["BASE_URL"], timeout_seconds=config["TIMEOUT_SECONDS"])
        ),
        timeout_seconds=WEATHER_TTL_SECONDS,
    )
