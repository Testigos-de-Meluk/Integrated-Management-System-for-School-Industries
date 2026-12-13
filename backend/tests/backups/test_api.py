"""Backups through the API with the real tools: pg_dump, xdelta3, AES-256-GCM, a temp folder."""

import gzip

import pytest
from django.conf import settings as django_settings

from modules.backups.infrastructure.adapters.tools import (
    MAGIC,
    AesGcmCipher,
    LocalFolderStorage,
    Xdelta3Encoder,
    encryption_key,
)
from modules.backups.infrastructure.dependencies import backup_service
from modules.backups.infrastructure.models import BackupFileModel
from modules.backups.ports.outbound.ports import BackupToolError
from modules.shared_kernel.domain.security import RoleType
from modules.shared_kernel.infrastructure.models import AuditEntryModel

BACKUPS = "/api/backups/"


@pytest.fixture
def folder(settings, tmp_path):
    settings.BACKUP_DIR = tmp_path
    backup_service.cache_clear()  # the storage adapter is built with the folder
    yield tmp_path
    backup_service.cache_clear()


@pytest.fixture
def admin(logged_in_client):
    return logged_in_client(RoleType.ADMIN)


def test_cipher_and_delta_round_trip(tmp_path):
    cipher = AesGcmCipher(encryption_key("", "test-secret"))
    encrypted = cipher.encrypt(b"datos")
    assert encrypted.startswith(MAGIC) and b"datos" not in encrypted
    assert cipher.decrypt(encrypted) == b"datos"
    with pytest.raises(BackupToolError):
        AesGcmCipher(encryption_key("", "otra-clave")).decrypt(encrypted)  # wrong key

    base, target = b"linea\n" * 500, b"linea\n" * 500 + b"nueva\n"
    delta = Xdelta3Encoder().encode(base, target)
    assert len(delta) < len(target) and Xdelta3Encoder().decode(base, delta) == target

    with pytest.raises(BackupToolError):
        LocalFolderStorage(tmp_path).read("../etc/passwd")


@pytest.mark.django_db
def test_backup_now_full_then_differential_that_rebuilds_the_dump(admin, folder):
    first = admin.post(BACKUPS)
    second = admin.post(BACKUPS)

    assert first.status_code == 201 and second.status_code == 201
    full, diff = first.json(), second.json()
    assert full["kind"] == "FULL" and full["integrity_status"] == "VALID"
    assert diff["kind"] == "DIFFERENTIAL" and diff["base_file_name"] == full["file_name"]
    assert {p.name for p in folder.iterdir()} == {full["file_name"], diff["file_name"]}

    # The differential plus its base give back a real pg_dump of the database.
    cipher = AesGcmCipher(encryption_key("", django_settings.SECRET_KEY))
    base_dump = gzip.decompress(cipher.decrypt((folder / full["file_name"]).read_bytes()))
    dump = Xdelta3Encoder().decode(
        base_dump, cipher.decrypt((folder / diff["file_name"]).read_bytes())
    )
    assert b"PostgreSQL database dump" in dump and b"CREATE TABLE" in dump

    listed = admin.get(BACKUPS).json()
    assert [b["file_name"] for b in listed["results"]] == [diff["file_name"], full["file_name"]]
    assert admin.get(BACKUPS, {"integrity_status": "CORRUPTED"}).json()["count"] == 0
    assert admin.get(BACKUPS, {"min_size_mb": 999}).json()["count"] == 0
    assert AuditEntryModel.objects.filter(action="BACKUP", result="SUCCESS").count() == 2


@pytest.mark.django_db
def test_download_is_the_encrypted_file_and_corruption_is_detected(admin, folder):
    created = admin.post(BACKUPS).json()
    path = folder / created["file_name"]

    download = admin.get(f"{BACKUPS}{created['id']}/file/")
    assert download.status_code == 200 and download.content == path.read_bytes()
    assert AuditEntryModel.objects.filter(action="EXPORTED", entity_type="BackupFile").exists()

    path.write_bytes(path.read_bytes() + b"!")
    refused = admin.get(f"{BACKUPS}{created['id']}/file/")
    assert refused.status_code == 409 and refused.json()["code"] == "BACKUP_CORRUPTED"
    # Returned, not raised: the "Corrupto" status survives the request.
    assert BackupFileModel.objects.get(pk=created["id"]).integrity_status == "CORRUPTED"
    verified = admin.post(f"{BACKUPS}{created['id']}/verify/").json()
    assert verified["integrity_status"] == "CORRUPTED"


@pytest.mark.django_db
def test_operator_is_denied(logged_in_client, folder):
    operator = logged_in_client(RoleType.OPERATOR)
    for response in (operator.get(BACKUPS), operator.post(BACKUPS)):
        assert response.status_code == 403
        assert response.json()["detail"].startswith("No tiene permisos para realizar esta acción")
