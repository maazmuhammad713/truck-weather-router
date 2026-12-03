from typing import Any

from drf_spectacular.utils import extend_schema, extend_schema_serializer
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthView(APIView):
    @extend_schema_serializer(component_name="HealthStatus")
    class OutputSerializer(serializers.Serializer[Any]):
        status = serializers.CharField()

    @extend_schema(operation_id="health_check", tags=["system"], responses=OutputSerializer)
    def get(self, request: Request) -> Response:  # noqa: ARG002
        return Response(self.OutputSerializer({"status": "ok"}).data)
