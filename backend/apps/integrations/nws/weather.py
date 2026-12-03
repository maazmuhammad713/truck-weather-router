import logging
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from django.core.cache import cache as default_cache
from django.core.cache.backends.base import BaseCache

from apps.core.cache import build_cache_key, get_or_compute
from apps.core.concurrency import map_concurrently
from apps.core.exceptions import ProviderError
from apps.core.geo import Coordinate
from apps.core.http.payload import parse_payload
from apps.core.timeutils import ONE_HOUR, ceil_hour, floor_hour
from apps.core.units import kmh_to_mph, mm_to_inches
from apps.integrations.nws.client import NwsClient, OutsideCoverageError
from apps.integrations.nws.schemas import GridResponse, Layer, PointResponse
from apps.integrations.ports.weather import HourlyWeather, LocationForecast

logger = logging.getLogger(__name__)

# Roughly the depth of fresh snow per unit of its melted water; used to take the snow's
# share out of the liquid-equivalent precipitation total.
SNOW_TO_LIQUID_RATIO = 10.0
# Forecast offices and their grids almost never move.
GRID_LOOKUP_TTL_SECONDS = 7 * 24 * 60 * 60
type Converter = Callable[[float], float]

# Units the grid layers are published in, mapped to this service's units (mph and inches).
SPEED_UNITS: Mapping[str, Converter] = {
    "wmoUnit:km_h-1": kmh_to_mph,
    "wmoUnit:m_s-1": lambda metres_per_second: kmh_to_mph(metres_per_second * 3.6),
}
LENGTH_UNITS: Mapping[str, Converter] = {"wmoUnit:mm": mm_to_inches}

_DURATION = re.compile(r"^P(?:(?P<days>\d+)D)?(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?)?$")


@dataclass(frozen=True, slots=True)
class GridCell:
    office: str
    x: int
    y: int


class NwsWeather:
    """Hourly forecasts from the US National Weather Service.

    Each point is resolved once to its forecast office's 2.5 km grid cell (cached), and each
    distinct cell's forecast is fetched once per call. Points outside the US come back with
    no hours. Forecast values cover intervals of one to several hours; amounts are spread
    evenly over their interval.
    """

    forecast_horizon = timedelta(days=7)

    def __init__(
        self,
        client: NwsClient,
        *,
        max_concurrent_requests: int = 8,
        cache: BaseCache | None = None,
    ):
        self._client = client
        self._max_concurrent_requests = max_concurrent_requests
        self._cache = cache if cache is not None else default_cache

    def hourly_forecasts(
        self, points: Sequence[Coordinate], *, start: datetime, end: datetime
    ) -> list[LocationForecast]:
        if start.tzinfo is None or end.tzinfo is None:
            raise ValueError("Forecast window must use timezone-aware datetimes.")
        if end < start:
            raise ValueError("Forecast window ends before it starts.")
        window = (floor_hour(start), ceil_hour(end))

        lookups = map_concurrently(
            self._cell_or_error, points, max_workers=self._max_concurrent_requests
        )
        _raise_if_all_failed(lookups)
        cells = [lookup if isinstance(lookup, GridCell) else None for lookup in lookups]
        distinct = list(dict.fromkeys(cell for cell in cells if cell is not None))
        fetched = map_concurrently(
            lambda cell: self._hours_or_error(cell, *window),
            distinct,
            max_workers=self._max_concurrent_requests,
        )
        _raise_if_all_failed(fetched)
        hours_by_cell = {
            cell: result
            for cell, result in zip(distinct, fetched, strict=True)
            if not isinstance(result, ProviderError)
        }
        return [
            LocationForecast(coordinate=point, hours=hours_by_cell.get(cell, ()) if cell else ())
            for point, cell in zip(points, cells, strict=True)
        ]

    def _cell_or_error(self, point: Coordinate) -> GridCell | ProviderError | None:
        try:
            return self._cell_for(point)
        except ProviderError as error:
            logger.warning("NWS grid lookup for %s failed: %s", point, error.message)
            return error

    def _cell_for(self, point: Coordinate) -> GridCell | None:
        key = build_cache_key("nws:grid-cell", round(point.lat, 3), round(point.lng, 3))
        return get_or_compute(
            key,
            lambda: self._lookup_cell(point),
            timeout_seconds=GRID_LOOKUP_TTL_SECONDS,
            backend=self._cache,
        )

    def _lookup_cell(self, point: Coordinate) -> GridCell | None:
        try:
            payload = self._client.get_json(f"/points/{point.lat:.4f},{point.lng:.4f}")
        except OutsideCoverageError:
            return None
        properties = parse_payload(
            PointResponse, payload, provider=self._client.provider_name
        ).properties
        return GridCell(office=properties.gridId, x=properties.gridX, y=properties.gridY)

    def _hours_or_error(
        self, cell: GridCell, start: datetime, end: datetime
    ) -> tuple[HourlyWeather, ...] | ProviderError:
        try:
            payload = self._client.get_json(f"/gridpoints/{cell.office}/{cell.x},{cell.y}")
            grid = parse_payload(GridResponse, payload, provider=self._client.provider_name)
            return _to_hours(grid, start, end)
        except ProviderError as error:
            logger.warning("NWS forecast for %s failed: %s", cell, error.message)
            return error


