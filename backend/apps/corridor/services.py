from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from django.utils import timezone

from apps.core.exceptions import InvalidInputError
from apps.core.geo import Coordinate
from apps.core.timeutils import floor_hour
from apps.corridor.grid import corridor_cells
from apps.integrations.ports.weather import HourlyWeather, WeatherProvider
from apps.risk.model import DEFAULT_RISK_MODEL, RiskModel, WeatherConditions

FRAME_TOLERANCE = timedelta(minutes=30)


@dataclass(frozen=True, slots=True)
class CorridorRequest:
    paths: tuple[tuple[Coordinate, ...], ...]
    start_at: datetime
    hours: int
    load_lbs: float


@dataclass(frozen=True, slots=True)
class CorridorForecast:
    """Hourly weather over a grid of cells, stored frame by frame.

    `levels[t][c]` is the risk level of cell `c` at `times[t]` (None where no forecast exists);
    the other series use the same layout. Frames make a time slider a simple index lookup.
    """

    cell_size_degrees: float
    cells: tuple[Coordinate, ...]
    times: tuple[datetime, ...]
    levels: tuple[tuple[int | None, ...], ...]
    wind_mph: tuple[tuple[float | None, ...], ...]
    rain_in_per_hr: tuple[tuple[float | None, ...], ...]
    snow_in_per_hr: tuple[tuple[float | None, ...], ...]


@dataclass(frozen=True, slots=True)
class CellReading:
    level: int
    wind_mph: float
    rain_in_per_hr: float
    snow_in_per_hr: float


Frames = Sequence[Sequence[CellReading | None]]


class CorridorForecaster:
    """Forecasts weather risk across the corridor around a trip, hour by hour."""

    def __init__(
        self,
        weather: WeatherProvider,
        *,
        risk_model: RiskModel = DEFAULT_RISK_MODEL,
        clock: Callable[[], datetime] = timezone.now,
        half_width_miles: float = 40.0,
        max_cells: int = 250,
    ):
        self._weather = weather
        self._risk_model = risk_model
        self._clock = clock
        self._half_width_miles = half_width_miles
        self._max_cells = max_cells

    def forecast(self, request: CorridorRequest) -> CorridorForecast:
        start = floor_hour(request.start_at)
        latest_available = floor_hour(self._clock() + self._weather.forecast_horizon)
        if start > latest_available:
            raise InvalidInputError(
                "The start time is beyond the available forecast range.",
                details={"field": "start_at"},
            )

        step, cells = corridor_cells(
            request.paths, half_width_miles=self._half_width_miles, max_cells=self._max_cells
        )
        times = tuple(start + timedelta(hours=h) for h in range(request.hours + 1))
        forecasts = self._weather.hourly_forecasts(
            cells, start=start, end=min(times[-1], latest_available)
        )
        frames = [
            [
                self._reading(forecast.at(moment, tolerance=FRAME_TOLERANCE), request.load_lbs)
                for forecast in forecasts
            ]
            for moment in times
        ]
        return CorridorForecast(
            cell_size_degrees=step,
            cells=tuple(cells),
            times=times,
            levels=_series(frames, lambda reading: reading.level),
            wind_mph=_series(frames, lambda reading: reading.wind_mph),
            rain_in_per_hr=_series(frames, lambda reading: reading.rain_in_per_hr),
            snow_in_per_hr=_series(frames, lambda reading: reading.snow_in_per_hr),
        )

    def _reading(self, hour: HourlyWeather | None, load_lbs: float) -> CellReading | None:
        if hour is None:
            return None
        conditions = WeatherConditions(
            wind_mph=hour.wind_mph,
            rain_in_per_hr=hour.rain_in_per_hr,
            snow_in_per_hr=hour.snow_in_per_hr,
        )
        return CellReading(
            level=int(self._risk_model.assess(conditions, load_lbs=load_lbs).level),
            wind_mph=hour.wind_mph,
            rain_in_per_hr=hour.rain_in_per_hr,
            snow_in_per_hr=hour.snow_in_per_hr,
        )


def _series[T](
    frames: Frames, pick: Callable[[CellReading], T]
) -> tuple[tuple[T | None, ...], ...]:
    return tuple(
        tuple(None if reading is None else pick(reading) for reading in frame) for frame in frames
    )
