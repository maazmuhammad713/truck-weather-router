"""Builders for trip domain objects with readable defaults."""

from apps.core.geo import Coordinate
from apps.risk.levels import Hazard, RiskLevel
from apps.risk.model import HazardAssessment, RiskAssessment
from apps.trips.domain.models import Checkpoint, RouteOption, RoutePoint, RouteScore
from tests.fakes import NOW, make_route

ROUTE = make_route((39.0, -105.0), (40.0, -105.0))


def checkpoint(level: RiskLevel | None, *, miles: float = 10.0) -> Checkpoint:
    risk = None
    if level is not None:
        wind = HazardAssessment(hazard=Hazard.WIND, value=0.0, level=level)
        risk = RiskAssessment(level=level, hazards=(wind,))
    return Checkpoint(
        point=RoutePoint(
            mile=0.0,
            coordinate=Coordinate(lat=39.0, lng=-105.0),
            elapsed_seconds=0.0,
            covered_miles=miles,
        ),
        eta=NOW,
        weather=None,
        risk=risk,
    )


def score(
    *,
    no_travel: float = 0.0,
    severe: float = 0.0,
    high: float = 0.0,
    average: float = 0.5,
    duration: float = 3600.0,
    unrated: float = 0.0,
) -> RouteScore:
    return RouteScore(
        distance_miles=100.0,
        duration_seconds=duration,
        miles_by_level={
            RiskLevel.NO_TRAVEL: no_travel,
            RiskLevel.SEVERE: severe,
            RiskLevel.HIGH: high,
        },
        unrated_miles=unrated,
        average_risk=average,
        worst_level=None,
    )


def option(route_id: str, route_score: RouteScore) -> RouteOption:
    return RouteOption(id=route_id, route=ROUTE, checkpoints=(), score=route_score)
