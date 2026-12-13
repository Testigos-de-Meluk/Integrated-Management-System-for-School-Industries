"""Adapters of the backup tools: ``pg_dump``, ``xdelta3``, AES-256-GCM and the local folder.

The database password reaches ``pg_dump`` through the ``PGPASSWORD`` environment variable of the
child process only, never on its command line (visible to other processes) nor in a log.
"""

import base64
import hashlib
import os
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.db import connection

from modules.backups.ports.outbound.ports import (
    BackupCipher,
    BackupLock,
    BackupStorage,
    BackupToolError,
    DatabaseDumper,
    DeltaEncoder,
)

TOOL_TIMEOUT_SECONDS = 15 * 60
MAGIC = b"IMSIBK1"  # file format version: MAGIC + 12-byte nonce + AES-GCM ciphertext and tag
NONCE_BYTES = 12
#: Arbitrary 64-bit id of the PostgreSQL advisory lock that serializes backups.
LOCK_ID = 6_100_000_001


def _run(command: list[str], *, env: dict | None = None, what: str) -> bytes:
    try:
        result = subprocess.run(  # noqa: S603 - fixed commands, no shell
            command, capture_output=True, timeout=TOOL_TIMEOUT_SECONDS, env=env, check=False
        )
    except FileNotFoundError as error:
        raise BackupToolError(f"no se encontró la herramienta {command[0]}.") from error
    except subprocess.TimeoutExpired as error:
        raise BackupToolError(f"{what} tardó demasiado.") from error
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", "replace").strip().splitlines()
        raise BackupToolError(f"{what} falló ({detail[-1] if detail else result.returncode}).")
    return result.stdout


class PgDumpDumper(DatabaseDumper):
    """Plain SQL of the current database (the test database when running the tests)."""

    def dump(self) -> bytes:
        db = connection.settings_dict
        env = {**os.environ, "PGPASSWORD": db.get("PASSWORD") or ""}
        return _run(
            [
                "pg_dump",
                "--host", db.get("HOST") or "localhost",
                "--port", str(db.get("PORT") or 5432),
                "--username", db.get("USER") or "",
                "--format", "plain",
                "--no-owner",
                "--no-privileges",
                "--encoding", "UTF8",
                db["NAME"],
            ],
            env=env,
            what="pg_dump",
        )  # fmt: skip


class Xdelta3Encoder(DeltaEncoder):
    def encode(self, base: bytes, target: bytes) -> bytes:
        return self._xdelta("-e", base, target)

    def decode(self, base: bytes, delta: bytes) -> bytes:
        return self._xdelta("-d", base, delta)

    @staticmethod
    def _xdelta(mode: str, base: bytes, data: bytes) -> bytes:
        with tempfile.TemporaryDirectory() as folder:
            base_path, data_path = Path(folder, "base"), Path(folder, "data")
            base_path.write_bytes(base)
            data_path.write_bytes(data)
            return _run(
                ["xdelta3", mode, "-9", "-c", "-s", str(base_path), str(data_path)], what="xdelta3"
            )


def encryption_key(configured: str, secret_key: str) -> bytes:
    """32 bytes from ``BACKUP_ENCRYPTION_KEY`` (base64), or derived from ``SECRET_KEY`` in
    development when it is empty."""
    if not configured:
        return hashlib.sha256(f"backups:{secret_key}".encode()).digest()
    try:
        key = base64.b64decode(configured, validate=True)
    except ValueError as error:
        raise BackupToolError("BACKUP_ENCRYPTION_KEY no es base64 válido.") from error
    if len(key) != 32:
        raise BackupToolError("BACKUP_ENCRYPTION_KEY debe tener 32 bytes (AES-256).")
    return key


class AesGcmCipher(BackupCipher):
    def __init__(self, key: bytes) -> None:
        self._aes = AESGCM(key)

    def encrypt(self, plain: bytes) -> bytes:
        nonce = os.urandom(NONCE_BYTES)
        return MAGIC + nonce + self._aes.encrypt(nonce, plain, MAGIC)

    def decrypt(self, encrypted: bytes) -> bytes:
        if not encrypted.startswith(MAGIC):
            raise BackupToolError("el archivo no es un respaldo de IMSI.")
        nonce = encrypted[len(MAGIC) : len(MAGIC) + NONCE_BYTES]
        try:
            return self._aes.decrypt(nonce, encrypted[len(MAGIC) + NONCE_BYTES :], MAGIC)
        except InvalidTag as error:
            raise BackupToolError(
                "no se pudo descifrar el respaldo (clave incorrecta o archivo alterado)."
            ) from error


class LocalFolderStorage(BackupStorage):
    """Files in ``BACKUP_DIR``. The storage key is the file name (no paths from outside)."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def _path(self, key: str) -> Path:
        path = (self._folder / key).resolve()
        if path.parent != self._folder.resolve():
            raise BackupToolError("ruta de respaldo no válida.")
        return path

    def write(self, name: str, content: bytes) -> str:
        try:
            self._folder.mkdir(parents=True, exist_ok=True)
            path = self._path(name)
            temporary = path.with_suffix(path.suffix + ".tmp")
            temporary.write_bytes(content)
            temporary.replace(path)  # never leaves a half-written backup under its final name
        except OSError as error:
            raise BackupToolError("no se pudo escribir en la carpeta de respaldos.") from error
        return name

    def read(self, key: str) -> bytes:
        try:
            return self._path(key).read_bytes()
        except OSError as error:
            raise BackupToolError("no se pudo leer el archivo del respaldo.") from error

    def delete(self, key: str) -> None:
        try:
            self._path(key).unlink(missing_ok=True)
        except OSError:
            pass  # a leftover file is harmless; the inventory no longer lists it


class PostgresAdvisoryLock(BackupLock):
    @contextmanager
    def acquire(self):
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_try_advisory_lock(%s)", [LOCK_ID])
            acquired = cursor.fetchone()[0]
        try:
            yield acquired
        finally:
            if acquired:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT pg_advisory_unlock(%s)", [LOCK_ID])
