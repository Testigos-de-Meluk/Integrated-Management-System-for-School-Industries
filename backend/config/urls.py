"""Root URL configuration. Each module exposes its REST routes from its infrastructure layer."""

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
    # API documentation
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    *[
        path(f"api/{prefix}/", include(f"modules.{module}.infrastructure.api.urls"))
        for prefix, module in MODULE_ROUTES.items()
    ],
]
