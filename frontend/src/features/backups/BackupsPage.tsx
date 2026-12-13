import { useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type ReactNode } from "react";

import { ApiError } from "@/shared/api/http";
import { Button } from "@/shared/ui/Button";
import { ConfirmDialog } from "@/shared/ui/ConfirmDialog";
import { Menu } from "@/shared/ui/Menu";
import { Modal } from "@/shared/ui/Modal";
import { formatFileSize } from "@/shared/format";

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

/** "32" KB → "0.03125" MB for the API (binary units, like `size_mb`); empty stays empty. */
function kbToMb(kb: string | undefined): string {
  return kb ? String(Number(kb) / 1024) : "";
}

/** The date and time in a backup's file name (IMSI-respaldo-YYYYMMDD-HHMMSS-…, Bogotá), or null. */
function fileDate(fileName: string | null): Date | null {
  const match = fileName?.match(/(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})(\d{2})/);
  if (!match) return null;
  const [, y, mo, d, h, mi, se] = match;
  return new Date(`${y}-${mo}-${d}T${h}:${mi}:${se}-05:00`);
}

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
  const [verifyingId, setVerifyingId] = useState<string | null>(null);
  // Restoring starts from a dialog that says what will happen (Nielsen #5): never from one click.
  const [restoreTarget, setRestoreTarget] = useState<Backup | null>(null);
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
  // The restoration lives in a dialog (critical action, focus kept on it). Closed while it runs, a
  // banner offers to open it again.
  const [restoreOpen, setRestoreOpen] = useState(false);

  const runRestore = async (backup: Backup) => {
    setNotice(null);
    try {
      const process = await startRestore.mutateAsync(backup.id);
      setShownId(process.id);
      setRestoreOpen(true);
    } catch (err) {
      setNotice({ tone: "error", text: message(err, "No fue posible iniciar la restauración.") });
    }
  };

  const set = (field: keyof BackupFilters) => (value: string) => setDraft({ ...draft, [field]: value });
  const search = (event: FormEvent) => {
    event.preventDefault();
    // The size filters are typed in KB (backups weigh kilobytes); the API counts in MB.
    setFilters({ ...draft, min_size_mb: kbToMb(draft.min_size_mb), max_size_mb: kbToMb(draft.max_size_mb) });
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
    setVerifyingId(backup.id);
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
      setVerifyingId(null);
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
          <h1 className="page-title">Respaldos</h1>
          <p className="page-description">Automáticos a las 18:00, o al encender el equipo si estaba apagado.</p>
        </div>
        <Button icon="database" onClick={() => setConfirming(true)}>Respaldar ahora</Button>
      </div>

      {notice && (
        <Alert tone={notice.tone === "ok" ? "success" : "danger"} className="mb-4">
          {notice.text}
        </Alert>
      )}

      {inProgress && !restoreOpen && (
        <Alert tone="warning" className="mb-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>Hay una restauración en curso de {inProgress.backup_file_name}.</span>
            <Button size="sm" variant="secondary" onClick={() => setRestoreOpen(true)}>Continuar restauración</Button>
          </div>
        </Alert>
      )}
      {shown && (
        <Modal
          open={restoreOpen}
          title="Restauración de respaldo"
          size="lg"
          onClose={() => {
            setRestoreOpen(false);
            if (!inProgress) setShownId(null);
          }}
        >
          <RestorePanel process={shown} />
        </Modal>
      )}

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
          Tamaño mín. (KB)
          <input type="number" min="0" step="1" className={inputClass} value={draft.min_size_mb}
            onChange={(e) => set("min_size_mb")(e.target.value)} />
        </label>
        <label className="field-label">
          Tamaño máx. (KB)
          <input type="number" min="0" step="1" className={inputClass} value={draft.max_size_mb}
            onChange={(e) => set("max_size_mb")(e.target.value)} />
        </label>
        <label className="field-label">
          Retención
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
          <Button type="submit" variant="secondary">Buscar</Button>
          <Button variant="ghost" onClick={() => { setDraft(EMPTY); setFilters(EMPTY); setPage(1); }}>
            Limpiar
          </Button>
        </div>
      </form>

      <div className="table-wrap">
        <table className="w-full min-w-[900px] text-left text-sm">
          <thead className="table-head">
            <tr>
              <th scope="col" className="px-4 py-3">Fecha y origen</th>
              <th scope="col" className="px-4 py-3">Respaldo</th>
              <th scope="col" className="w-24 px-4 py-3 text-right">Tamaño</th>
              <th scope="col" className="px-4 py-3">Integridad</th>
              <th scope="col" className="px-4 py-3"><span className="sr-only">Acciones</span></th>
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
              backups.map((backup) => {
                const corrupted = backup.integrity_status === "CORRUPTED";
                const busy = busyId === backup.id;
                const baseDate = backup.kind === "FULL" ? null : fileDate(backup.base_file_name);
                return (
                  <tr key={backup.id} className="table-row align-top">
                    <td className="px-4 py-3 whitespace-nowrap">
                      {dateTime.format(new Date(backup.created_at))}
                      <p className="text-xs text-slate-600">
                        {backup.created_by_name ? `Manual · ${backup.created_by_name}` : "Programado"}
                      </p>
                    </td>
                    {/* Two lines: kind and retention, then the base of a differential. The technical file
                        name is in the tooltip and for screen readers (it repeats the date of the row). */}
                    <td className="px-4 py-3" title={backup.file_name}>
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge tone={backup.kind === "FULL" ? "accent" : "neutral"}>
                          {backup.kind === "FULL" ? "Completo" : "Diferencial"}
                        </Badge>
                        <span className="text-xs text-slate-600">{BACKUP_TYPE_LABELS[backup.backup_type]}</span>
                      </div>
                      {backup.kind !== "FULL" && (
                        <p className="mt-1 text-xs text-slate-600" title={backup.base_file_name ?? undefined}>
                          Base: {baseDate ? dateTime.format(baseDate) : backup.base_file_name ?? "—"}
                        </p>
                      )}
                      <span className="sr-only">{backup.file_name}</span>
                    </td>
                    <td className="px-4 py-3 text-right whitespace-nowrap tabular-nums">{formatFileSize(backup.size_mb)}</td>
                    <td className="px-4 py-3">
                      {busy && verifyingId === backup.id ? (
                        <Badge tone="warning">Verificando…</Badge>
                      ) : (
                        <Badge tone={INTEGRITY_TONES[backup.integrity_status]}>
                          {INTEGRITY_LABELS[backup.integrity_status]}
                        </Badge>
                      )}
                      <p className="mt-1 text-xs text-slate-600">
                        {backup.last_verified_at
                          ? `SHA-256 verificado el ${dateTime.format(new Date(backup.last_verified_at))}`
                          : "SHA-256 aún sin verificar"}
                      </p>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center justify-end gap-1">
                        {/* Icon only in rows: the download arrow is universal and the row is narrow (guide, "Buttons"). */}
                        <Button
                          variant="ghost"
                          size="sm"
                          icon="download"
                          aria-label={`Descargar ${backup.file_name}`}
                          title={corrupted ? "No se descarga un respaldo corrupto" : "Descargar el archivo cifrado (.enc)"}
                          disabled={busy || corrupted}
                          onClick={() => runDownload(backup)}
                          className="w-8 px-0!"
                        />
                        <Menu
                          label={`Más acciones de ${backup.file_name}`}
                          items={[
                            { label: "Verificar integridad ahora", disabled: busy, onSelect: () => runVerify(backup) },
                            "separator",
                            {
                              label: "Restaurar…",
                              danger: true,
                              disabled: busy || corrupted || Boolean(inProgress) || startRestore.isPending,
                              hint: corrupted
                                ? "Un respaldo corrupto no se puede restaurar"
                                : inProgress
                                  ? "Ya hay una restauración en curso"
                                  : undefined,
                              onSelect: () => setRestoreTarget(backup),
                            },
                          ]}
                        />
                      </div>
                    </td>
                  </tr>
                );
              })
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
          {data.total_pages > 1 && (
            <div className="flex items-center gap-2">
              <Button shortcut="prev-page" variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Anterior</Button>
              <span>Página {data.page} de {data.total_pages}</span>
              <Button shortcut="next-page" variant="secondary" disabled={page >= data.total_pages} onClick={() => setPage(page + 1)}>
                Siguiente
              </Button>
            </div>
          )}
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

      <ConfirmDialog
        open={restoreTarget !== null}
        title="Restaurar respaldo"
        confirmLabel="Probar el respaldo"
        danger
        onConfirm={async () => {
          if (restoreTarget) await runRestore(restoreTarget);
        }}
        onClose={() => setRestoreTarget(null)}
      >
        {restoreTarget && (
          <>
            <p>
              Respaldo del <strong>{dateTime.format(new Date(restoreTarget.created_at))}</strong>
              {restoreTarget.kind === "FULL" ? " (completo)." : " (diferencial: se reconstruye junto con su respaldo base)."}
            </p>
            <ol className="mt-3 list-decimal space-y-1 pl-6">
              <li>Primero se prueba en un entorno aislado; el sistema en uso no cambia durante la prueba.</li>
              <li>Si la prueba sale bien, usted confirma escribiendo RESTAURAR.</li>
              <li>Al restaurar, los datos actuales se reemplazan por los del respaldo y todas las sesiones se cierran.</li>
            </ol>
          </>
        )}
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
