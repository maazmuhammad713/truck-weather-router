from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403
from .base import MIDDLEWARE, env

DEBUG = False
SECRET_KEY = env.str("DJANGO_SECRET_KEY")

# Render provides the service's public hostname; anything else (a custom domain) is listed
# explicitly.
ALLOWED_HOSTS = [
    *env.list("DJANGO_ALLOWED_HOSTS", default=[]),
    *([host] if (host := env.str("RENDER_EXTERNAL_HOSTNAME", default="")) else []),
]
if not ALLOWED_HOSTS:
    raise ImproperlyConfigured("Set DJANGO_ALLOWED_HOSTS to the hostnames this API is served on.")

# WhiteNoise must sit directly after SecurityMiddleware.
_security = MIDDLEWARE.index("django.middleware.security.SecurityMiddleware")
MIDDLEWARE = [
    *MIDDLEWARE[: _security + 1],
    "whitenoise.middleware.WhiteNoiseMiddleware",
    *MIDDLEWARE[_security + 1 :],
]

STORAGES = {
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

# TLS ends at the platform's proxy, which reports the original scheme in this header.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env.bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
SECURE_HSTS_SECONDS = env.int("DJANGO_SECURE_HSTS_SECONDS", default=60 * 60 * 24 * 30)
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"

SILENCED_SYSTEM_CHECKS = [
    # No cookies or sessions: every endpoint is anonymous JSON, so there is nothing for a
    # forged cross-site request to ride on.
    "security.W003",
    # Preloading commits the whole domain to HTTPS for good; that is the domain owner's call.
    "security.W021",
]
