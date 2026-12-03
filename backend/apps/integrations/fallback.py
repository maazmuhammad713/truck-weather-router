"""Combining weather providers so one provider's outage does not stop planning."""

import logging
import threading
import time
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta

from apps.core.exceptions import ProviderError, ProviderUnavailableError
from apps.core.geo import Coordinate
from apps.integrations.ports.weather import LocationForecast, WeatherProvider

logger = logging.getLogger(__name__)


class FallbackWeatherProvider:
    """Forecasts from `primary`, with `fallback` filling in whatever it could not provide.

    If the primary fails outright, the fallback answers the whole request; if it returns
    points without hours (a failed batch), only those are asked of the fallback. After the
    primary is unavailable (rate limited or down), it is skipped for `cooldown` so that
    requests are not slowed by its retries while it recovers.
    """

    def __init__(
        self,
        primary: WeatherProvider,
        fallback: WeatherProvider,
        *,
        cooldown: timedelta = timedelta(minutes=5),
        clock: Callable[[], float] = time.monotonic,
    ):
        self._primary = primary
        self._fallback = fallback
        self._cooldown_seconds = cooldown.total_seconds()
        self._clock = clock
        self._skip_primary_until = float("-inf")
        self._lock = threading.Lock()

    @property
    def forecast_horizon(self) -> timedelta:
        return self._primary.forecast_horizon

    def hourly_forecasts(
        self, points: Sequence[Coordinate], *, start: datetime, end: datetime
    ) -> list[LocationForecast]:
        forecasts = self._from_primary(points, start=start, end=end)
        if forecasts is None:
            return self._fallback.hourly_forecasts(points, start=start, end=end)

        missing = [index for index, forecast in enumerate(forecasts) if not forecast.hours]
        if not missing:
            return forecasts
        try:
            filled = self._fallback.hourly_forecasts(
                [points[index] for index in missing], start=start, end=end
            )
        except ProviderError as error:
            logger.warning("Fallback weather provider failed too: %s", error.message)
            return forecasts
        for index, forecast in zip(missing, filled, strict=True):
            forecasts[index] = forecast
        return forecasts

    def _from_primary(
        self, points: Sequence[Coordinate], *, start: datetime, end: datetime
    ) -> list[LocationForecast] | None:
        if self._clock() < self._skip_primary_until:
            return None
        try:
            return self._primary.hourly_forecasts(points, start=start, end=end)
        except ProviderUnavailableError as error:
            logger.warning(
                "Primary weather provider unavailable (%s); using the fallback for %.0f s.",
                error.details.get("status", "no response"),
                self._cooldown_seconds,
            )
            with self._lock:
                self._skip_primary_until = self._clock() + self._cooldown_seconds
        except ProviderError as error:
            logger.warning("Primary weather provider failed: %s", error.message)
        return None
