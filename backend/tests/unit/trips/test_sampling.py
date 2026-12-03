from dataclasses import replace

import pytest

from apps.core.geo import haversine_miles
from apps.trips.domain.sampling import checkpoint_interval_for, sample_route
from tests.fakes import make_route

# Due north along a meridian: about 138 miles, driven at 60 mph.
NORTHBOUND = make_route((39.0, -105.0), (40.0, -105.0), (41.0, -105.0))


def test_places_checkpoints_at_each_interval_and_at_both_ends() -> None:
    points = sample_route(NORTHBOUND, 25)

    assert [round(p.mile) for p in points] == [0, 25, 50, 75, 100, 125, 138]
    assert points[0].coordinate == NORTHBOUND.geometry[0]
    assert points[-1].coordinate == NORTHBOUND.geometry[-1]


def test_covered_miles_add_up_to_route_length() -> None:
    for interval in (10, 25, 50):
        points = sample_route(NORTHBOUND, interval)

        assert sum(p.covered_miles for p in points) == pytest.approx(NORTHBOUND.distance_miles)


def test_each_checkpoint_covers_half_of_each_neighbouring_gap() -> None:
    points = sample_route(NORTHBOUND, 50)

    assert [round(p.covered_miles, 1) for p in points] == [25.0, 50.0, 44.1, 19.1]


def test_interpolates_position_and_travel_time() -> None:
    point = sample_route(NORTHBOUND, 25)[1]

    assert haversine_miles(NORTHBOUND.geometry[0], point.coordinate) == pytest.approx(25.0)
    assert point.elapsed_seconds == pytest.approx(25 / 60 * 3600)


def test_merges_a_very_short_final_interval() -> None:
    # 138 mi at 45 mi spacing leaves a 3 mi tail, which is folded into the last interval.
    points = sample_route(NORTHBOUND, 45)

    assert [round(p.mile) for p in points] == [0, 45, 90, 138]


def test_scales_markers_to_the_reported_route_length() -> None:
    reported_longer = replace(NORTHBOUND, distance_miles=NORTHBOUND.distance_miles * 1.1)

    points = sample_route(reported_longer, 25)

    assert points[-1].mile == pytest.approx(reported_longer.distance_miles)
    assert points[1].mile == pytest.approx(25.0)
    assert sum(p.covered_miles for p in points) == pytest.approx(reported_longer.distance_miles)


def test_zero_length_route_has_start_and_end_only() -> None:
    stationary = make_route((39.0, -105.0), (39.0, -105.0))

    points = sample_route(stationary, 25)

    assert [p.mile for p in points] == [0.0, 0.0]


def test_rejects_non_positive_interval() -> None:
    with pytest.raises(ValueError, match="positive"):
        sample_route(NORTHBOUND, 0)


@pytest.mark.parametrize(
    ("route_miles", "requested", "expected"),
    [
        (138, 10, 10),  # 15 checkpoints fit
        (600, 10, 25),  # 61 at 10 mi is too many; 25 at 25 mi fit
        (1_500, 25, 50),
        (2_500, 50, 50),  # exactly 51 checkpoints
        (3_000, 10, 60),  # past the widest standard spacing
    ],
)
def test_widens_the_spacing_to_stay_within_the_checkpoint_budget(
    route_miles: float, requested: int, expected: int
) -> None:
    assert checkpoint_interval_for(route_miles, requested, max_checkpoints=51) == expected
