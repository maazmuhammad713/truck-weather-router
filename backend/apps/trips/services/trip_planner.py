from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import datetime, timedelta
from string import ascii_uppercase

from django.utils import timezone

from apps.integrations.ports.routing import Route
from apps.integrations.ports.weather import (
    LocationForecast,
    WeatherProvider,
    WeatherUnavailableError,
)
from apps.risk.model import DEFAULT_RISK_MODEL, RiskModel, WeatherConditions
from apps.trips.domain.models import Checkpoint, Recommendation, RouteOption, RoutePoint, TripPlan
from apps.trips.domain.ranking import rank_routes, recommend
from apps.trips.domain.sampling import checkpoint_interval_for, sample_route
from apps.trips.domain.scoring import score_route
from apps.trips.services.route_alternatives import RouteAlternativesFinder
from apps.trips.services.types import PlanningPolicy, TripRequest
from apps.trips.validators import validate_arrival_within_horizon, validate_trip_request


class TripPlanner:
    """Plans a trip: finds candidate routes, forecasts the weather each checkpoint will see when
    the truck reaches it, rates the risk for the load, and recommends the best route."""

    def __init__(
        self,
        *,
        alternatives: RouteAlternativesFinder,
        weather: WeatherProvider,
        risk_model: RiskModel = DEFAULT_RISK_MODEL,
        clock: Callable[[], datetime] = timezone.now,
        policy: PlanningPolicy | None = None,
    ):
        self._alternatives = alternatives
        self._weather = weather
        self._risk_model = risk_model
        self._clock = clock
        self._policy = policy or PlanningPolicy()

    def plan(self, request: TripRequest) -> TripPlan:
        now = self._clock()
        horizon = self._weather.forecast_horizon
        validate_trip_request(request, now=now, forecast_horizon=horizon, policy=self._policy)

        routes = self._alternatives.find(
            request.origin,
            request.destination,
            gross_weight_lbs=request.load_lbs + self._policy.tare_weight_lbs,
        )
        latest_arrival = request.departure_at + timedelta(
            seconds=max(route.duration_seconds for route in routes)
        )
        validate_arrival_within_horizon(latest_arrival, now=now, forecast_horizon=horizon)

        interval = checkpoint_interval_for(
            max(route.distance_miles for route in routes),
            request.checkpoint_interval_miles,
            max_checkpoints=self._policy.max_checkpoints_per_route,
        )
        sampled = [sample_route(route, interval) for route in routes]
        forecasts = self._weather.hourly_forecasts(
            [point.coordinate for points in sampled for point in points],
            start=request.departure_at,
            end=latest_arrival,
        )

        options = []
        offset = 0
        for route_id, route, points in zip(ascii_uppercase, routes, sampled, strict=False):
            route_forecasts = forecasts[offset : offset + len(points)]
            offset += len(points)
            options.append(self._build_option(route_id, route, points, route_forecasts, request))
        # Ranking routes nobody has weather for would present a guess as a recommendation.
        if all(checkpoint.risk is None for option in options for checkpoint in option.checkpoints):
            raise WeatherUnavailableError(provider="weather")

        ranked = rank_routes(options)
        recommendation = recommend(ranked)
        if interval != request.checkpoint_interval_miles:
            recommendation = _with_advisory(
                recommendation,
                f"Checked the weather every {interval} mi instead of every "
                f"{request.checkpoint_interval_miles} mi to keep this long trip manageable.",
            )
        return TripPlan(
            departure_at=request.departure_at,
            load_lbs=request.load_lbs,
            checkpoint_interval_miles=interval,
            routes=tuple(ranked),
            recommendation=recommendation,
        )

    def _build_option(
        self,
        route_id: str,
        route: Route,
        points: Sequence[RoutePoint],
        forecasts: Sequence[LocationForecast],
        request: TripRequest,
    ) -> RouteOption:
        checkpoints = tuple(
            self._checkpoint(point, forecast, request)
            for point, forecast in zip(points, forecasts, strict=True)
        )
        return RouteOption(
            id=route_id, route=route, checkpoints=checkpoints, score=score_route(route, checkpoints)
        )

    def _checkpoint(
        self, point: RoutePoint, forecast: LocationForecast, request: TripRequest
    ) -> Checkpoint:
        eta = request.departure_at + timedelta(seconds=point.elapsed_seconds)
        weather = forecast.at(eta)
        risk = None
        if weather is not None:
            conditions = WeatherConditions(
                wind_mph=weather.wind_mph,
                rain_in_per_hr=weather.rain_in_per_hr,
                snow_in_per_hr=weather.snow_in_per_hr,
            )
            risk = self._risk_model.assess(conditions, load_lbs=request.load_lbs)
        return Checkpoint(point=point, eta=eta, weather=weather, risk=risk)


def _with_advisory(recommendation: Recommendation, advisory: str) -> Recommendation:
    return replace(recommendation, advisories=(*recommendation.advisories, advisory))
