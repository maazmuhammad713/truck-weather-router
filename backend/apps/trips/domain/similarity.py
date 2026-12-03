from collections.abc import Sequence

from apps.core.geo import Coordinate, cumulative_miles, haversine_miles, resample

MAX_SAMPLES = 150
MIN_TOLERANCE_MILES = 0.5


def overlap_ratio(route: Sequence[Coordinate], reference: Sequence[Coordinate]) -> float:
    """Share of `route` that runs along `reference` (0.0 = disjoint, 1.0 = fully shared).

    Both lines are resampled to at most `MAX_SAMPLES` points to bound the cost; the matching
    tolerance grows with the reference spacing so a shared road is never missed between samples.
    """
    route_samples, _ = _resampled(route)
    reference_samples, reference_step = _resampled(reference)
    if not route_samples or not reference_samples:
        return 0.0
    tolerance = max(MIN_TOLERANCE_MILES, reference_step * 0.6)
    shared = sum(
        1
        for point in route_samples
        if any(haversine_miles(point, other) <= tolerance for other in reference_samples)
    )
    return shared / len(route_samples)


def _resampled(line: Sequence[Coordinate]) -> tuple[list[Coordinate], float]:
    if len(line) < 2:
        return list(line), 0.0
    length = cumulative_miles(line)[-1]
    step = max(length / MAX_SAMPLES, 0.1)
    return resample(line, step), step
