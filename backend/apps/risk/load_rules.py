"""Wind rules that depend on the truck's load.

A heavier trailer is more exposed to rollover and lane drift in crosswinds, so some wind
speeds that are survivable when empty or lightly loaded are rated higher for heavy loads.
Rules only ever raise a level; they never lower the one the wind scale produced.
"""

import math
from dataclasses import dataclass

from apps.risk.levels import RiskLevel


@dataclass(frozen=True, slots=True)
class WindLoadRule:
    """Applies when `min_wind_mph <= wind < below_wind_mph` and the load is above `load_above_lbs`.

    `load_above_lbs=None` means the rule applies to any load.
    """

    min_wind_mph: float
    below_wind_mph: float
    load_above_lbs: float | None
    level: RiskLevel

    def __post_init__(self) -> None:
        if self.min_wind_mph >= self.below_wind_mph:
            raise ValueError("Wind range of a load rule must not be empty.")

    def applies_to(self, *, wind_mph: float, load_lbs: float) -> bool:
        in_wind_range = self.min_wind_mph <= wind_mph < self.below_wind_mph
        heavy_enough = self.load_above_lbs is None or load_lbs > self.load_above_lbs
        return in_wind_range and heavy_enough


WIND_LOAD_RULES: tuple[WindLoadRule, ...] = (
    WindLoadRule(
        min_wind_mph=55,
        below_wind_mph=math.inf,
        load_above_lbs=None,
        level=RiskLevel.NO_TRAVEL,
    ),
    WindLoadRule(
        min_wind_mph=45,
        below_wind_mph=55,
        load_above_lbs=30_000,
        level=RiskLevel.NO_TRAVEL,
    ),
    WindLoadRule(
        min_wind_mph=35,
        below_wind_mph=45,
        load_above_lbs=40_000,
        level=RiskLevel.SEVERE,
    ),
)
