from typing import Any

from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.api.fields import CoordinateField
from apps.core.api.schema import error_responses
from apps.integrations import factory
from apps.places.services import suggest_places


class PlaceSuggestionsView(APIView):
    throttle_scope = "places"

    class InputSerializer(serializers.Serializer[Any]):
        q = serializers.CharField(max_length=200, trim_whitespace=True)
        limit = serializers.IntegerField(min_value=1, max_value=10, default=5)

    class PlaceSerializer(serializers.Serializer[Any]):
        name = serializers.CharField(source="label")
        location = CoordinateField(source="coordinate")

    @extend_schema(
        operation_id="suggest_places",
        tags=["places"],
        parameters=[InputSerializer],
        responses={
            200: PlaceSerializer(many=True),
            **error_responses(400, 429, 502, 503),
        },
    )
    def get(self, request: Request) -> Response:
        params = self.InputSerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        places = suggest_places(
            factory.geocoding_provider(),
            query=params.validated_data["q"],
            limit=params.validated_data["limit"],
        )
        return Response(self.PlaceSerializer(places, many=True).data)
