from dataclasses import dataclass, field
from datetime import datetime

from apps.core.geo import Coordinate
from apps.integrations.ports.routing import Route
from apps.integrations.ports.weather import HourlyWeather
from apps.risk.levels import RiskLevel
from apps.risk.model import RiskAssessment


@dataclass(frozen=True, slots=True)
class RoutePoint:
    """A sampled position on a route, before weather is attached.

    `mile` is the distance from the start; `covered_miles` is the stretch of road this point
    stands for (half the gap to each neighbour), so the points of a route add up to its length.
    """

    mile: float
    coordinate: Coordinate
    elapsed_seconds: float
    covered_miles: float


@dataclass(frozen=True, slots=True)
class Checkpoint:
    point: RoutePoint
    eta: datetime
    weather: HourlyWeather | None
    risk: RiskAssessment | None

    @property
    def level(self) -> RiskLevel | None:
        return self.risk.level if self.risk else None


@dataclass(frozen=True, slots=True)
class RouteScore:
    distance_miles: float
    duration_seconds: float
    miles_by_level: dict[RiskLevel, float] = field(hash=False)
    unrated_miles: float
    average_risk: float
    worst_level: RiskLevel | None

    def miles_at(self, level: RiskLevel) -> float:
        return self.miles_by_level.get(level, 0.0)


@dataclass(frozen=True, slots=True)
class RouteOption:
    id: str
    route: Route
    checkpoints: tuple[Checkpoint, ...]
    score: RouteScore


@dataclass(frozen=True, slots=True)
class Recommendation:
    route_id: str
    reason: str
    advisories: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class TripPlan:
    departure_at: datetime
    load_lbs: float
    checkpoint_interval_miles: int
    routes: tuple[RouteOption, ...]
    """Ranked best first."""
    recommendation: Recommendation
