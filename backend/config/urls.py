from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

api_v1 = [
    path("", include("apps.core.api.urls")),
    path("places/", include("apps.places.api.urls")),
    path("trips/", include("apps.trips.api.urls")),
    path("weather/", include("apps.corridor.api.urls")),
]

urlpatterns = [
    path("api/v1/", include(api_v1)),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]

handler404 = "apps.core.api.handlers.not_found"
handler500 = "apps.core.api.handlers.server_error"
