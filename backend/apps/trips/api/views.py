from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.api.schema import error_responses
from apps.trips import dependencies
from apps.trips.api.serializers import TripPlanInputSerializer, TripPlanSerializer
from apps.trips.services.types import TripRequest


class TripPlanView(APIView):
    throttle_scope = "trip_plans"

    @extend_schema(
        operation_id="plan_trip",
        tags=["trips"],
        summary="Plan a trip and rank route options by weather risk",
        request=TripPlanInputSerializer,
        responses={200: TripPlanSerializer, **error_responses(400, 404, 422, 429, 502, 503)},
    )
    def post(self, request: Request) -> Response:
        serializer = TripPlanInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        plan = dependencies.trip_planner().plan(TripRequest(**serializer.validated_data))
        return Response(TripPlanSerializer(plan).data)
