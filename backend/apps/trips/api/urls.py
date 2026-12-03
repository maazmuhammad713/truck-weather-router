from django.urls import path

from apps.trips.api.views import TripPlanView

app_name = "trips"

urlpatterns = [
    path("plan/", TripPlanView.as_view(), name="plan"),
]
