import pytest

from apps.core.geo import Coordinate
from apps.trips.domain.similarity import overlap_ratio

NORTH = [Coordinate(lat=39.0, lng=-105.0), Coordinate(lat=40.0, lng=-105.0)]
PARALLEL_FAR = [Coordinate(lat=39.0, lng=-104.0), Coordinate(lat=40.0, lng=-104.0)]
# Shares the first half of NORTH, then veers east.
FORKING = [
    Coordinate(lat=39.0, lng=-105.0),
    Coordinate(lat=39.5, lng=-105.0),
    Coordinate(lat=39.5, lng=-104.0),
]


def test_identical_routes_fully_overlap() -> None:
    assert overlap_ratio(NORTH, NORTH) == 1.0


def test_distant_routes_do_not_overlap() -> None:
    assert overlap_ratio(NORTH, PARALLEL_FAR) == 0.0


def test_partial_overlap() -> None:
    assert overlap_ratio(FORKING, NORTH) == pytest.approx(0.4, abs=0.05)


def test_degenerate_lines() -> None:
    assert overlap_ratio([], NORTH) == 0.0
    assert overlap_ratio(NORTH[:1], NORTH) == 1.0
