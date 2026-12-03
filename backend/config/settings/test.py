from .base import *  # noqa: F403

DEBUG = False
SECRET_KEY = "test-only-not-secret"
ALLOWED_HOSTS = ["testserver"]
CACHES = {"default": {"BACKEND": "django.core.cache.backends.dummy.DummyCache"}}

OPENROUTESERVICE = {
    "API_KEY": "test-key",
    "ROUTING_BASE_URL": "https://ors.test",
    "GEOCODING_BASE_URL": "https://pelias.test/v1",
    "TIMEOUT_SECONDS": 1.0,
}
OPEN_METEO = {"BASE_URL": "https://open-meteo.test", "TIMEOUT_SECONDS": 1.0}
NWS = {"BASE_URL": "https://nws.test", "USER_AGENT": "tests", "TIMEOUT_SECONDS": 1.0}
