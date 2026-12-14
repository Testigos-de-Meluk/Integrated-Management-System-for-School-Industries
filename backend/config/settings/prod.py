"""Production settings (the deployed system, docker-compose.prod.yml). Refuses to start without its
own secrets.

Differences from development (security audit N-01…N-03): independent JWT/TOTP/backup keys (never
derived from SECRET_KEY), DEBUG off, secure cookies, HSTS, and the API docs hidden twice: here
(``API_DOCS_ENABLED``, the URLs do not exist) and at the proxy (Caddyfile answers 404).
"""

import os

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403,F401


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ImproperlyConfigured(f"Missing required production variable: {name}")
    return value


DEBUG = False  # never from the environment here

SECRET_KEY = _required("DJANGO_SECRET_KEY")
if len(SECRET_KEY) < 50 or "dev" in SECRET_KEY.lower():
    raise ImproperlyConfigured("DJANGO_SECRET_KEY must be a long random value in production.")
JWT_SIGNING_KEY = _required("JWT_SIGNING_KEY")
TOTP_ENCRYPTION_KEY = _required("TOTP_ENCRYPTION_KEY")
BACKUP_ENCRYPTION_KEY = _required("BACKUP_ENCRYPTION_KEY")
# Read by base.py; required here so a missing one fails at start, not on the first request.
for name in ("POSTGRES_PASSWORD", "DJANGO_ALLOWED_HOSTS", "FRONTEND_URL"):
    _required(name)

API_DOCS_ENABLED = False  # /api/docs/, /api/redoc/ and /api/schema/ do not exist

REFRESH_COOKIE_SECURE = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
CSRF_TRUSTED_ORIGINS = [os.environ["FRONTEND_URL"].rstrip("/")]

# TLS is terminated at the reverse proxy (Caddy), which sets X-Forwarded-Proto; nginx passes it on.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = os.environ.get("DJANGO_SECURE_SSL_REDIRECT", "1").strip().lower() in {
    "1",
    "true",
    "yes",
    "on",
}
SECURE_HSTS_SECONDS = 31_536_000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_CONTENT_TYPE_NOSNIFF = True
