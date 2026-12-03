from dataclasses import dataclass
from datetime import datetime, timedelta

from apps.core.geo import Coordinate


@dataclass(frozen=True, slots=True)
class TripRequest:
    origin: Coordinate
    destination: Coordinate
    departure_at: datetime
    load_lbs: float
    checkpoint_interval_miles: int


@dataclass(frozen=True, slots=True)
class PlanningPolicy:
    # Typical empty weight of a tractor with a 53 ft trailer; added to the load to give the
    # gross weight that road weight limits apply to.
    tare_weight_lbs: float = 35_000
    # Allows planning a trip that started a moment ago without a clock-skew failure.
    departure_grace: timedelta = timedelta(hours=1)
    min_trip_miles: float = 1.0
    # Bounds the weather lookups for very long trips; past this the checkpoints spread out.
    max_checkpoints_per_route: int = 100

    def __post_init__(self) -> None:
        if self.max_checkpoints_per_route < 2:
            raise ValueError("A route needs room for at least its origin and destination.")
