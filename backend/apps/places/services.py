from apps.integrations.ports.geocoding import GeocodingProvider, Place

MIN_QUERY_LENGTH = 2


def suggest_places(geocoding: GeocodingProvider, *, query: str, limit: int) -> list[Place]:
    """Place suggestions for a partially typed query. Very short queries match too broadly to
    be useful and would spend provider quota, so they return nothing."""
    text = " ".join(query.split())
    if len(text) < MIN_QUERY_LENGTH:
        return []
    return geocoding.autocomplete(text, limit=limit)
