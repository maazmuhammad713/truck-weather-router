from collections.abc import Sequence
from typing import Any

from apps.core.geo import Coordinate
from apps.core.http.payload import parse_payload
from apps.integrations.openrouteservice.client import OpenRouteServiceClient
from apps.integrations.openrouteservice.schemas import GeocodeResponse
from apps.integrations.ports.geocoding import Place


class OpenRouteServiceGeocoding:
    """Place search backed by the OpenRouteService geocoder."""

    def __init__(self, client: OpenRouteServiceClient, *, countries: Sequence[str] = ()):
        self._client = client
        self._countries = tuple(countries)

    def search(self, text: str, *, limit: int) -> list[Place]:
        return self._query("/geocode/search", text, limit)

    def autocomplete(self, text: str, *, limit: int) -> list[Place]:
        return self._query("/geocode/autocomplete", text, limit)

    def _query(self, path: str, text: str, limit: int) -> list[Place]:
        params: dict[str, Any] = {"text": text, "size": limit}
        if self._countries:
            params["boundary.country"] = ",".join(self._countries)
        payload = self._client.get_json(path, params=params)
        response = parse_payload(GeocodeResponse, payload, provider=self._client.provider_name)
        return [
            Place(
                label=feature.properties.label,
                coordinate=Coordinate.from_lng_lat(feature.geometry.coordinates),
            )
            for feature in response.features
        ]
