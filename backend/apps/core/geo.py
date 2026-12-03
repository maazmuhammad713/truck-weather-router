"""Geographic value types and great-circle helpers.

Bounding boxes assume the area does not cross the antimeridian, which holds for road trips
on a single continent.
"""

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Self

from apps.core.units import EARTH_RADIUS_MILES

MILES_PER_DEGREE_LATITUDE = 69.055


@dataclass(frozen=True, slots=True)
class Coordinate:
    lat: float
    lng: float

    def __post_init__(self) -> None:
        if not -90.0 <= self.lat <= 90.0:
            raise ValueError(f"Latitude must be within [-90, 90], got {self.lat}.")
        if not -180.0 <= self.lng <= 180.0:
            raise ValueError(f"Longitude must be within [-180, 180], got {self.lng}.")

    @classmethod
    def from_lng_lat(cls, position: Sequence[float]) -> Self:
        """Build from a GeoJSON position, which is ordered `[lng, lat]`."""
        return cls(lat=float(position[1]), lng=float(position[0]))

    def to_lng_lat(self) -> tuple[float, float]:
        return (self.lng, self.lat)


def haversine_miles(a: Coordinate, b: Coordinate) -> float:
    lat1, lat2 = math.radians(a.lat), math.radians(b.lat)
    d_lat = lat2 - lat1
    d_lng = math.radians(b.lng - a.lng)
    h = math.sin(d_lat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(d_lng / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * math.asin(math.sqrt(h))


def interpolate(a: Coordinate, b: Coordinate, fraction: float) -> Coordinate:
    """Point at `fraction` of the way from `a` to `b`.

    Linear in degrees, which is accurate for the short segments of a road geometry.
    """
    if not 0.0 <= fraction <= 1.0:
        raise ValueError(f"Fraction must be within [0, 1], got {fraction}.")
    return Coordinate(
        lat=a.lat + (b.lat - a.lat) * fraction,
        lng=a.lng + (b.lng - a.lng) * fraction,
    )


def cumulative_miles(points: Sequence[Coordinate]) -> list[float]:
    """Distance from the first point to each point along the polyline; starts at 0.0."""
    totals = [0.0] if points else []
    for start, end in pairwise(points):
        totals.append(totals[-1] + haversine_miles(start, end))
    return totals


@dataclass(frozen=True, slots=True)
class BoundingBox:
    south: float
    west: float
    north: float
    east: float

    def __post_init__(self) -> None:
        if self.south > self.north or self.west > self.east:
            raise ValueError("Bounding box edges are inverted.")

    @classmethod
    def around(cls, points: Iterable[Coordinate]) -> Self:
        points = list(points)
        if not points:
            raise ValueError("Cannot build a bounding box around zero points.")
        lats = [p.lat for p in points]
        lngs = [p.lng for p in points]
        return cls(south=min(lats), west=min(lngs), north=max(lats), east=max(lngs))

    @property
    def center(self) -> Coordinate:
        return Coordinate(lat=(self.south + self.north) / 2, lng=(self.west + self.east) / 2)

    def expanded_by_miles(self, miles: float) -> Self:
        lat_pad = miles / MILES_PER_DEGREE_LATITUDE
        # Degrees of longitude shrink with latitude; size the padding at the widest edge.
        widest_lat = max(abs(self.south), abs(self.north))
        lng_pad = miles / (
            MILES_PER_DEGREE_LATITUDE * max(math.cos(math.radians(widest_lat)), 0.01)
        )
        return type(self)(
            south=max(self.south - lat_pad, -90.0),
            west=max(self.west - lng_pad, -180.0),
            north=min(self.north + lat_pad, 90.0),
            east=min(self.east + lng_pad, 180.0),
        )
