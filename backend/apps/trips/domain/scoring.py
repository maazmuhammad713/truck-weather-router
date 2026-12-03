from collections.abc import Sequence

from apps.integrations.ports.routing import Route
from apps.risk.levels import RiskLevel
from apps.trips.domain.models import Checkpoint, RouteScore


def score_route(route: Route, checkpoints: Sequence[Checkpoint]) -> RouteScore:
    """Summarise a route's exposure: miles spent at each risk level and the mileage-weighted
    average risk. Checkpoints without weather count as unrated and do not affect the average."""
    miles_by_level = dict.fromkeys(RiskLevel, 0.0)
    unrated_miles = 0.0
    weighted_risk = 0.0

    for checkpoint in checkpoints:
        miles = checkpoint.point.covered_miles
        level = checkpoint.level
        if level is None:
            unrated_miles += miles
            continue
        miles_by_level[level] += miles
        weighted_risk += level * miles

    rated_miles = sum(miles_by_level.values())
    rated_levels = [c.level for c in checkpoints if c.level is not None]
    return RouteScore(
        distance_miles=route.distance_miles,
        duration_seconds=route.duration_seconds,
        miles_by_level=miles_by_level,
        unrated_miles=unrated_miles,
        average_risk=weighted_risk / rated_miles if rated_miles > 0 else 0.0,
        worst_level=max(rated_levels, default=None),
    )
