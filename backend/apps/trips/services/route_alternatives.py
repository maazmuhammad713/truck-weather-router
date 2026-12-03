import logging
from dataclasses import dataclass

from apps.core.concurrency import map_concurrently
from apps.core.geo import (
    Coordinate,
    destination_point,
    haversine_miles,
    initial_bearing_degrees,
    interpolate,
)
from apps.integrations.ports.routing import (
    Route,
    RouteNotFoundError,
    RouteRequest,
    RoutingProvider,
)
from apps.trips.domain.similarity import overlap_ratio

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class AlternativesPolicy:
    target_count: int = 3
    # Detour via points, as a share of the straight-line trip length, tried tier by tier.
    # Positive values lie to the right of the direction of travel, negative to the left.
    detour_tiers: tuple[tuple[float, ...], ...] = ((0.15, -0.15), (0.3, -0.3))
    # Reject candidates that are mostly the same road as a route already accepted...
    max_overlap: float = 0.85
    # ...or so much slower than the fastest route that no driver would consider them.
    max_duration_ratio: float = 1.6


def detour_via_point(origin: Coordinate, destination: Coordinate, share: float) -> Coordinate:
    """A point off to the side of the trip's midpoint, used to pull a route onto other roads."""
    midpoint = interpolate(origin, destination, 0.5)
    sideways = (initial_bearing_degrees(origin, destination) + 90) % 360
    return destination_point(midpoint, sideways, share * haversine_miles(origin, destination))


class RouteAlternativesFinder:
    """Finds up to `target_count` distinct routes between two points.

    The routing provider's own alternatives are used first. When it returns too few (common for
    long trips), routes forced through detour points on either side of the direct line are tried,
    and kept only if they are genuinely different and not unreasonably slow.
    """

    def __init__(self, routing: RoutingProvider, policy: AlternativesPolicy | None = None):
        self._routing = routing
        self._policy = policy or AlternativesPolicy()

    def find(
        self, origin: Coordinate, destination: Coordinate, *, gross_weight_lbs: float | None
    ) -> list[Route]:
        policy = self._policy
        accepted: list[Route] = []
        for route in self._routing.routes(
            RouteRequest(
                origin=origin,
                destination=destination,
                alternatives=policy.target_count,
                gross_weight_lbs=gross_weight_lbs,
            )
        ):
            self._consider(route, accepted)

        for tier in policy.detour_tiers:
            if len(accepted) >= policy.target_count:
                break
            via_points = [detour_via_point(origin, destination, share) for share in tier]
            candidates = map_concurrently(
                lambda via: self._route_via(origin, destination, via, gross_weight_lbs),
                via_points,
            )
            for candidate in candidates:
                if candidate is not None and len(accepted) < policy.target_count:
                    self._consider(candidate, accepted)

        return sorted(accepted, key=lambda route: route.duration_seconds)

    def _route_via(
        self,
        origin: Coordinate,
        destination: Coordinate,
        via: Coordinate,
        gross_weight_lbs: float | None,
    ) -> Route | None:
        request = RouteRequest(
            origin=origin, destination=destination, via=(via,), gross_weight_lbs=gross_weight_lbs
        )
        try:
            return self._routing.routes(request)[0]
        except RouteNotFoundError:
            logger.info("No route through detour point %s; skipping it.", via)
            return None

    def _consider(self, candidate: Route, accepted: list[Route]) -> None:
        if accepted:
            fastest = min(route.duration_seconds for route in accepted)
            if candidate.duration_seconds > fastest * self._policy.max_duration_ratio:
                return
            if any(
                overlap_ratio(candidate.geometry, route.geometry) > self._policy.max_overlap
                for route in accepted
            ):
                return
        accepted.append(candidate)
