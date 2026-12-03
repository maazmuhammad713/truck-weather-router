"""The parts of Open-Meteo forecast responses the adapter relies on."""

from typing import Self

from pydantic import model_validator

from apps.core.http.payload import ProviderPayload

Series = tuple[float | None, ...]


class HourlySeries(ProviderPayload):
    time: tuple[int, ...]
    wind_speed_10m: Series
    wind_gusts_10m: Series
    rain: Series
    showers: Series
    snowfall: Series

    @model_validator(mode="after")
    def _series_align_with_time(self) -> Self:
        expected = len(self.time)
        series = (self.wind_speed_10m, self.wind_gusts_10m, self.rain, self.showers, self.snowfall)
        if any(len(values) != expected for values in series):
            raise ValueError("Every hourly series must have one value per timestamp.")
        return self


class LocationResponse(ProviderPayload):
    hourly: HourlySeries


class ErrorResponse(ProviderPayload):
    reason: str = ""
