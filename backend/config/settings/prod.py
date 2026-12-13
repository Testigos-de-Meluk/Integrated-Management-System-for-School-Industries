"""Production settings. Refuses to start without its own secrets.

Differences from development (see CLAUDE.md, pending deployment item):
independent JWT/TOTP/backup keys (never derived from SECRET_KEY),
DEBUG off, secure cookies, and the API docs are hidden at the reverse
proxy (see Caddyfile: /api/docs/, /api/redoc/ and /api/schema/ answer 404).
"""

import os

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403,F401


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ImproperlyConfigured(f"Missing required production variable: {name}")
    return value


DEBUG = False

SECRET_KEY = _required("DJANGO_SECRET_KEY")
JWT_SIGNING_KEY = _required("JWT_SIGNING_KEY")
TOTP_ENCRYPTION_KEY = _required("TOTP_ENCRYPTION_KEY")
BACKUP_ENCRYPTION_KEY = _required("BACKUP_ENCRYPTION_KEY")

REFRESH_COOKIE_SECURE = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

# TLS is terminated at the reverse proxy (Caddy), which sets X-Forwarded-Proto.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = os.environ.get("DJANGO_SECURE_SSL_REDIRECT", "1").strip().lower() in {
    "1",
    "true",
    "yes",
    "on",
}
SECURE_HSTS_SECONDS = 31_536_000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
