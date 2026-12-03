from django.urls import path

from apps.places.api.views import PlaceSuggestionsView

app_name = "places"

urlpatterns = [
    path("", PlaceSuggestionsView.as_view(), name="suggestions"),
]
