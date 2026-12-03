import json
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
import respx

from apps.core.exceptions import ProviderError
from apps.core.geo import Coordinate, haversine_miles
from apps.core.http.client import RetryPolicy
from apps.integrations.openrouteservice.client import OpenRouteServiceClient
from apps.integrations.openrouteservice.geocoding import OpenRouteServiceGeocoding
from apps.integrations.openrouteservice.routing import OpenRouteServiceRouting, elapsed_seconds
from apps.integrations.openrouteservice.schemas import Step
from apps.integrations.ports.geocoding import Place
from apps.integrations.ports.routing import RouteNotFoundError, RouteRequest, TripTooLongError
from tests.fixtures import load_json

BASE_URL = "https://ors.test/openrouteservice"
DIRECTIONS_URL = f"{BASE_URL}/v2/directions/driving-hgv/geojson"
# Place search is a separate service with its own versioned base path.
GEOCODING_BASE_URL = "https://ors.test/pelias/v1"

DOWNTOWN_DENVER = Coordinate(lat=39.74, lng=-104.99)
DENVER_AIRPORT_ROAD = Coordinate(lat=39.80, lng=-104.90)
SALT_LAKE_CITY = Coordinate(lat=40.76, lng=-111.89)


@pytest.fixture
def client() -> Iterator[OpenRouteServiceClient]:
    with OpenRouteServiceClient(
        api_key="secret-key", base_url=BASE_URL, retry_policy=RetryPolicy(max_attempts=1)
    ) as instance:
        yield instance


@pytest.fixture
def geocoding_client() -> Iterator[OpenRouteServiceClient]:
    with OpenRouteServiceClient(
        api_key="secret-key", base_url=GEOCODING_BASE_URL, retry_policy=RetryPolicy(max_attempts=1)
    ) as instance:
        yield instance


@pytest.fixture
def routing(client: OpenRouteServiceClient) -> OpenRouteServiceRouting:
    return OpenRouteServiceRouting(client)


def sent_body(route: respx.Route) -> dict[str, Any]:
    body: dict[str, Any] = json.loads(route.calls.last.request.content)
    return body


class TestRoutingRequest:
    def test_sends_key_coordinates_and_truck_options(
        self, routing: OpenRouteServiceRouting, respx_mock: respx.MockRouter
    ) -> None:
        route = respx_mock.post(DIRECTIONS_URL).respond(
            json=load_json("openrouteservice/directions_two_routes.json")
        )

        routing.routes(
            RouteRequest(
                origin=DOWNTOWN_DENVER, destination=DENVER_AIRPORT_ROAD, gross_weight_lbs=80_000
            )
        )

        request = route.calls.last.request
        assert request.headers["Authorization"] == "secret-key"
        assert "application/geo+json" in request.headers["Accept"]
        body = sent_body(route)
        assert body["coordinates"] == [[-104.99, 39.74], [-104.9, 39.8]]
        assert body["options"] == {
            "vehicle_type": "hgv",
            "profile_params": {"restrictions": {"weight": 36.3}},
        }
        assert "alternative_routes" not in body

    def test_requests_alternatives_for_short_trips(
        self, routing: OpenRouteServiceRouting, respx_mock: respx.MockRouter
    ) -> None:
        route = respx_mock.post(DIRECTIONS_URL).respond(
            json=load_json("openrouteservice/directions_two_routes.json")
        )

        routing.routes(
            RouteRequest(origin=DOWNTOWN_DENVER, destination=DENVER_AIRPORT_ROAD, alternatives=5)
        )

        assert sent_body(route)["alternative_routes"]["target_count"] == 3

    @pytest.mark.parametrize(
        "request_",
        [
            RouteRequest(origin=DOWNTOWN_DENVER, destination=SALT_LAKE_CITY, alternatives=3),
            RouteRequest(
                origin=DOWNTOWN_DENVER,
                destination=DENVER_AIRPORT_ROAD,
                via=(Coordinate(lat=39.76, lng=-104.95),),
                alternatives=3,
            ),
        ],
        ids=["beyond-alternatives-distance-limit", "with-via-points"],
    )
    def test_skips_alternatives_the_service_cannot_compute(
        self,
        routing: OpenRouteServiceRouting,
        respx_mock: respx.MockRouter,
        request_: RouteRequest,
    ) -> None:
        route = respx_mock.post(DIRECTIONS_URL).respond(
            json=load_json("openrouteservice/directions_two_routes.json")
        )

        routing.routes(request_)

        body = sent_body(route)
        assert "alternative_routes" not in body
        assert len(body["coordinates"]) == len(request_.waypoints)


