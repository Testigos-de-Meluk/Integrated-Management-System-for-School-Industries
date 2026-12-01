"""REST routes of the Backups module, mounted at /api/backups/."""

from django.urls import path

from .views import (
    BackupFileView,
    BackupsView,
    BackupVerifyView,
    RestoreCancelView,
    RestoreConfirmView,
    RestoreDetailView,
    RestoresView,
)

urlpatterns = [
    path("", BackupsView.as_view(), name="backups"),
    path("<uuid:backup_id>/verify/", BackupVerifyView.as_view(), name="backup-verify"),
    path("<uuid:backup_id>/file/", BackupFileView.as_view(), name="backup-file"),
    # Restore (step 6b). Exempt from the maintenance mode so the screen can follow it.
    path("restores/", RestoresView.as_view(), name="restores"),
    path("restores/<uuid:process_id>/", RestoreDetailView.as_view(), name="restore"),
    path(
        "restores/<uuid:process_id>/confirm/", RestoreConfirmView.as_view(), name="restore-confirm"
    ),
    path("restores/<uuid:process_id>/cancel/", RestoreCancelView.as_view(), name="restore-cancel"),
]
