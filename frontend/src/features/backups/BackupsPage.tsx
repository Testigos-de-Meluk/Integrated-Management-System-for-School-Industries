import { useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type ReactNode } from "react";
import { Link } from "react-router";

import { ApiError } from "@/shared/api/http";
import { Button } from "@/shared/ui/Button";
import { ConfirmDialog } from "@/shared/ui/ConfirmDialog";

import { RestorePanel } from "./RestorePanel";
import {
  BACKUP_TYPE_LABELS,
  INTEGRITY_LABELS,
  INTEGRITY_TONES,
  RUNNING,
  downloadBackup,
  useBackupNow,
  useBackups,
  useRestores,
  useStartRestore,
  useVerifyBackup,
  type Backup,
  type BackupFilters,
  type BackupType,
  type IntegrityStatus,
} from "./api";
import { Badge, Alert, Loading } from "@/shared/ui/Feedback";
import { useRememberedState } from "@/shared/rememberedState";

const PAGE_SIZE = 20;
const EMPTY: BackupFilters = {
  created_from: "",
  created_to: "",
  min_size_mb: "",
  max_size_mb: "",
  backup_type: "",
  integrity_status: "",
};
const inputClass =
  "field";
const dateTime = new Intl.DateTimeFormat("es-CO", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "America/Bogota",
});

type Notice = { tone: "ok" | "error"; text: string };

/**
 * Backup inventory (FR-01-08, US 1.10 … US 1.12, US 1.24): encrypted backups of the database,
 * made every day at 18:00 or with "Respaldar ahora". Restoring arrives in step 6b.
 */
