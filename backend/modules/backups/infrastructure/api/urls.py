"""REST routes of the Backups module, mounted at /api/backups/."""

from django.urls import path

from .views import BackupFileView, BackupsView, BackupVerifyView

urlpatterns = [
    path("", BackupsView.as_view(), name="backups"),
    path("<uuid:backup_id>/verify/", BackupVerifyView.as_view(), name="backup-verify"),
    path("<uuid:backup_id>/file/", BackupFileView.as_view(), name="backup-file"),
]
