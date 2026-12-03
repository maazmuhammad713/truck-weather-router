"""Builds the configured provider adapters.

The single place that knows which concrete provider backs each port. Instances are cached
for the life of the process so that HTTP connections are pooled across requests.
"""

from functools import cache

from django.conf import settings

from apps.integrations.open_meteo.client import OpenMeteoClient
from apps.integrations.open_meteo.weather import OpenMeteoWeather
from apps.integrations.openrouteservice.client import OpenRouteServiceClient
from apps.integrations.openrouteservice.geocoding import OpenRouteServiceGeocoding
from apps.integrations.openrouteservice.routing import OpenRouteServiceRouting
from apps.integrations.ports.geocoding import GeocodingProvider
from apps.integrations.ports.routing import RoutingProvider
from apps.integrations.ports.weather import WeatherProvider


@cache
def _openrouteservice_client() -> OpenRouteServiceClient:
    config = settings.OPENROUTESERVICE
    return OpenRouteServiceClient(
        api_key=config["API_KEY"],
        base_url=config["BASE_URL"],
        timeout_seconds=config["TIMEOUT_SECONDS"],
    )


@cache
def routing_provider() -> RoutingProvider:
    return OpenRouteServiceRouting(_openrouteservice_client())


@cache
def geocoding_provider() -> GeocodingProvider:
    return OpenRouteServiceGeocoding(
        _openrouteservice_client(), countries=settings.GEOCODING_COUNTRIES
    )


@cache
def weather_provider() -> WeatherProvider:
    config = settings.OPEN_METEO
    return OpenMeteoWeather(
        OpenMeteoClient(base_url=config["BASE_URL"], timeout_seconds=config["TIMEOUT_SECONDS"])
    )
