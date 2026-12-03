from dataclasses import dataclass
from typing import Protocol

from apps.core.geo import Coordinate


@dataclass(frozen=True, slots=True)
class Place:
    label: str
    coordinate: Coordinate


class GeocodingProvider(Protocol):
    def search(self, text: str, *, limit: int) -> list[Place]:
        """Best matches for a complete query, best first."""
        ...

    def autocomplete(self, text: str, *, limit: int) -> list[Place]:
        """Suggestions for a partially typed query, best first."""
        ...
