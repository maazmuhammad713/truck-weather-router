import math
from dataclasses import dataclass

from apps.risk import scales
from apps.risk.levels import Hazard, RiskLevel
from apps.risk.load_rules import WIND_LOAD_RULES, WindLoadRule
from apps.risk.scales import HazardScale


def _require_measurement(name: str, value: float) -> None:
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be a finite, non-negative number, got {value!r}.")


@dataclass(frozen=True, slots=True)
class WeatherConditions:
    """Weather at one place and hour, in the units the scales are defined in."""

    wind_mph: float
    rain_in_per_hr: float
    snow_in_per_hr: float

    def __post_init__(self) -> None:
        _require_measurement("wind_mph", self.wind_mph)
        _require_measurement("rain_in_per_hr", self.rain_in_per_hr)
        _require_measurement("snow_in_per_hr", self.snow_in_per_hr)

    def value_of(self, hazard: Hazard) -> float:
        values = {
            Hazard.WIND: self.wind_mph,
            Hazard.RAIN: self.rain_in_per_hr,
            Hazard.SNOW: self.snow_in_per_hr,
        }
        return values[hazard]


@dataclass(frozen=True, slots=True)
class HazardAssessment:
    hazard: Hazard
    value: float
    level: RiskLevel
    raised_by_load: bool = False


@dataclass(frozen=True, slots=True)
class RiskAssessment:
    level: RiskLevel
    hazards: tuple[HazardAssessment, ...]

    @property
    def drivers(self) -> tuple[HazardAssessment, ...]:
        """The hazards responsible for the overall level; empty when the level is Low."""
        if self.level == RiskLevel.LOW:
            return ()
        return tuple(h for h in self.hazards if h.level == self.level)


@dataclass(frozen=True, slots=True)
class RiskModel:
    """Rates weather for a given load: each hazard is scored on its scale, wind is then
    adjusted for the load, and the worst hazard sets the overall level."""

    wind: HazardScale = scales.WIND
    rain: HazardScale = scales.RAIN
    snow: HazardScale = scales.SNOW
    wind_load_rules: tuple[WindLoadRule, ...] = WIND_LOAD_RULES

    def assess(self, conditions: WeatherConditions, *, load_lbs: float) -> RiskAssessment:
        _require_measurement("load_lbs", load_lbs)
        hazards = (
            self._assess_wind(conditions.wind_mph, load_lbs),
            self._assess(self.rain, conditions),
            self._assess(self.snow, conditions),
        )
        return RiskAssessment(level=max(h.level for h in hazards), hazards=hazards)

    def _assess(self, scale: HazardScale, conditions: WeatherConditions) -> HazardAssessment:
        value = conditions.value_of(scale.hazard)
        return HazardAssessment(hazard=scale.hazard, value=value, level=scale.classify(value))

    def _assess_wind(self, wind_mph: float, load_lbs: float) -> HazardAssessment:
        base_level = self.wind.classify(wind_mph)
        rule_levels = [
            rule.level
            for rule in self.wind_load_rules
            if rule.applies_to(wind_mph=wind_mph, load_lbs=load_lbs)
        ]
        level = max([base_level, *rule_levels])
        return HazardAssessment(
            hazard=Hazard.WIND,
            value=wind_mph,
            level=level,
            raised_by_load=level > base_level,
        )


DEFAULT_RISK_MODEL = RiskModel()
