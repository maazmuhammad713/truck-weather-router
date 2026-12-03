from enum import IntEnum, StrEnum


class RiskLevel(IntEnum):
    """Ordered so comparisons and `max()` mean "more dangerous"; the value doubles as a score."""

    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4

    @property
    def slug(self) -> str:
        return self.name.lower()

    @property
    def label(self) -> str:
        return self.name.replace("_", " ").title()


RISK_LEVEL_SLUGS = tuple(level.slug for level in RiskLevel)


class Hazard(StrEnum):
    WIND = "wind"
    RAIN = "rain"
    SNOW = "snow"
