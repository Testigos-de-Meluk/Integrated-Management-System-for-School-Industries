"""How the activity log ("Bitácora de actividad") names what it shows, in Spanish.

The audit log stores technical values (``APPROVED``, ``WorkOrder``); the screen shows them in
Spanish and adds a short human reference (an O.T. number, a file name…) taken from the values
recorded with each entry.
"""

from collections.abc import Mapping
from typing import Any

ACTION_LABELS: dict[str, str] = {
    "CREATED": "Creación",
    "UPDATED": "Modificación",
    "STATUS_CHANGED": "Cambio de estado",
    "APPROVED": "Aprobación",
    "REJECTED": "Rechazo",
    "CANCELLED": "Anulación o cancelación",
    "EXPORTED": "Exportación o descarga",
    "DELETED": "Eliminación",
    "LOGIN": "Inicio de sesión",
    "LOGIN_FAILED": "Inicio de sesión fallido",
    "ACCOUNT_LOCKED": "Bloqueo de cuenta",
    "LOGOUT": "Cierre de sesión",
    "BACKUP": "Creación de respaldo",
    "RESTORED": "Restauración del sistema",
}

ENTITY_LABELS: dict[str, str] = {
    "User": "Cuenta de usuario",
    "Session": "Sesión",
    "TOTPEnrollment": "Autenticador",
    "Product": "Producto",
    "Customer": "Cliente",
    "CommercialNote": "Nota comercial",
    "Quotation": "Cotización",
    "WorkOrder": "Orden de trabajo",
    "ExportBatch": "Lote exportado a Odoo",
    "BackupFile": "Respaldo",
    "RestoreProcess": "Restauración",
    "PriceImportBatch": "Importación de WhatsApp",
    "HistoricalPriceSample": "Muestra de precio",
    "AuditLog": "Bitácora",
}

ACTOR_TYPE_LABELS: dict[str, str] = {
    "USER": "Usuario",
    "SYSTEM": "Sistema",
    "ANONYMOUS": "Anónimo",
}

RESULT_LABELS: dict[str, str] = {"SUCCESS": "Éxito", "FAILURE": "Fallo"}

#: Actions where a USER actor is the account involved, not proof that its owner acted.
TARGETED_ACCOUNT_ACTIONS = frozenset({"LOGIN_FAILED", "ACCOUNT_LOCKED"})

#: Keys of the recorded values that identify the record, in order of preference.
_REFERENCE_KEYS = (
    "number",
    "quotation_number",
    "file_name",
    "backup",
    "code",
    "email",
    "name",
    "full_name",
    "product",
)


# Internal processes record a technical label (``session-control``); people read these names. The
# actor type ("Sistema") is shown apart, so it is not repeated here.
SYSTEM_ACTOR_LABELS: dict[str, str] = {
    "session-control": "Control de sesiones",
    "respaldo programado": "Respaldo programado",
    "rotación de respaldos": "Rotación de respaldos",
    "restauración de respaldos": "Restauración de respaldos",
    "reset_password": "Comando de recuperación de acceso",
}

# Why a session was closed (``reason`` recorded in the values of a LOGOUT entry).
SESSION_CLOSE_REASONS: dict[str, str] = {
    "LOGOUT": "Cierre de sesión por la persona",
    "INACTIVITY": "Cerrada tras 15 minutos de inactividad",
    "NEW_LOGIN": (
        "Sesión anterior cerrada al iniciar sesión en otro equipo (una sola sesión por cuenta)"
    ),
    "ACCOUNT_DEACTIVATED": "La cuenta fue desactivada",
    "PASSWORD_CHANGED": "La contraseña fue cambiada",
    "TOKEN_REUSE": "Se reutilizó un token antiguo (posible robo): sesión cerrada por seguridad",
    "SYSTEM_RESTORED": "El sistema se restauró desde un respaldo",
}


def system_actor_label(label: str) -> str:
    """A readable name for an internal process; unknown labels are shown capitalized."""
    return SYSTEM_ACTOR_LABELS.get(label, label[:1].upper() + label[1:])


def session_close_reason(values: Mapping[str, Any] | None) -> str:
    """Why a session was closed, from the values of its LOGOUT entry, or ``""``."""
    code = str((values or {}).get("reason") or "")
    return SESSION_CLOSE_REASONS.get(code, "")


def action_label(action: str) -> str:
    return ACTION_LABELS.get(action, action)


def entity_label(entity_type: str) -> str:
    return ENTITY_LABELS.get(entity_type, entity_type)


def reference_of(*values: Mapping[str, Any] | None) -> str:
    """A short reference from the recorded values (new values first), or ``""``."""
    for recorded in values:
        if not isinstance(recorded, Mapping):
            continue
        for key in _REFERENCE_KEYS:
            value = recorded.get(key)
            if isinstance(value, str | int) and str(value).strip():
                return str(value).strip()[:80]
    return ""
