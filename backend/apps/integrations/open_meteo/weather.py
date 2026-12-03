from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from itertools import batched
from typing import Any

from apps.core.concurrency import map_concurrently
from apps.core.exceptions import ProviderError
from apps.core.geo import Coordinate
from apps.core.http.payload import parse_payload
from apps.integrations.open_meteo.client import OpenMeteoClient
from apps.integrations.open_meteo.schemas import HourlySeries, LocationResponse
from apps.integrations.ports.weather import HourlyWeather, LocationForecast

HOURLY_VARIABLES = ("wind_speed_10m", "wind_gusts_10m", "rain", "showers", "snowfall")
ONE_HOUR = timedelta(hours=1)


class OpenMeteoWeather:
    """Hourly forecasts from Open-Meteo for many points at once.

    Points are sent in batches (one request per batch, run concurrently) to keep URLs short.
    Coordinates are rounded to about 100 m, well below the forecast models' grid spacing.
    """

    forecast_horizon = timedelta(days=16)

    def __init__(
        self,
        client: OpenMeteoClient,
        *,
        points_per_request: int = 100,
        max_concurrent_requests: int = 4,
    ):
        self._client = client
        self._points_per_request = points_per_request
        self._max_concurrent_requests = max_concurrent_requests

    def hourly_forecasts(
        self, points: Sequence[Coordinate], *, start: datetime, end: datetime
    ) -> list[LocationForecast]:
        if start.tzinfo is None or end.tzinfo is None:
            raise ValueError("Forecast window must use timezone-aware datetimes.")
        if end < start:
            raise ValueError("Forecast window ends before it starts.")

        window = (_floor_hour(start), _ceil_hour(end))
        batches = list(batched(points, self._points_per_request, strict=False))
        results = map_concurrently(
            lambda batch: self._fetch(batch, *window),
            batches,
            max_workers=self._max_concurrent_requests,
        )
        return [forecast for batch_result in results for forecast in batch_result]

    def _fetch(
        self, points: Sequence[Coordinate], start: datetime, end: datetime
    ) -> list[LocationForecast]:
        params: dict[str, Any] = {
            "latitude": ",".join(f"{p.lat:.3f}" for p in points),
            "longitude": ",".join(f"{p.lng:.3f}" for p in points),
            "hourly": ",".join(HOURLY_VARIABLES),
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "timezone": "GMT",
            "timeformat": "unixtime",
            "start_hour": start.strftime("%Y-%m-%dT%H:%M"),
            "end_hour": end.strftime("%Y-%m-%dT%H:%M"),
        }
        payload = self._client.get_json("/v1/forecast", params=params)
        # A single location comes back as an object rather than a one-element list.
        payload = payload if isinstance(payload, list) else [payload]
        provider = self._client.provider_name
        locations = parse_payload(list[LocationResponse], payload, provider=provider)
        if len(locations) != len(points):
            raise ProviderError(
                f"Expected forecasts for {len(points)} points, got {len(locations)}.",
                provider=provider,
            )
        return [
            LocationForecast(coordinate=point, hours=_to_hours(location.hourly))
            for point, location in zip(points, locations, strict=True)
        ]


def _to_hours(series: HourlySeries) -> tuple[HourlyWeather, ...]:
    """Convert columns to hourly rows, dropping hours the model has no complete data for."""
    hours = []
    rows = zip(
        series.time,
        series.wind_speed_10m,
        series.wind_gusts_10m,
        series.rain,
        series.showers,
        series.snowfall,
        strict=True,
    )
    for timestamp, wind, gust, rain, showers, snow in rows:
        if wind is None or gust is None or rain is None or showers is None or snow is None:
            continue
        hours.append(
            HourlyWeather(
                time=datetime.fromtimestamp(timestamp, UTC),
                wind_mph=wind,
                gust_mph=gust,
                # `rain` is large-scale rain only; convective showers are reported separately.
                rain_in_per_hr=rain + showers,
                snow_in_per_hr=snow,
            )
        )
    return tuple(hours)


def _floor_hour(moment: datetime) -> datetime:
    return moment.astimezone(UTC).replace(minute=0, second=0, microsecond=0)


def _ceil_hour(moment: datetime) -> datetime:
    floored = _floor_hour(moment)
    return floored if floored == moment.astimezone(UTC) else floored + ONE_HOUR
