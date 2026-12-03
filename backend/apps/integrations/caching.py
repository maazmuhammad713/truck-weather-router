"""Caching decorators for providers.

Each wrapper implements the same port as the provider it wraps, so callers cannot tell a
cached provider from a live one. Keys round coordinates so that requests for practically the
same place share an entry.
"""

from collections.abc import Sequence
from datetime import datetime, timedelta

from django.core.cache import cache as default_cache
from django.core.cache.backends.base import BaseCache

from apps.core.cache import build_cache_key, get_or_compute
from apps.core.geo import Coordinate
from apps.core.timeutils import ceil_hour, floor_hour
from apps.integrations.ports.geocoding import GeocodingProvider, Place
from apps.integrations.ports.routing import Route, RouteRequest, RoutingProvider
from apps.integrations.ports.weather import LocationForecast, WeatherProvider

ROUTE_PRECISION = 5  # ~1 m
WEATHER_PRECISION = 3  # ~100 m, finer than forecast model grids


def _rounded(point: Coordinate, digits: int) -> tuple[float, float]:
    return (round(point.lat, digits), round(point.lng, digits))


class CachedRoutingProvider:
    def __init__(
        self, inner: RoutingProvider, *, timeout_seconds: int, backend: BaseCache | None = None
    ):
        self._inner = inner
        self._timeout = timeout_seconds
        self._backend = backend

    def routes(self, request: RouteRequest) -> list[Route]:
        key = build_cache_key(
            "routes",
            [_rounded(point, ROUTE_PRECISION) for point in request.waypoints],
            request.alternatives,
            request.gross_weight_lbs,
        )
        return get_or_compute(
            key,
            lambda: self._inner.routes(request),
            timeout_seconds=self._timeout,
            backend=self._backend,
        )


class CachedGeocodingProvider:
    def __init__(
        self, inner: GeocodingProvider, *, timeout_seconds: int, backend: BaseCache | None = None
    ):
        self._inner = inner
        self._timeout = timeout_seconds
        self._backend = backend

    def search(self, text: str, *, limit: int) -> list[Place]:
        return get_or_compute(
            build_cache_key("places:search", _normalise(text), limit),
            lambda: self._inner.search(text, limit=limit),
            timeout_seconds=self._timeout,
            backend=self._backend,
        )

    def autocomplete(self, text: str, *, limit: int) -> list[Place]:
        return get_or_compute(
            build_cache_key("places:autocomplete", _normalise(text), limit),
            lambda: self._inner.autocomplete(text, limit=limit),
            timeout_seconds=self._timeout,
            backend=self._backend,
        )


def _normalise(text: str) -> str:
    return " ".join(text.casefold().split())


class CachedWeatherProvider:
    """Caches forecasts per point, so overlapping requests only fetch the points they lack."""

    def __init__(
        self, inner: WeatherProvider, *, timeout_seconds: int, backend: BaseCache | None = None
    ):
        self._inner = inner
        self._timeout = timeout_seconds
        self._backend = backend if backend is not None else default_cache

    @property
    def forecast_horizon(self) -> timedelta:
        return self._inner.forecast_horizon

    def hourly_forecasts(
        self, points: Sequence[Coordinate], *, start: datetime, end: datetime
    ) -> list[LocationForecast]:
        window = (floor_hour(start).isoformat(), ceil_hour(end).isoformat())
        keys = [
            build_cache_key("weather", _rounded(point, WEATHER_PRECISION), window)
            for point in points
        ]
        cached: dict[str, LocationForecast] = self._backend.get_many(keys)

        missing = sorted({i for i, key in enumerate(keys) if key not in cached})
        if missing:
            fetched = self._inner.hourly_forecasts(
                [points[i] for i in missing], start=start, end=end
            )
            fresh = {keys[i]: forecast for i, forecast in zip(missing, fetched, strict=True)}
            # A point without hours means its provider call failed; ask again next time.
            self._backend.set_many(
                {key: forecast for key, forecast in fresh.items() if forecast.hours},
                self._timeout,
            )
            cached.update(fresh)

        # Rebuild with the caller's exact coordinate; the cached entry may be for a point a
        # few metres away that rounds to the same key.
        return [
            LocationForecast(coordinate=point, hours=cached[key].hours)
            for point, key in zip(points, keys, strict=True)
        ]