export function BackupsPage() {
  const [draft, setDraft] = useRememberedState<BackupFilters>("backups.draft", EMPTY);
  const [filters, setFilters] = useRememberedState<BackupFilters>("backups.filters", EMPTY);
  const [page, setPage] = useRememberedState("backups.page", 1);
  const [confirming, setConfirming] = useState(false);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const queryClient = useQueryClient();
  const { data, isPending, isError, error, isFetching } = useBackups(filters, page, PAGE_SIZE);
  const backupNow = useBackupNow();
  const verify = useVerifyBackup();
  const restores = useRestores();
  const startRestore = useStartRestore();
  // The process shown in the panel: the one in progress, or the last one started on this page.
  const [shownId, setShownId] = useState<string | null>(null);
  const processes = restores.data ?? [];
  const inProgress = processes.find((p) => RUNNING.includes(p.status) || p.status === "VERIFIED");
  const shown = inProgress ?? processes.find((p) => p.id === shownId);

  const runRestore = async (backup: Backup) => {
    setNotice(null);
    try {
      const process = await startRestore.mutateAsync(backup.id);
      setShownId(process.id);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      setNotice({ tone: "error", text: message(err, "No fue posible iniciar la restauración.") });
    }
  };

  const set = (field: keyof BackupFilters) => (value: string) => setDraft({ ...draft, [field]: value });
  const search = (event: FormEvent) => {
    event.preventDefault();
    setFilters(draft);
    setPage(1);
  };
  const filtered = Object.values(filters).some(Boolean);
  const message = (err: unknown, fallback: string) => (err instanceof ApiError ? err.message : fallback);

  const runNow = async () => {
    const backup = await backupNow.mutateAsync(undefined);
    setNotice({ tone: "ok", text: `Respaldo generado: ${backup.file_name}.` });
  };

  const runVerify = async (backup: Backup) => {
    setBusyId(backup.id);
    setNotice(null);
    try {
      const result = await verify.mutateAsync(backup.id);
      setNotice(
        result.integrity_status === "VALID"
          ? { tone: "ok", text: `${result.file_name}: verificación exitosa, el respaldo está íntegro.` }
          : { tone: "error", text: `${result.file_name} está corrupto: no coincide con su firma SHA-256.` },
      );
    } catch (err) {
      setNotice({ tone: "error", text: message(err, "No fue posible verificar el respaldo.") });
    } finally {
      setBusyId(null);
    }
  };

  const runDownload = async (backup: Backup) => {
    setBusyId(backup.id);
    setNotice(null);
    try {
      await downloadBackup(backup);
    } catch (err) {
      setNotice({ tone: "error", text: message(err, "No fue posible descargar el respaldo.") });
    } finally {
      setBusyId(null);
      void queryClient.invalidateQueries({ queryKey: ["backups"] }); // its status may have changed
    }
  };

  const backups = data?.results ?? [];

  return (
    <div className="mx-auto max-w-7xl">
      <div className="page-header">
        <div>
          <p className="page-eyebrow"><Link to="/">Inicio</Link> / Respaldos</p>
          <h1 className="page-title">Respaldos</h1>
          <p className="page-description">
            Copias cifradas de la base de datos. Se generan todos los días a las 18:00; la primera de cada mes es
            completa y las demás diferenciales. Antes de restaurar uno, el sistema lo prueba en un entorno aislado.
          </p>
        </div>
        <Button icon="database" onClick={() => setConfirming(true)}>Respaldar ahora</Button>
      </div>

      {notice && (
        <Alert tone={notice.tone === "ok" ? "success" : "danger"} className="mb-4">
          {notice.text}
        </Alert>
      )}

      {shown && <RestorePanel process={shown} onClose={() => setShownId(null)} />}

      <form
        onSubmit={search}
        className="filter-bar"
      >
        <label className="field-label">
          Desde
          <input type="date" className={inputClass} value={draft.created_from}
            onChange={(e) => set("created_from")(e.target.value)} />
        </label>
        <label className="field-label">
          Hasta
          <input type="date" className={inputClass} value={draft.created_to}
            onChange={(e) => set("created_to")(e.target.value)} />
        </label>
        <label className="field-label">
          Tamaño mín. (MB)
          <input type="number" min="0" step="0.001" className={inputClass} value={draft.min_size_mb}
            onChange={(e) => set("min_size_mb")(e.target.value)} />
        </label>
        <label className="field-label">
          Tamaño máx. (MB)
          <input type="number" min="0" step="0.001" className={inputClass} value={draft.max_size_mb}
            onChange={(e) => set("max_size_mb")(e.target.value)} />
        </label>
        <label className="field-label">
          Tipo
          <select className={inputClass} value={draft.backup_type}
            onChange={(e) => set("backup_type")(e.target.value)}>
            <option value="">Todos</option>
            {(Object.keys(BACKUP_TYPE_LABELS) as BackupType[]).map((type) => (
              <option key={type} value={type}>{BACKUP_TYPE_LABELS[type]}</option>
            ))}
          </select>
        </label>
        <label className="field-label">
          Integridad
          <select className={inputClass} value={draft.integrity_status}
            onChange={(e) => set("integrity_status")(e.target.value)}>
            <option value="">Todas</option>
            {(Object.keys(INTEGRITY_LABELS) as IntegrityStatus[]).map((status) => (
              <option key={status} value={status}>{INTEGRITY_LABELS[status]}</option>
            ))}
          </select>
        </label>
        <div className="filter-actions">
          <Button icon="search" type="submit">Buscar</Button>
          <Button icon="undo" variant="secondary" onClick={() => { setDraft(EMPTY); setFilters(EMPTY); setPage(1); }}>
            Limpiar
          </Button>
        </div>
      </form>

      <div className="table-wrap">
        <table className="w-full min-w-[1060px] text-left text-sm">
          <thead className="table-head">
            <tr>
              <th scope="col" className="px-4 py-3">Fecha y hora</th>
              <th scope="col" className="px-4 py-3">Archivo</th>
              <th scope="col" className="px-4 py-3">Tipo</th>
              <th scope="col" className="px-4 py-3 text-right">Tamaño</th>
              <th scope="col" className="px-4 py-3">Integridad (SHA-256)</th>
              <th scope="col" className="px-4 py-3" />
            </tr>
          </thead>
          <tbody className={`transition-opacity duration-(--duration-base) ${isFetching && !isPending ? "opacity-60" : ""}`}>
            {isPending ? (
              <Row><Loading>Cargando los respaldos…</Loading></Row>
            ) : isError ? (
              <Row error>{message(error, "No fue posible cargar los respaldos.")}</Row>
            ) : backups.length === 0 ? (
              <Row>
                {filtered
                  ? "Ningún respaldo cumple los filtros aplicados."
                  : "Todavía no hay respaldos disponibles. El primero se generará hoy a las 18:00, o use «Respaldar ahora»."}
              </Row>
            ) : (
              backups.map((backup) => (
                <tr key={backup.id} className="table-row align-top">
                  <td className="px-4 py-3 whitespace-nowrap">
                    {dateTime.format(new Date(backup.created_at))}
                    <p className="text-xs text-slate-500">
                      {backup.created_by_name ? `Manual · ${backup.created_by_name}` : "Programado"}
                    </p>
                  </td>
                  <td className="px-4 py-3">
                    <p className="font-mono text-xs">{backup.file_name}</p>
                    <p className="text-xs text-slate-500">
                      {backup.kind === "FULL" ? "Completo" : `Diferencial de ${backup.base_file_name ?? "—"}`}
                    </p>
                  </td>
                  <td className="px-4 py-3">{BACKUP_TYPE_LABELS[backup.backup_type]}</td>
                  <td className="px-4 py-3 text-right whitespace-nowrap">
                    {backup.size_mb.toLocaleString("es-CO", { maximumFractionDigits: 3 })} MB
                  </td>
                  <td className="px-4 py-3">
                    <Badge tone={INTEGRITY_TONES[backup.integrity_status]}>
                      {INTEGRITY_LABELS[backup.integrity_status]}
                    </Badge>
                    {backup.last_verified_at && (
                      <p className="mt-1 text-xs text-slate-500">
                        Verificado {dateTime.format(new Date(backup.last_verified_at))}
                      </p>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-2">
                      <Button icon="shield-check" variant="secondary" disabled={busyId === backup.id} onClick={() => runVerify(backup)}>
                        Verificar
                      </Button>
                      <Button icon="download"
                        variant="secondary"
                        disabled={busyId === backup.id || backup.integrity_status === "CORRUPTED"}
                        onClick={() => runDownload(backup)}
                      >
                        Descargar
                      </Button>
                      <Button icon="undo"
                        variant="secondary"
                        disabled={
                          busyId === backup.id ||
                          backup.integrity_status === "CORRUPTED" ||
                          Boolean(inProgress) ||
                          startRestore.isPending
                        }
                        title={inProgress ? "Ya hay una restauración en curso" : undefined}
                        onClick={() => runRestore(backup)}
                      >
                        Restaurar
                      </Button>
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {data && data.count > 0 && (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-sm text-slate-600">
          <span>
            Mostrando {(data.page - 1) * data.page_size + 1}–{Math.min(data.page * data.page_size, data.count)} de{" "}
            {data.count} respaldos
          </span>
          <div className="flex items-center gap-2">
            <Button icon="chevron-left" shortcut="prev-page" variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Anterior</Button>
            <span>Página {data.page} de {data.total_pages}</span>
            <Button iconEnd="chevron-right" shortcut="next-page" variant="secondary" disabled={page >= data.total_pages} onClick={() => setPage(page + 1)}>
              Siguiente
            </Button>
          </div>
        </div>
      )}

      <p className="mt-4 text-xs text-slate-500">
        Los archivos descargados siguen cifrados (AES-256): solo se pueden restaurar con la clave de cifrado, cuya copia
        guarda el Administrador fuera del sistema.
      </p>

      <ConfirmDialog
        open={confirming}
        title="Respaldar ahora"
        confirmLabel="Generar respaldo"
        onConfirm={runNow}
        onClose={() => setConfirming(false)}
      >
        <p>
          Se generará un respaldo cifrado de la base de datos en este momento, con las mismas reglas del respaldo de las
          18:00. Puede tardar unos segundos.
        </p>
      </ConfirmDialog>
    </div>
  );
}

function Row({ error = false, children }: { error?: boolean; children: ReactNode }) {
  return (
    <tr>
      <td colSpan={6} className={`px-4 py-10 text-center ${error ? "text-danger-700" : "text-slate-500"}`}>
        {children}
      </td>
    </tr>
  );
}
