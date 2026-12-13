"""Maintenance mode (step 6b): while a backup is being restored the API answers 503.

The flag lives in the shared cache (Redis), so the web server and the Celery worker see the same
value. It expires by itself after ``MAX_SECONDS`` in case the process that set it dies.
Exempt: the health check and the restore progress endpoints, so the Administrador who started the
restore can watch it.
"""

from django.core.cache import cache
from django.http import JsonResponse

KEY = "imsi:maintenance"
MAX_SECONDS = 2 * 3600
MESSAGE = (
    "El sistema está en mantenimiento por una restauración de respaldo. "
    "Intente de nuevo en unos minutos."
)
EXEMPT_PREFIXES = ("/api/health/", "/api/backups/restores/")


def start() -> None:
    cache.set(KEY, True, MAX_SECONDS)


def end() -> None:
    cache.delete(KEY)


def is_on() -> bool:
    return bool(cache.get(KEY, False))


class MaintenanceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (
            request.path.startswith("/api/")
            and not request.path.startswith(EXEMPT_PREFIXES)
            and is_on()
        ):
            response = JsonResponse(
                {"detail": MESSAGE, "errors": {}, "code": "MAINTENANCE"}, status=503
            )
            response["Retry-After"] = "60"
            return response
        return self.get_response(request)
