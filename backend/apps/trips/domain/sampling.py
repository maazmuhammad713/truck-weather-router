import math
from collections.abc import Sequence

from apps.core.geo import cumulative_miles, interpolate, locate_along
from apps.integrations.ports.routing import Route
from apps.trips.domain.models import RoutePoint

# A final interval shorter than this share of the spacing is merged into the previous one,
# so the destination does not get a checkpoint a few hundred metres after the last one.
MIN_FINAL_INTERVAL_SHARE = 0.25

CHECKPOINT_INTERVALS_MILES = (10, 25, 50)


def checkpoint_interval_for(
    route_miles: float,
    requested_miles: int,
    *,
    max_checkpoints: int,
    intervals: Sequence[int] = CHECKPOINT_INTERVALS_MILES,
) -> int:
    """The requested spacing, or the next wider standard one that keeps a route of
    `route_miles` within `max_checkpoints` (origin and destination included).

    Past the widest standard spacing, the spacing grows to whatever fits.
    """

    def fits(interval: float) -> bool:
        return math.ceil(route_miles / interval) + 1 <= max_checkpoints

    for interval in sorted(i for i in {*intervals, requested_miles} if i >= requested_miles):
        if fits(interval):
            return interval
    return math.ceil(route_miles / (max_checkpoints - 1))


def sample_route(route: Route, interval_miles: float) -> list[RoutePoint]:
    """Checkpoints every `interval_miles` along the route, plus the origin and destination.

    Distances are measured on the geometry and scaled to the route's reported length, so mile
    markers and covered miles agree with the distance shown for the route.
    """
    if interval_miles <= 0:
        raise ValueError("Checkpoint interval must be positive.")

    cumulative = cumulative_miles(route.geometry)
    geometry_miles = cumulative[-1]
    scale = route.distance_miles / geometry_miles if geometry_miles > 0 else 0.0
    marks = _marks(geometry_miles, interval_miles / scale if scale else interval_miles)

    points = []
    for index, mark in enumerate(marks):
        segment, fraction = locate_along(cumulative, mark)
        start_elapsed = route.elapsed_seconds[segment]
        end_elapsed = route.elapsed_seconds[segment + 1]
        previous_gap = mark - marks[index - 1] if index > 0 else 0.0
        next_gap = marks[index + 1] - mark if index < len(marks) - 1 else 0.0
        points.append(
            RoutePoint(
                mile=mark * scale,
                coordinate=interpolate(
                    route.geometry[segment], route.geometry[segment + 1], fraction
                ),
                elapsed_seconds=start_elapsed + (end_elapsed - start_elapsed) * fraction,
                covered_miles=(previous_gap + next_gap) / 2 * scale,
            )
        )
    return points


def _marks(total: float, spacing: float) -> list[float]:
    marks = [0.0]
    while marks[-1] + spacing < total:
        marks.append(marks[-1] + spacing)
    if len(marks) > 1 and total - marks[-1] < spacing * MIN_FINAL_INTERVAL_SHARE:
        marks.pop()
    marks.append(total)
    return marks