class TestRoutingResponse:
    def test_parses_every_route(
        self, routing: OpenRouteServiceRouting, respx_mock: respx.MockRouter
    ) -> None:
        respx_mock.post(DIRECTIONS_URL).respond(
            json=load_json("openrouteservice/directions_two_routes.json")
        )

        first, second = routing.routes(
            RouteRequest(origin=DOWNTOWN_DENVER, destination=DENVER_AIRPORT_ROAD, alternatives=2)
        )

        assert first.geometry[0] == DOWNTOWN_DENVER
        assert first.geometry[-1] == DENVER_AIRPORT_ROAD
        assert first.distance_miles == pytest.approx(6.027, abs=0.001)
        assert first.duration_seconds == 540.0
        assert first.elapsed_seconds[-1] == pytest.approx(540.0)
        assert second.duration_seconds == 660.0
        assert len(second.elapsed_seconds) == len(second.geometry) == 3

    def test_keeps_step_speeds_when_spreading_time(
        self, routing: OpenRouteServiceRouting, respx_mock: respx.MockRouter
    ) -> None:
        respx_mock.post(DIRECTIONS_URL).respond(
            json=load_json("openrouteservice/directions_two_routes.json")
        )

        route = routing.routes(
            RouteRequest(origin=DOWNTOWN_DENVER, destination=DENVER_AIRPORT_ROAD)
        )[0]

        # The first step (points 0-2) takes 360 s; the second (points 2-3) takes 180 s.
        assert route.elapsed_seconds[2] == pytest.approx(360.0)
        assert route.elapsed_seconds[3] == pytest.approx(540.0)

    @pytest.mark.parametrize(
        ("status", "body", "error_type", "message"),
        [
            (
                404,
                {"error": {"code": 2009, "message": "Route could not be found"}},
                RouteNotFoundError,
                "No truck route",
            ),
            (
                404,
                {"error": {"code": 2010, "message": "Could not find routable point"}},
                RouteNotFoundError,
                "too far from a road",
            ),
            (
                400,
                {"error": {"code": 2004, "message": "Request parameters exceed limits"}},
                TripTooLongError,
                "longer than",
            ),
            (
                403,
                {"error": "Access to this API has been disallowed"},
                ProviderError,
                "not configured",
            ),
            (
                400,
                {"error": {"code": 2003, "message": "Invalid parameter value"}},
                ProviderError,
                "HTTP 400",
            ),
            (400, "<html>bad gateway</html>", ProviderError, "HTTP 400"),
        ],
        ids=[
            "no-route",
            "point-not-routable",
            "limit-exceeded",
            "bad-key",
            "other-code",
            "non-json",
        ],
    )
    def test_maps_service_errors(
        self,
        routing: OpenRouteServiceRouting,
        respx_mock: respx.MockRouter,
        status: int,
        body: Any,
        error_type: type[Exception],
        message: str,
    ) -> None:
        response = (
            httpx.Response(status, json=body)
            if isinstance(body, dict)
            else httpx.Response(status, text=body)
        )
        respx_mock.post(DIRECTIONS_URL).mock(return_value=response)

        with pytest.raises(error_type, match=message) as raised:
            routing.routes(RouteRequest(origin=DOWNTOWN_DENVER, destination=SALT_LAKE_CITY))

        assert type(raised.value) is error_type

    def test_empty_collection_means_no_route(
        self, routing: OpenRouteServiceRouting, respx_mock: respx.MockRouter
    ) -> None:
        respx_mock.post(DIRECTIONS_URL).respond(json={"type": "FeatureCollection", "features": []})

        with pytest.raises(RouteNotFoundError):
            routing.routes(RouteRequest(origin=DOWNTOWN_DENVER, destination=SALT_LAKE_CITY))

    def test_unexpected_payload_is_a_provider_error(
        self, routing: OpenRouteServiceRouting, respx_mock: respx.MockRouter
    ) -> None:
        respx_mock.post(DIRECTIONS_URL).respond(json={"features": [{"geometry": None}]})

        with pytest.raises(ProviderError, match="unexpected format"):
            routing.routes(RouteRequest(origin=DOWNTOWN_DENVER, destination=SALT_LAKE_CITY))

    def test_falls_back_to_summary_when_steps_are_missing(
        self, routing: OpenRouteServiceRouting, respx_mock: respx.MockRouter
    ) -> None:
        payload = load_json("openrouteservice/directions_two_routes.json")
        payload["features"] = payload["features"][:1]
        payload["features"][0]["properties"]["segments"] = []
        respx_mock.post(DIRECTIONS_URL).respond(json=payload)

        (route,) = routing.routes(RouteRequest(origin=DOWNTOWN_DENVER, destination=SALT_LAKE_CITY))

        assert route.elapsed_seconds[0] == 0.0
        assert route.elapsed_seconds[-1] == pytest.approx(540.0)


