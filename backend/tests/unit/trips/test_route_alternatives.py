import pytest

from apps.core.geo import Coordinate, haversine_miles
from apps.integrations.ports.routing import Route
from apps.trips.services.route_alternatives import (
    AlternativesPolicy,
    RouteAlternativesFinder,
    detour_via_point,
)
from tests.fakes import FakeRoutingProvider, make_route

ORIGIN = Coordinate(lat=39.0, lng=-105.0)
DESTINATION = Coordinate(lat=41.0, lng=-105.0)

DIRECT = make_route((39.0, -105.0), (41.0, -105.0))
WEST = make_route((39.0, -105.0), (40.0, -106.0), (41.0, -105.0))
EAST = make_route((39.0, -105.0), (40.0, -104.0), (41.0, -105.0))


def through(via: Coordinate) -> Route:
    return make_route((39.0, -105.0), (via.lat, via.lng), (41.0, -105.0))


def find(routing: FakeRoutingProvider, **policy: float) -> list[Route]:
    finder = RouteAlternativesFinder(routing, AlternativesPolicy(**policy))  # type: ignore[arg-type]
    return finder.find(ORIGIN, DESTINATION, gross_weight_lbs=75_000)


def test_uses_provider_alternatives_when_enough() -> None:
    routing = FakeRoutingProvider([DIRECT, WEST, EAST])

    routes = find(routing)

    assert routes == [DIRECT, WEST, EAST]
    assert len(routing.requests) == 1
    assert routing.requests[0].alternatives == 3
    assert routing.requests[0].gross_weight_lbs == 75_000


def test_fills_the_gap_with_detours_on_both_sides() -> None:
    routing = FakeRoutingProvider([DIRECT], via_route=through)

    routes = find(routing)

    assert len(routes) == 3
    assert routes[0] == DIRECT
    via_points = [request.via[0] for request in routing.requests[1:]]
    assert len(via_points) == 2
    assert (
        via_points[0].lng > ORIGIN.lng > via_points[1].lng
    )  # east, then west of a northbound trip


def test_returns_routes_fastest_first() -> None:
    routing = FakeRoutingProvider([WEST, DIRECT, EAST])

    assert find(routing) == [DIRECT, WEST, EAST]


def test_rejects_detours_that_repeat_an_accepted_route() -> None:
    routing = FakeRoutingProvider([DIRECT], via_route=lambda _: DIRECT)

    assert find(routing) == [DIRECT]


def test_rejects_detours_far_slower_than_the_fastest_route() -> None:
    routing = FakeRoutingProvider([DIRECT], via_route=through)

    routes = find(routing, max_duration_ratio=1.01, fallback_max_duration_ratio=1.01)

    assert routes == [DIRECT]


def test_slower_detours_make_up_the_numbers_as_a_last_resort() -> None:
    # Every detour is over 1% slower, so none passes on its own merits...
    routing = FakeRoutingProvider([DIRECT], via_route=through)

    routes = find(routing, max_duration_ratio=1.01)

    # ...but within the looser fallback limit they still give the driver three options.
    assert len(routes) == 3
    assert routes[0] == DIRECT


def test_last_resort_routes_are_the_most_distinct_misses() -> None:
    # A strict overlap limit rejects every detour; the fill takes the one least like DIRECT.
    routing = FakeRoutingProvider([DIRECT], via_route=through)

    routes = find(routing, max_overlap=0.01, target_count=2)

    widest_detour = through(detour_via_point(ORIGIN, DESTINATION, 0.3))
    assert routes == [DIRECT, widest_detour]


def test_tries_wider_detours_when_closer_ones_fail() -> None:
    routing = FakeRoutingProvider([DIRECT], via_route=through)
    finder = RouteAlternativesFinder(
        routing, AlternativesPolicy(detour_tiers=((0.0,), (0.3, -0.3)))
    )

    routes = finder.find(ORIGIN, DESTINATION, gross_weight_lbs=None)

    # The 0.0 detour duplicates the direct route, so the second tier supplies both alternatives.
    assert len(routes) == 3
    assert len(routing.requests) == 4


def test_skips_detours_the_provider_cannot_route() -> None:
    routing = FakeRoutingProvider([DIRECT])

    assert find(routing) == [DIRECT]
    assert len(routing.requests) == 5


@pytest.mark.parametrize("share", [0.15, -0.3])
def test_detour_via_point_sits_beside_the_midpoint(share: float) -> None:
    via = detour_via_point(ORIGIN, DESTINATION, share)

    assert via.lat == pytest.approx(40.0, abs=0.01)
    expected_offset = abs(share) * haversine_miles(ORIGIN, DESTINATION)
    assert haversine_miles(Coordinate(lat=40.0, lng=-105.0), via) == pytest.approx(
        expected_offset, rel=0.01
    )
    assert (via.lng > -105.0) == (share > 0)
