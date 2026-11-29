"""REST routes of the Reports module, mounted at /api/reports/."""

from django.urls import path

from .views import DashboardView, WeeklyReportPdfView, WeeklyReportView

urlpatterns = [
    path("dashboard/", DashboardView.as_view(), name="reports-dashboard"),
    path("weekly/", WeeklyReportView.as_view(), name="reports-weekly"),
    path("weekly/pdf/", WeeklyReportPdfView.as_view(), name="reports-weekly-pdf"),
]