class TestElapsedSeconds:
    def test_spreads_step_duration_by_distance(self) -> None:
        a = Coordinate(lat=0.0, lng=0.0)
        b = Coordinate(lat=0.0, lng=0.1)
        c = Coordinate(lat=0.0, lng=0.3)

        elapsed = elapsed_seconds([a, b, c], [Step(distance=0, duration=90, way_points=(0, 2))])

        expected_b = 90 * haversine_miles(a, b) / haversine_miles(a, c)
        assert elapsed == pytest.approx((0.0, expected_b, 90.0))

    def test_spreads_evenly_when_points_coincide(self) -> None:
        same = Coordinate(lat=1.0, lng=1.0)

        elapsed = elapsed_seconds(
            [same, same, same], [Step(distance=0, duration=10, way_points=(0, 2))]
        )

        assert elapsed == (0.0, 5.0, 10.0)


class TestGeocoding:
    def test_search_limits_countries_and_parses_places(
        self, geocoding_client: OpenRouteServiceClient, respx_mock: respx.MockRouter
    ) -> None:
        route = respx_mock.get(f"{GEOCODING_BASE_URL}/search").respond(
            json=load_json("openrouteservice/geocode_search.json")
        )
        geocoding = OpenRouteServiceGeocoding(geocoding_client, countries=["US", "CA"])

        places = geocoding.search("Denver", limit=2)

        assert places == [
            Place(label="Denver, CO, USA", coordinate=Coordinate(lat=39.738453, lng=-104.984853)),
            Place(label="Denver, PA, USA", coordinate=Coordinate(lat=40.233157, lng=-76.140823)),
        ]
        params = route.calls.last.request.url.params
        assert params["text"] == "Denver"
        assert params["size"] == "2"
        assert params["boundary.country"] == "US,CA"

    def test_autocomplete_without_country_filter(
        self, geocoding_client: OpenRouteServiceClient, respx_mock: respx.MockRouter
    ) -> None:
        route = respx_mock.get(f"{GEOCODING_BASE_URL}/autocomplete").respond(
            json={"type": "FeatureCollection", "features": []}
        )

        assert OpenRouteServiceGeocoding(geocoding_client).autocomplete("Den", limit=5) == []
        assert "boundary.country" not in route.calls.last.request.url.params
