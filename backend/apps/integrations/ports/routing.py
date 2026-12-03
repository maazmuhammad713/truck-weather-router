from dataclasses import dataclass
from itertools import pairwise
from typing import Protocol

from apps.core.exceptions import InvalidInputError, NotFoundError
from apps.core.geo import Coordinate


class RouteNotFoundError(NotFoundError):
    code = "route_not_found"
    default_message = "No truck route connects these locations."


class TripTooLongError(InvalidInputError):
    code = "trip_too_long"
    default_message = "The trip is longer than the routing service supports."


@dataclass(frozen=True, slots=True)
class RouteRequest:
    origin: Coordinate
    destination: Coordinate
    via: tuple[Coordinate, ...] = ()
    alternatives: int = 1
    gross_weight_lbs: float | None = None

    def __post_init__(self) -> None:
        if self.alternatives < 1:
            raise ValueError("At least one route must be requested.")
        if self.gross_weight_lbs is not None and self.gross_weight_lbs <= 0:
            raise ValueError("Gross weight must be positive.")

    @property
    def waypoints(self) -> tuple[Coordinate, ...]:
        return (self.origin, *self.via, self.destination)


@dataclass(frozen=True, slots=True)
class Route:
    """A drivable path with the travel time to reach each of its points.

    `elapsed_seconds[i]` is the time from departure to `geometry[i]`, which is what lets a
    checkpoint anywhere on the route be given an arrival time.
    """

    geometry: tuple[Coordinate, ...]
    elapsed_seconds: tuple[float, ...]
    distance_miles: float
    duration_seconds: float

    def __post_init__(self) -> None:
        if len(self.geometry) < 2:
            raise ValueError("A route needs at least two points.")
        if len(self.elapsed_seconds) != len(self.geometry):
            raise ValueError("elapsed_seconds must have one entry per geometry point.")
        if any(later < earlier for earlier, later in pairwise(self.elapsed_seconds)):
            raise ValueError("elapsed_seconds must never decrease along the route.")


class RoutingProvider(Protocol):
    def routes(self, request: RouteRequest) -> list[Route]:
        """Return between 1 and `request.alternatives` routes, best first.

        Providers may return fewer alternatives than requested; callers decide how to make up
        the difference. Raises `RouteNotFoundError` when the locations cannot be connected.
        """
        ...
