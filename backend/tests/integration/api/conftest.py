import pytest

from apps.core.geo import Coordinate
from apps.corridor.services import CorridorForecaster
from apps.integrations.ports.geocoding import Place
from apps.trips.services.route_alternatives import RouteAlternativesFinder
from apps.trips.services.trip_planner import TripPlanner
from tests.fakes import (
    NOW,
    FakeGeocodingProvider,
    FakeRoutingProvider,
    FakeWeatherProvider,
    make_route,
    windy_west_of,
)

DIRECT = make_route((39.0, -105.0), (41.0, -105.0))
EASTERN = make_route((39.0, -105.0), (39.5, -103.5), (41.0, -105.0))


@pytest.fixture
def weather_provider() -> FakeWeatherProvider:
    return FakeWeatherProvider(windy_west_of(-104.5, wind=40))


@pytest.fixture
def routing_provider() -> FakeRoutingProvider:
    return FakeRoutingProvider([DIRECT, EASTERN])


@pytest.fixture(autouse=True)
def fake_services(
    monkeypatch: pytest.MonkeyPatch,
    routing_provider: FakeRoutingProvider,
    weather_provider: FakeWeatherProvider,
) -> None:
    monkeypatch.setattr(
        "apps.trips.dependencies.trip_planner",
        lambda: TripPlanner(
            alternatives=RouteAlternativesFinder(routing_provider),
            weather=weather_provider,
            clock=lambda: NOW,
        ),
    )
    monkeypatch.setattr(
        "apps.corridor.dependencies.corridor_forecaster",
        lambda: CorridorForecaster(weather_provider, clock=lambda: NOW, half_width_miles=15),
    )
    monkeypatch.setattr(
        "apps.integrations.factory.geocoding_provider",
        lambda: FakeGeocodingProvider(
            [Place(label="Denver, CO, USA", coordinate=Coordinate(lat=39.7385, lng=-104.9849))]
        ),
    )
