from bisect import bisect_left
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import pairwise
from typing import Protocol

from apps.core.exceptions import ProviderUnavailableError
from apps.core.geo import Coordinate


class WeatherUnavailableError(ProviderUnavailableError):
    code = "weather_unavailable"
    default_message = (
        "No weather forecast is available for this trip right now. Try again in a few minutes, "
        "or choose an earlier departure."
    )


@dataclass(frozen=True, slots=True)
class HourlyWeather:
    """Forecast for one hour. Rates are totals over the hour, so they read as per-hour rates."""

    time: datetime
    wind_mph: float
    gust_mph: float
    rain_in_per_hr: float
    snow_in_per_hr: float


@dataclass(frozen=True, slots=True)
class LocationForecast:
    coordinate: Coordinate
    hours: tuple[HourlyWeather, ...]

    def __post_init__(self) -> None:
        if any(later.time <= earlier.time for earlier, later in pairwise(self.hours)):
            raise ValueError("Forecast hours must be in strictly increasing time order.")

    def at(
        self, moment: datetime, *, tolerance: timedelta = timedelta(minutes=90)
    ) -> HourlyWeather | None:
        """The forecast hour closest to `moment`, or None if none is within `tolerance`."""
        times = [hour.time for hour in self.hours]
        index = bisect_left(times, moment)
        candidates = [self.hours[i] for i in (index - 1, index) if 0 <= i < len(self.hours)]
        if not candidates:
            return None
        closest = min(candidates, key=lambda hour: abs(hour.time - moment))
        return closest if abs(closest.time - moment) <= tolerance else None


class WeatherProvider(Protocol):
    @property
    def forecast_horizon(self) -> timedelta:
        """How far ahead of now forecasts are available."""
        ...

    def hourly_forecasts(
        self, points: Sequence[Coordinate], *, start: datetime, end: datetime
    ) -> list[LocationForecast]:
        """Hourly forecasts covering `start`..`end` (UTC-aware), one per point, in input order."""
        ...
