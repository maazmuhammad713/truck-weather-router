from collections.abc import Sequence
from typing import Any

from apps.core.geo import Coordinate, cumulative_miles, haversine_miles
from apps.core.http.payload import parse_payload
from apps.core.units import meters_to_miles, pounds_to_metric_tons
from apps.integrations.openrouteservice.client import OpenRouteServiceClient
from apps.integrations.openrouteservice.schemas import DirectionsResponse, RouteFeature, Step
from apps.integrations.ports.routing import Route, RouteNotFoundError, RouteRequest

# The hosted API computes alternatives only for routes up to 100 km, and at most three.
MAX_ALTERNATIVES = 3
ALTERNATIVES_MAX_ROUTE_MILES = meters_to_miles(100_000)
# Roads are longer than the straight line between their ends.
TYPICAL_DETOUR_FACTOR = 1.3


class OpenRouteServiceRouting:
    """Truck routing on OpenRouteService's heavy-goods-vehicle profile."""

    def __init__(self, client: OpenRouteServiceClient, *, profile: str = "driving-hgv"):
        self._client = client
        self._profile = profile

    def routes(self, request: RouteRequest) -> list[Route]:
        payload = self._client.post_json(
            f"/v2/directions/{self._profile}/geojson", json=self._request_body(request)
        )
        response = parse_payload(DirectionsResponse, payload, provider=self._client.provider_name)
        if not response.features:
            raise RouteNotFoundError()
        return [_to_route(feature) for feature in response.features]

    def _request_body(self, request: RouteRequest) -> dict[str, Any]:
        options: dict[str, Any] = {"vehicle_type": "hgv"}
        if request.gross_weight_lbs is not None:
            tons = round(pounds_to_metric_tons(request.gross_weight_lbs), 1)
            options["profile_params"] = {"restrictions": {"weight": tons}}

        body: dict[str, Any] = {
            "coordinates": [point.to_lng_lat() for point in request.waypoints],
            # Snap each point to the nearest usable road however far away it is; the default
            # radius is a few hundred metres, which fails for detour points in open country.
            "radiuses": [-1] * len(request.waypoints),
            "instructions": True,
            "geometry_simplify": False,
            "units": "m",
            "options": options,
        }
        if _alternatives_supported(request):
            body["alternative_routes"] = {
                "target_count": min(request.alternatives, MAX_ALTERNATIVES),
                "weight_factor": 1.6,
                "share_factor": 0.6,
            }
        return body


def _alternatives_supported(request: RouteRequest) -> bool:
    if request.alternatives < 2 or request.via:
        return False
    estimated_miles = haversine_miles(request.origin, request.destination) * TYPICAL_DETOUR_FACTOR
    return estimated_miles <= ALTERNATIVES_MAX_ROUTE_MILES


def _to_route(feature: RouteFeature) -> Route:
    geometry = tuple(Coordinate.from_lng_lat(position) for position in feature.geometry.coordinates)
    summary = feature.properties.summary
    steps = [step for segment in feature.properties.segments for step in segment.steps]
    if not steps:
        steps = [
            Step(
                distance=summary.distance,
                duration=summary.duration,
                way_points=(0, len(geometry) - 1),
            )
        ]
    return Route(
        geometry=geometry,
        elapsed_seconds=elapsed_seconds(geometry, steps),
        distance_miles=meters_to_miles(summary.distance),
        duration_seconds=summary.duration,
    )


def elapsed_seconds(geometry: Sequence[Coordinate], steps: Sequence[Step]) -> tuple[float, ...]:
    """Travel time from the start to every geometry point.

    Each step covers a run of points and carries its own duration, so speed changes between
    steps (highway vs. town) are preserved. Within a step, time is spread by distance.
    """
    miles = cumulative_miles(geometry)
    elapsed = [0.0] * len(geometry)
    for step in steps:
        first, last = step.way_points
        if last <= first:
            continue
        start_time = elapsed[first]
        span = miles[last] - miles[first]
        for index in range(first + 1, last + 1):
            if span > 0:
                share = (miles[index] - miles[first]) / span
            else:
                share = (index - first) / (last - first)
            elapsed[index] = start_time + step.duration * share
    return tuple(elapsed)
