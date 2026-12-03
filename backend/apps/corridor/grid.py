"""Grid cells covering the corridor around one or more routes.

Cell centres sit on a fixed global lattice (multiples of the step in degrees), so different
requests for nearby routes produce identical points and share cached forecasts. The finest
step that keeps the cell count under the limit is chosen, which gives short trips a detailed
map and long trips a coarser one at similar cost.
"""

import math
from collections.abc import Sequence

from apps.core.geo import (
    MILES_PER_DEGREE_LATITUDE,
    Coordinate,
    cumulative_miles,
    haversine_miles,
    resample,
)

GRID_STEPS_DEGREES = (0.1, 0.2, 0.25, 0.5, 1.0)


def corridor_cells(
    paths: Sequence[Sequence[Coordinate]], *, half_width_miles: float, max_cells: int
) -> tuple[float, list[Coordinate]]:
    """Return `(step_degrees, cell_centres)` for the band within `half_width_miles` of the paths."""
    if not paths or any(len(path) < 2 for path in paths):
        raise ValueError("Each path needs at least two points.")

    length = sum(cumulative_miles(path)[-1] for path in paths)
    mean_lat = sum(point.lat for path in paths for point in path) / sum(map(len, paths))
    corridor_area = max(length, 1.0) * 2 * half_width_miles

    cells: list[Coordinate] = []
    for step in GRID_STEPS_DEGREES:
        if (
            corridor_area / _cell_area(step, mean_lat) > max_cells
            and step != GRID_STEPS_DEGREES[-1]
        ):
            continue
        cells = _cells(paths, step, half_width_miles)
        if len(cells) <= max_cells:
            return step, cells
    return GRID_STEPS_DEGREES[-1], cells[:max_cells]


def _cell_area(step: float, latitude: float) -> float:
    side = step * MILES_PER_DEGREE_LATITUDE
    return side * side * max(math.cos(math.radians(latitude)), 0.1)


def _cells(
    paths: Sequence[Sequence[Coordinate]], step: float, half_width_miles: float
) -> list[Coordinate]:
    sample_spacing = step * MILES_PER_DEGREE_LATITUDE / 2
    lat_reach = half_width_miles / MILES_PER_DEGREE_LATITUDE
    found: set[tuple[int, int]] = set()

    for path in paths:
        for sample in resample(path, sample_spacing):
            lng_reach = lat_reach / max(math.cos(math.radians(sample.lat)), 0.1)
            for row in range(
                math.floor((sample.lat - lat_reach) / step),
                math.ceil((sample.lat + lat_reach) / step) + 1,
            ):
                for col in range(
                    math.floor((sample.lng - lng_reach) / step),
                    math.ceil((sample.lng + lng_reach) / step) + 1,
                ):
                    if (row, col) in found:
                        continue
                    centre = _centre(row, col, step)
                    if centre and haversine_miles(sample, centre) <= half_width_miles:
                        found.add((row, col))

    return [cell for row, col in sorted(found) if (cell := _centre(row, col, step))]


def _centre(row: int, col: int, step: float) -> Coordinate | None:
    lat, lng = round(row * step, 4), round(col * step, 4)
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return None
    return Coordinate(lat=lat, lng=lng)
