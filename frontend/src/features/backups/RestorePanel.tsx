import { useState } from "react";

import { ApiError } from "@/shared/api/http";
import { Button } from "@/shared/ui/Button";

import { useCancelRestore, useConfirmRestore, type RestoreProcess } from "./api";
import { Alert } from "@/shared/ui/Feedback";

const CONFIRMATION_WORD = "RESTAURAR";
const dateTime = new Intl.DateTimeFormat("es-CO", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "America/Bogota",
});

/**
 * The guided restore of one backup (FR-01-09, US 1.13, US 1.14): isolated test → result →
 * confirmation (type RESTAURAR, optional backup of the current state) → restore in the background.
 */
export function RestorePanel({ process, onClose }: { process: RestoreProcess; onClose: () => void }) {
  const confirm = useConfirmRestore();
  const cancel = useCancelRestore();
  const [word, setWord] = useState("");
  const [safetyBackup, setSafetyBackup] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const finished = !["VERIFYING", "VERIFIED", "CONFIRMED"].includes(process.status);

  const run = async (action: () => Promise<unknown>) => {
    setError(null);
    try {
      await action();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No fue posible completar la acción.");
    }
  };

  return (
    <section className="mb-6 rounded-lg border border-slate-300 bg-white p-5 text-sm shadow-sm">
      <div className="mb-3 flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="section-title">Restauración de respaldo</h2>
          <p className="font-mono text-xs text-slate-600">{process.backup_file_name}</p>
          <p className="text-xs text-slate-500">
            Iniciada por {process.requested_by_name} el {dateTime.format(new Date(process.started_at))}
          </p>
        </div>
        {finished && (
          <Button icon="close" variant="secondary" onClick={onClose}>
            Cerrar
          </Button>
        )}
      </div>

      {process.status === "VERIFYING" && (
        <p role="status" className="rounded-md bg-slate-50 p-3 text-slate-700">
          Verificando el respaldo en un entorno aislado… El sistema en uso no se modifica durante la prueba.
        </p>
      )}

      {process.status === "VERIFICATION_FAILED" && (
        <Alert tone="danger">
          <p className="font-medium">{process.verification_message}</p>
          {process.failure_detail && <p className="mt-1">Detalle: {process.failure_detail}</p>}
        </Alert>
      )}

      {process.status === "VERIFIED" && (
        <div className="space-y-4">
          <Alert tone="success" className="font-medium">
            {process.verification_message}
          </Alert>
          {process.can_confirm ? (
            <>
              <Alert tone="warning" role="none">
                <p className="font-medium">Restaurar reemplaza los datos actuales por los del respaldo.</p>
                <p>
                  Todo lo registrado después de que se generó este respaldo se perderá (se conservan la auditoría y
                  el inventario de respaldos). Todas las sesiones se cerrarán y cada usuario deberá iniciar sesión de
                  nuevo. Mientras dura, el sistema queda en mantenimiento.
                </p>
                {process.verification_expires_at && (
                  <p className="mt-1 text-xs">
                    Puede confirmar hasta las{" "}
                    {new Intl.DateTimeFormat("es-CO", { timeStyle: "short", timeZone: "America/Bogota" }).format(
                      new Date(process.verification_expires_at),
                    )}
                    ; después deberá verificar de nuevo.
                  </p>
                )}
              </Alert>
              <label className="flex items-start gap-2">
                <input
                  type="checkbox"
                  className="mt-0.5"
                  checked={safetyBackup}
                  onChange={(e) => setSafetyBackup(e.target.checked)}
                />
                <span>Hacer un respaldo del estado actual antes de restaurar</span>
              </label>
              {!safetyBackup && (
                <Alert tone="danger">
                  Sin este respaldo no podrá volver al estado actual.
                </Alert>
              )}
              <label className="field-label">
                Escriba {CONFIRMATION_WORD} para confirmar
                <input
                  className="field mt-1 max-w-xs"
                  value={word}
                  onChange={(e) => setWord(e.target.value)}
                  autoComplete="off"
                />
              </label>
            </>
          ) : (
            <Alert tone="warning" role="none">
              La verificación venció. Cancele este proceso y vuelva a iniciar la restauración para verificar de nuevo.
            </Alert>
          )}
        </div>
      )}

      {process.status === "CONFIRMED" && (
        <p role="status" className="rounded-md bg-slate-50 p-3 text-slate-700">
          {process.with_safety_backup
            ? "Generando el respaldo del estado actual y restaurando… "
            : "Restaurando… "}
          El sistema está en mantenimiento; no cierre esta página.
        </p>
      )}

      {process.status === "COMPLETED" && (
        <Alert tone="success">
          <p className="font-medium">Restauración completada.</p>
          {process.safety_backup_file_name && (
            <p>El estado anterior quedó guardado en {process.safety_backup_file_name}.</p>
          )}
          <p>Todas las sesiones se cerraron: inicie sesión de nuevo.</p>
          <Button icon="log-in" className="mt-2" onClick={() => window.location.assign("/login")}>
            Ir a iniciar sesión
          </Button>
        </Alert>
      )}

      {process.status === "FAILED" && (
        <Alert tone="danger">
          <p className="font-medium">La restauración falló y se canceló. El sistema quedó exactamente como estaba.</p>
          {process.failure_detail && <p className="mt-1">Detalle: {process.failure_detail}</p>}
        </Alert>
      )}

      {process.status === "CANCELLED" && (
        <p className="rounded-md bg-slate-50 p-3 text-slate-700">
          Restauración cancelada. El sistema no se modificó.
        </p>
      )}

      {error && (
        <Alert tone="danger" className="mt-3">
          {error}
        </Alert>
      )}

      {(process.can_cancel || process.can_confirm) && (
        <div className="mt-4 flex justify-end gap-2">
          {process.can_cancel && (
            <Button
              variant="secondary"
              icon="x-circle"
              disabled={cancel.isPending}
              onClick={() => run(() => cancel.mutateAsync(process.id))}
            >
              Cancelar restauración
            </Button>
          )}
          {process.can_confirm && (
            <Button icon="undo"
              variant="danger"
              disabled={word.trim() !== CONFIRMATION_WORD || confirm.isPending}
              onClick={() =>
                run(() =>
                  confirm.mutateAsync({ id: process.id, confirmation: word, with_safety_backup: safetyBackup }),
                )
              }
            >
              Restaurar
            </Button>
          )}
        </div>
      )}
    </section>
  );
}