def _raise_if_all_failed(results: Sequence[object]) -> None:
    """A partial outage leaves some points unforecast; a total one is the caller's to handle."""
    errors = [result for result in results if isinstance(result, ProviderError)]
    if errors and len(errors) == len(results):
        raise errors[0]


def _to_hours(grid: GridResponse, start: datetime, end: datetime) -> tuple[HourlyWeather, ...]:
    """Hourly rows for `start`..`end`, keeping only hours that every quantity covers."""
    layers = grid.properties
    wind = _hourly(layers.windSpeed, SPEED_UNITS)
    gust = _hourly(layers.windGust, SPEED_UNITS) if layers.windGust else {}
    precipitation = _hourly(layers.quantitativePrecipitation, LENGTH_UNITS, spread=True)
    snow = _hourly(layers.snowfallAmount, LENGTH_UNITS, spread=True)

    hours = []
    moment = start
    while moment <= end:
        if moment in wind and moment in precipitation and moment in snow:
            hours.append(
                HourlyWeather(
                    time=moment,
                    wind_mph=wind[moment],
                    gust_mph=max(gust.get(moment, wind[moment]), wind[moment]),
                    # Precipitation is liquid-equivalent and includes melted snow.
                    rain_in_per_hr=max(
                        precipitation[moment] - snow[moment] / SNOW_TO_LIQUID_RATIO, 0.0
                    ),
                    snow_in_per_hr=snow[moment],
                )
            )
        moment += ONE_HOUR
    return tuple(hours)


def _hourly(
    layer: Layer, units: Mapping[str, Converter], *, spread: bool = False
) -> dict[datetime, float]:
    """Expand interval values to one value per UTC hour.

    Instant quantities (wind) hold their value across the interval; amounts (precipitation,
    snowfall) are divided evenly, so each hour carries its share as a per-hour rate.
    """
    convert = units.get(layer.uom)
    if convert is None:
        raise ProviderError(f"Unexpected NWS unit {layer.uom!r}.", provider="nws")
    hourly: dict[datetime, float] = {}
    for entry in layer.values:
        if entry.value is None:
            continue
        first, length = _parse_interval(entry.validTime)
        count = max(round(length / ONE_HOUR), 1)
        value = convert(entry.value) / (count if spread else 1)
        for offset in range(count):
            hourly[first + offset * ONE_HOUR] = value
    return hourly


def _parse_interval(interval: str) -> tuple[datetime, timedelta]:
    start_text, _, duration_text = interval.partition("/")
    match = _DURATION.match(duration_text)
    if not match:
        raise ProviderError(f"Unrecognised NWS interval {interval!r}.", provider="nws")
    parts = {name: int(value or 0) for name, value in match.groupdict().items()}
    return (
        floor_hour(datetime.fromisoformat(start_text)),
        timedelta(days=parts["days"], hours=parts["hours"], minutes=parts["minutes"]),
    )
