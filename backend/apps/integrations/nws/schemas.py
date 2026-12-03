"""The parts of api.weather.gov responses the adapter relies on."""

from apps.core.http.payload import ProviderPayload


class PointProperties(ProviderPayload):
    gridId: str  # noqa: N815 - field names follow the provider's payload.
    gridX: int  # noqa: N815
    gridY: int  # noqa: N815


class PointResponse(ProviderPayload):
    properties: PointProperties


class LayerValue(ProviderPayload):
    # An ISO 8601 interval such as "2026-12-03T08:00:00+00:00/PT3H".
    validTime: str  # noqa: N815
    value: float | None


class Layer(ProviderPayload):
    uom: str
    values: tuple[LayerValue, ...]


class GridProperties(ProviderPayload):
    windSpeed: Layer  # noqa: N815
    windGust: Layer | None = None  # noqa: N815
    quantitativePrecipitation: Layer  # noqa: N815
    snowfallAmount: Layer  # noqa: N815


class GridResponse(ProviderPayload):
    properties: GridProperties
