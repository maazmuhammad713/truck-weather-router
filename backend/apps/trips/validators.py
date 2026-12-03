"""Business rules for trip requests that need context beyond the request itself.

Field formats and ranges are checked by the API serializers; these rules depend on the
current time, the forecast horizon and the geometry of the trip.
"""

from datetime import datetime, timedelta

from apps.core.exceptions import InvalidInputError
from apps.core.geo import haversine_miles
from apps.trips.services.types import PlanningPolicy, TripRequest


def validate_trip_request(
    request: TripRequest, *, now: datetime, forecast_horizon: timedelta, policy: PlanningPolicy
) -> None:
    if request.departure_at < now - policy.departure_grace:
        raise InvalidInputError("Departure time is in the past.", details={"field": "departure_at"})
    if request.departure_at > now + forecast_horizon:
        days = forecast_horizon.days
        raise InvalidInputError(
            f"Forecasts are only available up to {days} days ahead.",
            details={"field": "departure_at"},
        )
    if haversine_miles(request.origin, request.destination) < policy.min_trip_miles:
        raise InvalidInputError(
            "Origin and destination are the same place.", details={"field": "destination"}
        )


def validate_arrival_within_horizon(
    arrival: datetime, *, now: datetime, forecast_horizon: timedelta
) -> None:
    if arrival > now + forecast_horizon:
        raise InvalidInputError(
            "The trip ends beyond the available forecast range. Choose an earlier departure.",
            details={"field": "departure_at"},
        )
