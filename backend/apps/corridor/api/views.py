from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.api.schema import error_responses
from apps.corridor import dependencies
from apps.corridor.api.serializers import (
    CorridorForecastInputSerializer,
    CorridorForecastSerializer,
)
from apps.corridor.services import CorridorRequest


class CorridorForecastView(APIView):
    throttle_scope = "corridor_forecasts"

    @extend_schema(
        operation_id="forecast_corridor",
        tags=["weather"],
        summary="Hourly weather risk over the area around one or more routes",
        request=CorridorForecastInputSerializer,
        responses={200: CorridorForecastSerializer, **error_responses(400, 422, 429, 502, 503)},
    )
    def post(self, request: Request) -> Response:
        serializer = CorridorForecastInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        forecast = dependencies.corridor_forecaster().forecast(
            CorridorRequest(
                paths=tuple(data["paths"]),
                start_at=data["start_at"],
                hours=data["hours"],
                load_lbs=data["load_lbs"],
            )
        )
        return Response(CorridorForecastSerializer(forecast).data)
