"""Geographic value types and great-circle helpers.

Bounding boxes assume the area does not cross the antimeridian, which holds for road trips
on a single continent.
"""

import math
from bisect import bisect_right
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


def locate_along(cumulative: Sequence[float], mark: float) -> tuple[int, float]:
    """Find the segment containing distance `mark` along a polyline.

    `cumulative` is the output of `cumulative_miles`. Returns `(index, fraction)` such that
    the position is `fraction` of the way from point `index` to point `index + 1`. Marks
    outside the polyline are clamped to its ends.
    """
    if len(cumulative) < 2:
        raise ValueError("A polyline needs at least two points.")
    last_segment = len(cumulative) - 2
    index = min(max(bisect_right(cumulative, mark) - 1, 0), last_segment)
    start, end = cumulative[index], cumulative[index + 1]
    if end <= start:
        return index, 0.0
    return index, min(max((mark - start) / (end - start), 0.0), 1.0)


def resample(points: Sequence[Coordinate], step_miles: float) -> list[Coordinate]:
    """Points spaced `step_miles` apart along the polyline, always including both ends."""
    if step_miles <= 0:
        raise ValueError("Resampling step must be positive.")
    if len(points) < 2:
        return list(points)
    cumulative = cumulative_miles(points)
    total = cumulative[-1]
    marks = [step_miles * n for n in range(math.ceil(total / step_miles))] + [total]
    samples = []
    for mark in marks:
        index, fraction = locate_along(cumulative, mark)
        samples.append(interpolate(points[index], points[index + 1], fraction))
    return samples


def initial_bearing_degrees(a: Coordinate, b: Coordinate) -> float:
    """Compass bearing (0 = north, clockwise) of the great circle from `a` towards `b`."""
    lat1, lat2 = math.radians(a.lat), math.radians(b.lat)
    d_lng = math.radians(b.lng - a.lng)
    x = math.sin(d_lng) * math.cos(lat2)
    y = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(d_lng)
    return math.degrees(math.atan2(x, y)) % 360


def destination_point(origin: Coordinate, bearing_degrees: float, miles: float) -> Coordinate:
    """The point reached by travelling `miles` from `origin` along `bearing_degrees`."""
    angular = miles / EARTH_RADIUS_MILES
    bearing = math.radians(bearing_degrees)
    lat1, lng1 = math.radians(origin.lat), math.radians(origin.lng)
    lat2 = math.asin(
        math.sin(lat1) * math.cos(angular) + math.cos(lat1) * math.sin(angular) * math.cos(bearing)
    )
    lng2 = lng1 + math.atan2(
        math.sin(bearing) * math.sin(angular) * math.cos(lat1),
        math.cos(angular) - math.sin(lat1) * math.sin(lat2),
    )
    return Coordinate(lat=math.degrees(lat2), lng=(math.degrees(lng2) + 540) % 360 - 180)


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
