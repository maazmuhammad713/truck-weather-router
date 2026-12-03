"""Endpoints that raise each kind of error, for exercising the API error handler."""

from collections.abc import Callable
from typing import Any

from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.urls import path
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.exceptions import (
    InvalidInputError,
    NotFoundError,
    ProviderError,
    ProviderUnavailableError,
)


class NameSerializer(serializers.Serializer[Any]):
    name = serializers.CharField()


def raising(error: Exception) -> Callable[..., Response]:
    @api_view(["GET"])
    def view(request: Request) -> Response:  # noqa: ARG001
        raise error

    return view


@api_view(["POST"])
def validate_body(request: Request) -> Response:
    serializer = NameSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    return Response(serializer.validated_data)


urlpatterns = [
    path(
        "invalid-input/",
        raising(InvalidInputError("Departure is in the past.", details={"field": "departure_at"})),
    ),
    path("not-found/", raising(NotFoundError())),
    path("provider-error/", raising(ProviderError(provider="routing"))),
    path("provider-unavailable/", raising(ProviderUnavailableError(provider="weather"))),
    path("http404/", raising(Http404("Missing."))),
    path("forbidden/", raising(PermissionDenied("No access."))),
    path("unhandled/", raising(RuntimeError("bug"))),
    path("validate/", validate_body),
]
