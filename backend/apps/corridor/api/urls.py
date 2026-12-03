from django.urls import path

from apps.corridor.api.views import CorridorForecastView

app_name = "corridor"

urlpatterns = [
    path("corridor/", CorridorForecastView.as_view(), name="forecast"),
]
