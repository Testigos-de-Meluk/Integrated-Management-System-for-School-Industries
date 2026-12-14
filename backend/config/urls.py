"""Root URL configuration. Each module exposes its REST routes from its infrastructure layer."""

from django.conf import settings
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView

from modules.shared_kernel.infrastructure.api.views import health, holidays
from modules.shared_kernel.infrastructure.audit.api import (
    AuditEntriesView,
    AuditEntryView,
    AuditExportView,
    AuditOptionsView,
)

MODULE_ROUTES = {
    "auth": "authentication",
    "users": "user_accounts",
    "products": "products",
    "customers": "customers",
    "chatbot": "chatbot",
    "quotations": "quotations",
    "work-orders": "work_orders",
    "accounting-export": "accounting_export",
    "backups": "backups",
    "price-history": "price_history",
    "reports": "reports",
}

urlpatterns = [
    path("api/health/", health, name="health"),
    path("api/calendar/holidays/", holidays, name="holidays"),
    # Activity log (shared kernel, read-only; AUDIT_LOG_VIEW)
    path("api/audit-log/", AuditEntriesView.as_view(), name="audit-log"),
    path("api/audit-log/options/", AuditOptionsView.as_view(), name="audit-log-options"),
    path("api/audit-log/export/", AuditExportView.as_view(), name="audit-log-export"),
    path("api/audit-log/<uuid:entry_id>/", AuditEntryView.as_view(), name="audit-log-entry"),
    *[
        path(f"api/{prefix}/", include(f"modules.{module}.infrastructure.api.urls"))
        for prefix, module in MODULE_ROUTES.items()
    ],
]

# API documentation: hidden in production (config.settings.prod, audit N-02).
if settings.API_DOCS_ENABLED:
    urlpatterns += [
        path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
        path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
        path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    ]

# JSON instead of Django's HTML error pages.
_ERRORS = "modules.shared_kernel.infrastructure.api.views"
handler400 = f"{_ERRORS}.bad_request"
handler404 = f"{_ERRORS}.not_found"
handler500 = f"{_ERRORS}.server_error"
