"""The parts of OpenRouteService responses the adapters rely on."""

from typing import Literal

from apps.core.http.payload import ProviderPayload

Position = tuple[float, float]


class Step(ProviderPayload):
    distance: float
    duration: float
    way_points: tuple[int, int]


class Segment(ProviderPayload):
    steps: tuple[Step, ...] = ()


class Summary(ProviderPayload):
    # Omitted by the service for zero-length routes.
    distance: float = 0.0
    duration: float = 0.0


class RouteProperties(ProviderPayload):
    summary: Summary
    segments: tuple[Segment, ...] = ()


class LineString(ProviderPayload):
    type: Literal["LineString"]
    coordinates: tuple[Position, ...]


class RouteFeature(ProviderPayload):
    geometry: LineString
    properties: RouteProperties


class DirectionsResponse(ProviderPayload):
    features: tuple[RouteFeature, ...]


class Point(ProviderPayload):
    type: Literal["Point"]
    coordinates: Position


class PlaceProperties(ProviderPayload):
    label: str


class PlaceFeature(ProviderPayload):
    geometry: Point
    properties: PlaceProperties


class GeocodeResponse(ProviderPayload):
    features: tuple[PlaceFeature, ...]


class ErrorDetail(ProviderPayload):
    code: int
    message: str = ""


class ErrorResponse(ProviderPayload):
    error: ErrorDetail | str
