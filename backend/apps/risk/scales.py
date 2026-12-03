"""Per-hazard thresholds, declared as data so they read like the rule table they implement.

A band starts at its threshold and runs up to the next one. Thresholds are inclusive by
default (`25 mph` is already Moderate); an exclusive threshold covers rules phrased as
"more than", such as rain above 1.00 in/hr.
"""

from dataclasses import dataclass
from itertools import pairwise

from apps.risk.levels import Hazard, RiskLevel


@dataclass(frozen=True, slots=True)
class Threshold:
    level: RiskLevel
    minimum: float
    inclusive: bool = True

    def is_reached_by(self, value: float) -> bool:
        return value >= self.minimum if self.inclusive else value > self.minimum


@dataclass(frozen=True, slots=True)
class HazardScale:
    """Maps a measurement to a risk level. Anything below the first threshold is Low."""

    hazard: Hazard
    unit: str
    thresholds: tuple[Threshold, ...]

    def __post_init__(self) -> None:
        if not self.thresholds:
            raise ValueError(f"{self.hazard} scale needs at least one threshold.")
        if self.thresholds[0].level <= RiskLevel.LOW:
            raise ValueError(f"{self.hazard} scale: Low is implied below the first threshold.")
        for lower, upper in pairwise(self.thresholds):
            if not (lower.level < upper.level and lower.minimum <= upper.minimum):
                raise ValueError(f"{self.hazard} scale thresholds must ascend in level and value.")

    def classify(self, value: float) -> RiskLevel:
        level = RiskLevel.LOW
        for threshold in self.thresholds:
            if not threshold.is_reached_by(value):
                break
            level = threshold.level
        return level


WIND = HazardScale(
    hazard=Hazard.WIND,
    unit="mph",
    thresholds=(
        Threshold(RiskLevel.MODERATE, 25),
        Threshold(RiskLevel.HIGH, 35),
        Threshold(RiskLevel.SEVERE, 45),
        Threshold(RiskLevel.NO_TRAVEL, 55),
    ),
)

RAIN = HazardScale(
    hazard=Hazard.RAIN,
    unit="in/hr",
    thresholds=(
        Threshold(RiskLevel.MODERATE, 0.10),
        Threshold(RiskLevel.HIGH, 0.25),
        Threshold(RiskLevel.SEVERE, 0.50),
        Threshold(RiskLevel.NO_TRAVEL, 1.00, inclusive=False),
    ),
)

SNOW = HazardScale(
    hazard=Hazard.SNOW,
    unit="in/hr",
    thresholds=(
        Threshold(RiskLevel.MODERATE, 0.5),
        Threshold(RiskLevel.HIGH, 1.0),
        Threshold(RiskLevel.SEVERE, 2.0),
        Threshold(RiskLevel.NO_TRAVEL, 3.0, inclusive=False),
    ),
)
