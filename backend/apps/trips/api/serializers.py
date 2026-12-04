from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.core.api.fields import AwareDateTimeField, CoordinateField, PositionsField
from apps.risk.levels import RISK_LEVEL_SLUGS, Hazard, RiskLevel
from apps.trips.domain.sampling import CHECKPOINT_INTERVALS_MILES

MAX_LOAD_LBS = 80_000


class TripPlanInputSerializer(serializers.Serializer[Any]):
    origin = CoordinateField()
    destination = CoordinateField()
    departure_at = AwareDateTimeField(
        help_text="ISO 8601 with a UTC offset, e.g. 2026-12-04T06:00:00-07:00."
    )
    load_lbs = serializers.FloatField(min_value=1, max_value=MAX_LOAD_LBS)
    checkpoint_interval_miles = serializers.ChoiceField(
        choices=CHECKPOINT_INTERVALS_MILES, default=25
    )


@extend_schema_field({"type": "string", "enum": list(RISK_LEVEL_SLUGS)})
class RiskLevelField(serializers.Field):  # type: ignore[type-arg]
    def __init__(self, **kwargs: Any):
        kwargs["read_only"] = True
        super().__init__(**kwargs)

    def to_representation(self, value: RiskLevel) -> str:
        return value.slug


@extend_schema_field(
    {
        "type": "object",
        "properties": {level.slug: {"type": "number"} for level in RiskLevel},
        "required": [level.slug for level in RiskLevel],
    }
)
class MilesByLevelField(serializers.Field):  # type: ignore[type-arg]
    def __init__(self, **kwargs: Any):
        kwargs["read_only"] = True
        super().__init__(**kwargs)

    def to_representation(self, value: dict[RiskLevel, float]) -> dict[str, float]:
        return {level.slug: round(value.get(level, 0.0), 1) for level in RiskLevel}


class WeatherSerializer(serializers.Serializer[Any]):
    wind_mph = serializers.FloatField()
    gust_mph = serializers.FloatField()
    rain_in_per_hr = serializers.FloatField()
    snow_in_per_hr = serializers.FloatField()


class HazardSerializer(serializers.Serializer[Any]):
    hazard = serializers.ChoiceField(choices=[hazard.value for hazard in Hazard])
    value = serializers.FloatField()
    level = RiskLevelField()
    raised_by_load = serializers.BooleanField()


class RiskSerializer(serializers.Serializer[Any]):
    level = RiskLevelField()
    score = serializers.IntegerField(source="level")
    drivers = HazardSerializer(many=True)
    hazards = HazardSerializer(many=True)


class CheckpointSerializer(serializers.Serializer[Any]):
    mile = serializers.FloatField(source="point.mile")
    location = CoordinateField(source="point.coordinate")
    eta = serializers.DateTimeField()
    covered_miles = serializers.FloatField(source="point.covered_miles")
    weather = WeatherSerializer(allow_null=True)
    risk = RiskSerializer(allow_null=True)


class RouteSummarySerializer(serializers.Serializer[Any]):
    distance_miles = serializers.FloatField()
    duration_seconds = serializers.FloatField()
    average_risk = serializers.FloatField()
    worst_level = RiskLevelField(allow_null=True)
    miles_by_level = MilesByLevelField()
    unrated_miles = serializers.FloatField()


class RouteOptionSerializer(serializers.Serializer[Any]):
    id = serializers.CharField()
    geometry = PositionsField(source="route.geometry")
    summary = RouteSummarySerializer(source="score")
    checkpoints = CheckpointSerializer(many=True)


class RecommendationSerializer(serializers.Serializer[Any]):
    route_id = serializers.CharField()
    reason = serializers.CharField()
    advisories = serializers.ListField(child=serializers.CharField())


class TripPlanSerializer(serializers.Serializer[Any]):
    departure_at = serializers.DateTimeField()
    load_lbs = serializers.FloatField()
    checkpoint_interval_miles = serializers.IntegerField()
    recommendation = RecommendationSerializer()
    routes = RouteOptionSerializer(many=True, help_text="Ranked best first.")
