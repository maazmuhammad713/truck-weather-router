from typing import Any

from rest_framework import serializers

from apps.core.api.fields import AwareDateTimeField, NumberMatrixField, PositionsField

MAX_PATHS = 3
MAX_POINTS_PER_PATH = 20_000
MAX_HOURS = 48
MAX_LOAD_LBS = 80_000


class CorridorForecastInputSerializer(serializers.Serializer[Any]):
    paths = serializers.ListField(
        child=PositionsField(max_points=MAX_POINTS_PER_PATH),
        min_length=1,
        max_length=MAX_PATHS,
        help_text="Route geometries as [lng, lat] positions.",
    )
    start_at = AwareDateTimeField(
        help_text="ISO 8601 with a UTC offset, e.g. 2026-12-04T06:00:00Z."
    )
    hours = serializers.IntegerField(min_value=1, max_value=MAX_HOURS, default=MAX_HOURS)
    load_lbs = serializers.FloatField(min_value=1, max_value=MAX_LOAD_LBS)


class CorridorFramesSerializer(serializers.Serializer[Any]):
    level = NumberMatrixField(source="levels", decimals=0)
    wind_mph = NumberMatrixField(decimals=1)
    rain_in_per_hr = NumberMatrixField(decimals=2)
    snow_in_per_hr = NumberMatrixField(decimals=2)


class CorridorForecastSerializer(serializers.Serializer[Any]):
    cell_size_degrees = serializers.FloatField()
    cells = PositionsField(min_points=0, help_text="Cell centres as [lng, lat].")
    times = serializers.ListField(child=serializers.DateTimeField())
    frames = CorridorFramesSerializer(
        source="*", help_text="Each series is indexed [time][cell]; null where no data."
    )
