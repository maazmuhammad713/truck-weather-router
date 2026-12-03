from datetime import UTC, datetime, timedelta, timezone
from itertools import pairwise

import pytest

from apps.core.geo import (
    Coordinate,
    destination_point,
    haversine_miles,
    initial_bearing_degrees,
    locate_along,
    resample,
)
from apps.core.timeutils import ceil_hour, floor_hour

START = Coordinate(lat=39.0, lng=-105.0)
NORTH = Coordinate(lat=40.0, lng=-105.0)


class TestLocateAlong:
    def test_finds_segment_and_fraction(self) -> None:
        assert locate_along([0.0, 10.0, 30.0], 20.0) == (1, 0.5)

    @pytest.mark.parametrize(("mark", "expected"), [(-5.0, (0, 0.0)), (99.0, (1, 1.0))])
    def test_clamps_marks_outside_the_line(self, mark: float, expected: tuple[int, float]) -> None:
        assert locate_along([0.0, 10.0, 30.0], mark) == expected

    def test_zero_length_segment(self) -> None:
        assert locate_along([0.0, 0.0], 0.0) == (0, 0.0)

    def test_requires_two_points(self) -> None:
        with pytest.raises(ValueError, match="two points"):
            locate_along([0.0], 0.0)


class TestResample:
    def test_spaces_points_evenly_and_keeps_both_ends(self) -> None:
        samples = resample([START, NORTH], 20.0)

        assert samples[0] == START
        assert samples[-1] == NORTH
        gaps = [haversine_miles(a, b) for a, b in pairwise(samples)]
        assert all(gap == pytest.approx(20.0) for gap in gaps[:-1])
        assert gaps[-1] <= 20.0

    def test_short_input_is_returned_unchanged(self) -> None:
        assert resample([START], 5.0) == [START]

    def test_rejects_non_positive_step(self) -> None:
        with pytest.raises(ValueError, match="positive"):
            resample([START, NORTH], 0)


class TestBearingAndDestination:
    @pytest.mark.parametrize(
        ("target", "expected"),
        [
            (NORTH, 0.0),
            (Coordinate(lat=38.0, lng=-105.0), 180.0),
            (Coordinate(lat=39.0, lng=-104.0), 89.7),
        ],
    )
    def test_initial_bearing(self, target: Coordinate, expected: float) -> None:
        assert initial_bearing_degrees(START, target) == pytest.approx(expected, abs=0.1)

    @pytest.mark.parametrize("bearing", [0.0, 90.0, 225.0])
    def test_destination_point_round_trips(self, bearing: float) -> None:
        reached = destination_point(START, bearing, 50.0)

        assert haversine_miles(START, reached) == pytest.approx(50.0, rel=1e-6)
        assert initial_bearing_degrees(START, reached) == pytest.approx(bearing, abs=0.01)

    def test_destination_point_wraps_longitude(self) -> None:
        reached = destination_point(Coordinate(lat=0.0, lng=179.9), 90.0, 20.0)

        assert reached.lng < -179.0


class TestHourRounding:
    def test_floor_and_ceil(self) -> None:
        moment = datetime(2026, 12, 3, 10, 25, tzinfo=UTC)

        assert floor_hour(moment) == datetime(2026, 12, 3, 10, tzinfo=UTC)
        assert ceil_hour(moment) == datetime(2026, 12, 3, 11, tzinfo=UTC)

    def test_whole_hours_are_unchanged(self) -> None:
        moment = datetime(2026, 12, 3, 10, tzinfo=UTC)

        assert floor_hour(moment) == ceil_hour(moment) == moment

    def test_converts_to_utc(self) -> None:
        mountain = timezone(timedelta(hours=-7))

        assert floor_hour(datetime(2026, 12, 3, 3, 30, tzinfo=mountain)) == datetime(
            2026, 12, 3, 10, tzinfo=UTC
        )
