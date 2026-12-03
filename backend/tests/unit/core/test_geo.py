import pytest

from apps.core.geo import (
    BoundingBox,
    Coordinate,
    cumulative_miles,
    haversine_miles,
    interpolate,
)
from apps.core.units import meters_to_miles, miles_to_meters, pounds_to_metric_tons

NEW_YORK = Coordinate(lat=40.7128, lng=-74.0060)
LOS_ANGELES = Coordinate(lat=34.0522, lng=-118.2437)


class TestCoordinate:
    @pytest.mark.parametrize(("lat", "lng"), [(90.01, 0.0), (-90.01, 0.0), (0.0, 180.01)])
    def test_rejects_out_of_range_values(self, lat: float, lng: float) -> None:
        with pytest.raises(ValueError, match="must be within"):
            Coordinate(lat=lat, lng=lng)

    def test_round_trips_geojson_position_order(self) -> None:
        point = Coordinate.from_lng_lat([-104.99, 39.74])

        assert point == Coordinate(lat=39.74, lng=-104.99)
        assert point.to_lng_lat() == (-104.99, 39.74)


class TestDistances:
    def test_haversine_matches_known_great_circle_distance(self) -> None:
        assert haversine_miles(NEW_YORK, LOS_ANGELES) == pytest.approx(2445.6, rel=0.002)

    def test_haversine_is_zero_for_same_point(self) -> None:
        assert haversine_miles(NEW_YORK, NEW_YORK) == 0.0

    def test_cumulative_miles_accumulates_segments(self) -> None:
        a = Coordinate(lat=0.0, lng=0.0)
        b = Coordinate(lat=0.0, lng=1.0)
        c = Coordinate(lat=0.0, lng=2.0)

        totals = cumulative_miles([a, b, c])

        assert totals[0] == 0.0
        assert totals[2] == pytest.approx(2 * totals[1])

    def test_cumulative_miles_of_empty_polyline(self) -> None:
        assert cumulative_miles([]) == []


class TestInterpolate:
    def test_returns_midpoint(self) -> None:
        mid = interpolate(Coordinate(lat=0.0, lng=0.0), Coordinate(lat=10.0, lng=20.0), 0.5)

        assert mid == Coordinate(lat=5.0, lng=10.0)

    @pytest.mark.parametrize("fraction", [-0.1, 1.1])
    def test_rejects_fraction_outside_segment(self, fraction: float) -> None:
        with pytest.raises(ValueError, match="Fraction"):
            interpolate(NEW_YORK, LOS_ANGELES, fraction)


class TestBoundingBox:
    def test_wraps_points(self) -> None:
        box = BoundingBox.around([NEW_YORK, LOS_ANGELES])

        assert box == BoundingBox(south=34.0522, west=-118.2437, north=40.7128, east=-74.0060)
        assert box.center == Coordinate(lat=(34.0522 + 40.7128) / 2, lng=(-118.2437 - 74.0060) / 2)

    def test_rejects_empty_input(self) -> None:
        with pytest.raises(ValueError, match="zero points"):
            BoundingBox.around([])

    def test_rejects_inverted_edges(self) -> None:
        with pytest.raises(ValueError, match="inverted"):
            BoundingBox(south=10.0, west=0.0, north=5.0, east=1.0)

    def test_expansion_pads_every_edge(self) -> None:
        box = BoundingBox(south=40.0, west=-100.0, north=41.0, east=-99.0)

        expanded = box.expanded_by_miles(69.055)

        assert expanded.south == pytest.approx(39.0)
        assert expanded.north == pytest.approx(42.0)
        # A degree of longitude is shorter than a degree of latitude away from the equator.
        assert box.west - expanded.west > 1.0
        assert expanded.east - box.east == pytest.approx(box.west - expanded.west)

    def test_expansion_is_clamped_to_valid_range(self) -> None:
        expanded = BoundingBox(south=-89.5, west=-179.5, north=89.5, east=179.5).expanded_by_miles(
            500
        )

        assert expanded == BoundingBox(south=-90.0, west=-180.0, north=90.0, east=180.0)


class TestUnits:
    def test_mile_meter_round_trip(self) -> None:
        assert meters_to_miles(miles_to_meters(12.5)) == pytest.approx(12.5)
        assert miles_to_meters(1) == 1609.344

    def test_pounds_to_metric_tons(self) -> None:
        assert pounds_to_metric_tons(80_000) == pytest.approx(36.287, abs=0.001)
