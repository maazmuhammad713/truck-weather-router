from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parents[2]

env = environ.Env()
if (BASE_DIR / ".env").is_file():
    environ.Env.read_env(BASE_DIR / ".env")

DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS: list[str] = env.list("DJANGO_ALLOWED_HOSTS", default=[])

INSTALLED_APPS = [
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "drf_spectacular",
    "apps.core",
    "apps.integrations",
]

MIDDLEWARE = [
    "apps.core.middleware.HealthCheckMiddleware",
    "django.middleware.security.SecurityMiddleware",
    # Forecast payloads are repetitive JSON and shrink about eightfold.
    "django.middleware.gzip.GZipMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": ["django.template.context_processors.request"]},
    },
]

# The service is stateless: every response is derived from upstream providers.
DATABASES: dict[str, dict[str, str]] = {}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = False
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

CACHES = {
    "default": (
        env.cache_url("CACHE_URL")
        if env.str("CACHE_URL", default="")
        else {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
    )
}

CORS_ALLOWED_ORIGINS: list[str] = env.list("CORS_ALLOWED_ORIGINS", default=[])

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "apps.core.api.exception_handler.api_exception_handler",
    # Endpoints spend upstream provider quota, so each client is rate limited per endpoint.
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.ScopedRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {
        "places": env.str("THROTTLE_PLACES", default="120/min"),
        "trip_plans": env.str("THROTTLE_TRIP_PLANS", default="20/min"),
        "corridor_forecasts": env.str("THROTTLE_CORRIDOR_FORECASTS", default="20/min"),
    },
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Truck Weather Router API",
    "DESCRIPTION": "Plans truck routes and scores them against forecast weather along the way.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "ENUM_NAME_OVERRIDES": {"RiskLevelEnum": "apps.risk.levels.RISK_LEVEL_SLUGS"},
}

OPENROUTESERVICE = {
    "API_KEY": env.str("OPENROUTESERVICE_API_KEY", default=""),
    # Directions and place search are separate services under the HeiGIT API gateway.
    "ROUTING_BASE_URL": env.str(
        "OPENROUTESERVICE_ROUTING_BASE_URL", default="https://api.heigit.org/openrouteservice"
    ),
    "GEOCODING_BASE_URL": env.str(
        "OPENROUTESERVICE_GEOCODING_BASE_URL", default="https://api.heigit.org/pelias/v1"
    ),
    "TIMEOUT_SECONDS": env.float("OPENROUTESERVICE_TIMEOUT_SECONDS", default=20.0),
}
OPEN_METEO = {
    "BASE_URL": env.str("OPEN_METEO_BASE_URL", default="https://api.open-meteo.com"),
    "TIMEOUT_SECONDS": env.float("OPEN_METEO_TIMEOUT_SECONDS", default=15.0),
}
# US National Weather Service: the fallback when Open-Meteo is unavailable. It asks clients
# to identify themselves; append a contact (site or email) to the User-Agent if you can.
NWS = {
    "BASE_URL": env.str("NWS_BASE_URL", default="https://api.weather.gov"),
    "USER_AGENT": env.str("NWS_USER_AGENT", default="truck-weather-router/1.0"),
    "TIMEOUT_SECONDS": env.float("NWS_TIMEOUT_SECONDS", default=15.0),
}
# ISO 3166 country codes that place search is limited to; empty means worldwide.
GEOCODING_COUNTRIES: list[str] = env.list("GEOCODING_COUNTRIES", default=["US", "CA"])

LOG_LEVEL = env.str("LOG_LEVEL", default="INFO")
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "standard"},
    },
    "root": {"handlers": ["console"], "level": LOG_LEVEL},
    "loggers": {
        "django": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        # httpx logs full URLs, query strings included; BaseHttpClient logs a redacted line.
        "httpx": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "httpcore": {"handlers": ["console"], "level": "WARNING", "propagate": False},
    },
}
