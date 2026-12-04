from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime, timedelta
from typing import Any

import pytest

from apps.core.exceptions import InvalidInputError
from apps.core.geo import Coordinate
from apps.integrations.ports.routing import Route
from apps.integrations.ports.weather import (
    HourlyWeather,
    LocationForecast,
    WeatherUnavailableError,
)
from apps.risk.levels import RiskLevel
from apps.trips.services.route_alternatives import RouteAlternativesFinder
from apps.trips.services.trip_planner import TripPlanner
from apps.trips.services.types import PlanningPolicy, TripRequest
from tests.fakes import (
    NOW,
    FakeRoutingProvider,
    FakeWeatherProvider,
    calm,
    make_route,
    weather,
    windy_west_of,
)

# A northbound trip with a fast direct route and a slower route that swings east of it.
DIRECT = make_route((39.0, -105.0), (41.0, -105.0))
EASTERN = make_route((39.0, -105.0), (39.5, -103.5), (41.0, -105.0))

REQUEST = TripRequest(
    origin=Coordinate(lat=39.0, lng=-105.0),
    destination=Coordinate(lat=41.0, lng=-105.0),
    departure_at=NOW + timedelta(hours=1),
    load_lbs=45_000,
    checkpoint_interval_miles=25,
)


def build_planner(
    weather_provider: FakeWeatherProvider | None = None,
    routes: tuple[Route, ...] = (DIRECT, EASTERN),
    policy: PlanningPolicy | None = None,
) -> tuple[TripPlanner, FakeRoutingProvider, FakeWeatherProvider]:
    routing = FakeRoutingProvider(routes)
    weather_provider = weather_provider or FakeWeatherProvider()
    trip_planner = TripPlanner(
        alternatives=RouteAlternativesFinder(routing),
        weather=weather_provider,
        clock=lambda: NOW,
        policy=policy,
    )
    return trip_planner, routing, weather_provider


def test_plans_and_ranks_every_route() -> None:
    trip_planner, routing, weather_provider = build_planner()

    plan = trip_planner.plan(REQUEST)

    assert [option.id for option in plan.routes] == ["A", "B"]
    assert plan.recommendation.route_id == "A"
    assert "quicker" in plan.recommendation.reason
    assert routing.requests[0].gross_weight_lbs == 45_000 + 35_000
    # One weather request covers the checkpoints of every route.
    assert len(weather_provider.calls) == 1
    assert weather_provider.calls[0][0] == sum(len(o.checkpoints) for o in plan.routes)


def test_prefers_slower_route_that_avoids_dangerous_wind() -> None:
    # 40 mph along the direct corridor is High, raised to Severe for a 45,000 lb load.
    trip_planner, _, _ = build_planner(FakeWeatherProvider(windy_west_of(-104.5, wind=40)))

    plan = trip_planner.plan(REQUEST)
    direct, eastern = sorted(plan.routes, key=lambda option: option.route.duration_seconds)

    assert direct.score.miles_at(RiskLevel.SEVERE) > eastern.score.miles_at(RiskLevel.SEVERE)
    assert plan.recommendation.route_id == eastern.id
    assert "Severe" in plan.recommendation.reason


def test_checkpoints_use_the_weather_at_their_arrival_time() -> None:
    storm_hour = REQUEST.departure_at + timedelta(hours=1)

    def storm_for_one_hour(point: Coordinate, at: datetime) -> HourlyWeather:
        return weather(at, wind=60) if at == storm_hour else calm(point, at)

    trip_planner, _, _ = build_planner(FakeWeatherProvider(storm_for_one_hour), routes=(DIRECT,))

    checkpoints = trip_planner.plan(REQUEST).routes[0].checkpoints

    for checkpoint in checkpoints:
        in_storm = abs(checkpoint.eta - storm_hour) <= timedelta(minutes=30)
        assert checkpoint.level is (RiskLevel.NO_TRAVEL if in_storm else RiskLevel.LOW)
    assert any(c.level is RiskLevel.NO_TRAVEL for c in checkpoints)


def test_etas_follow_route_travel_time() -> None:
    trip_planner, _, _ = build_planner(routes=(DIRECT,))

    checkpoints = trip_planner.plan(REQUEST).routes[0].checkpoints

    assert checkpoints[0].eta == REQUEST.departure_at
    assert checkpoints[-1].eta == REQUEST.departure_at + timedelta(seconds=DIRECT.duration_seconds)


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"departure_at": NOW - timedelta(hours=2)}, "in the past"),
        ({"departure_at": NOW + timedelta(days=17)}, "up to 16 days ahead"),
        ({"destination": Coordinate(lat=39.001, lng=-105.0)}, "same place"),
        ({"departure_at": NOW + timedelta(days=16, minutes=-30)}, "beyond the available"),
    ],
    ids=["past", "beyond-horizon", "same-place", "arrives-beyond-horizon"],
)
def test_rejects_requests_it_cannot_plan(changes: dict[str, Any], message: str) -> None:
    trip_planner, _, _ = build_planner()

    with pytest.raises(InvalidInputError, match=message):
        trip_planner.plan(replace(REQUEST, **changes))


def test_accepts_a_departure_moments_ago() -> None:
    trip_planner, _, _ = build_planner()

    plan = trip_planner.plan(replace(REQUEST, departure_at=NOW - timedelta(minutes=20)))

    assert plan.routes


class ForecastsSouthOf(FakeWeatherProvider):
    """Has no forecast for points north of `latitude`."""

    def __init__(self, latitude: float):
        super().__init__()
        self._latitude = latitude

    def hourly_forecasts(
        self, points: Sequence[Coordinate], *, start: datetime, end: datetime
    ) -> list[LocationForecast]:
        return [
            forecast if forecast.coordinate.lat <= self._latitude else replace(forecast, hours=())
            for forecast in super().hourly_forecasts(points, start=start, end=end)
        ]


def test_marks_checkpoints_without_forecast_as_unrated() -> None:
    trip_planner, _, _ = build_planner(ForecastsSouthOf(40.0), routes=(DIRECT,))

    plan = trip_planner.plan(REQUEST)

    option = plan.routes[0]
    unrated = [c for c in option.checkpoints if c.risk is None]
    assert unrated
    assert all(c.weather is None and c.point.coordinate.lat > 40.0 for c in unrated)
    assert option.score.unrated_miles == pytest.approx(sum(c.point.covered_miles for c in unrated))
    assert any("unavailable" in advisory for advisory in plan.recommendation.advisories)


def test_refuses_to_recommend_without_any_weather() -> None:
    trip_planner, _, _ = build_planner(FakeWeatherProvider(available=False))

    with pytest.raises(WeatherUnavailableError):
        trip_planner.plan(REQUEST)


def test_spreads_checkpoints_out_on_very_long_trips() -> None:
    # The direct route is about 138 mi: 15 checkpoints at 10 mi, 7 at 25 mi.
    trip_planner, _, _ = build_planner(
        routes=(DIRECT,), policy=PlanningPolicy(max_checkpoints_per_route=8)
    )

    plan = trip_planner.plan(replace(REQUEST, checkpoint_interval_miles=10))

    assert plan.checkpoint_interval_miles == 25
    assert len(plan.routes[0].checkpoints) <= 8
    assert plan.recommendation.advisories[-1].startswith(
        "Checked the weather every 25 mi instead of every 10 mi"
    )


def test_policy_needs_room_for_both_ends() -> None:
    with pytest.raises(ValueError, match="origin and destination"):
        PlanningPolicy(max_checkpoints_per_route=1)
