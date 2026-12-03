"""Assembles the trip planning services from the configured providers."""

from apps.integrations import factory
from apps.trips.services.route_alternatives import RouteAlternativesFinder
from apps.trips.services.trip_planner import TripPlanner


def trip_planner() -> TripPlanner:
    return TripPlanner(
        alternatives=RouteAlternativesFinder(factory.routing_provider()),
        weather=factory.weather_provider(),
    )
