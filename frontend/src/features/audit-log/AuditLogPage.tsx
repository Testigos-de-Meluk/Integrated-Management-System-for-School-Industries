import { useState, type FormEvent, type ReactNode } from "react";
import { Link } from "react-router";

import { ApiError } from "@/shared/api/http";
import { Button } from "@/shared/ui/Button";

import {
  entityLink,
  exportAuditLog,
  useAuditDetail,
  useAuditEntries,
  useAuditOptions,
  type AuditEntry,
  type AuditFilters,
} from "./api";
import { Alert, Badge, Loading } from "@/shared/ui/Feedback";
import { useRememberedState } from "@/shared/rememberedState";
import { entityAfterAction } from "@/shared/auditText";
import { Modal } from "@/shared/ui/Modal";

const dateTime = new Intl.DateTimeFormat("es-CO", {
  dateStyle: "medium",
  timeStyle: "medium",
  timeZone: "America/Bogota",
});
const inputClass =
  "field";

function bogotaToday(offsetDays = 0): string {
  const day = new Date(Date.now() + offsetDays * 86_400_000);
  return new Intl.DateTimeFormat("en-CA", { timeZone: "America/Bogota" }).format(day); // YYYY-MM-DD
}

const initial = (): AuditFilters => ({
  occurred_from: bogotaToday(-6),
  occurred_to: bogotaToday(),
  user_id: "",
  action: "",
  entity_type: "",
  result: "",
  text: "",
});

/**
 * "Bitácora de actividad" (NFR-08-01): the insert-only audit log, read-only for everyone. Opens on
 * the last 7 days. Viewing is not audited; the Excel export is.
 */
export function AuditLogPage() {
  const [draft, setDraft] = useRememberedState<AuditFilters>("auditLog.draft", initial);
  const [filters, setFilters] = useRememberedState<AuditFilters>("auditLog.filters", initial);
  const [page, setPage] = useRememberedState("auditLog.page", 1);
  const [selected, setSelected] = useState<string | null>(null);
  const [exporting, setExporting] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const options = useAuditOptions();
  const entries = useAuditEntries(filters, page);
  const rows = entries.data?.results ?? [];

  const set = (field: keyof AuditFilters) => (value: string) => setDraft({ ...draft, [field]: value });
  const search = (event: FormEvent) => {
    event.preventDefault();
    setFilters(draft);
    setPage(1);
    setSelected(null);
  };
  const runExport = async () => {
    setExporting(true);
    setNotice(null);
    try {
      await exportAuditLog(filters);
    } catch (err) {
      setNotice(err instanceof ApiError ? err.message : "No fue posible exportar la bitácora.");
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="mx-auto max-w-7xl">
      <div className="page-header">
        <div>
          <h1 className="page-title">Bitácora de actividad</h1>
        </div>
        <Button icon="file-spreadsheet" variant="secondary" disabled={exporting || entries.data?.count === 0} onClick={runExport}>
          {exporting ? "Exportando…" : "Exportar a Excel"}
        </Button>
      </div>
      {notice && <Alert tone="danger" className="mb-4">{notice}</Alert>}

      <form onSubmit={search} className="filter-bar">
        <label className="field-label">
          Desde
          <input type="date" className={inputClass} value={draft.occurred_from} onChange={(e) => set("occurred_from")(e.target.value)} />
        </label>
        <label className="field-label">
          Hasta
          <input type="date" className={inputClass} value={draft.occurred_to} onChange={(e) => set("occurred_to")(e.target.value)} />
        </label>
        <label className="field-label">
          Actor
          <select className={inputClass} value={draft.user_id} onChange={(e) => set("user_id")(e.target.value)}>
            <option value="">Todos</option>
            {options.data?.users.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </select>
        </label>
        <label className="field-label">
          Acción
          <select className={inputClass} value={draft.action} onChange={(e) => set("action")(e.target.value)}>
            <option value="">Todas</option>
            {options.data?.actions.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </select>
        </label>
        <label className="field-label">
          Módulo o entidad
          <select className={inputClass} value={draft.entity_type} onChange={(e) => set("entity_type")(e.target.value)}>
            <option value="">Todos</option>
            {options.data?.entity_types.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </select>
        </label>
        <label className="field-label">
          Resultado
          <select className={inputClass} value={draft.result} onChange={(e) => set("result")(e.target.value)}>
            <option value="">Todos</option>
            <option value="SUCCESS">Éxito</option>
            <option value="FAILURE">Fallo</option>
          </select>
        </label>
        <label className="field-label filter-wide">
          Buscar
          <input placeholder="COT-…, OT-…, archivo, correo, motivo" className={inputClass} value={draft.text}
            onChange={(e) => set("text")(e.target.value)} />
        </label>
        <div className="filter-actions">
          <Button type="submit" variant="secondary">Buscar</Button>
          <Button variant="ghost" onClick={() => { const fresh = initial(); setDraft(fresh); setFilters(fresh); setPage(1); setSelected(null); }}>
            Limpiar
          </Button>
        </div>
      </form>

      {selected && <EntryDetail id={selected} onClose={() => setSelected(null)} />}

      <div className="table-wrap">
        <table className="w-full min-w-[960px] text-left text-sm">
          <thead className="table-head">
            <tr>
              <th scope="col" className="px-4 py-3">Fecha y hora</th>
              <th scope="col" className="px-4 py-3">Actor</th>
              <th scope="col" className="px-4 py-3">Acción y entidad</th>
              <th scope="col" className="px-4 py-3">Motivo</th>
              <th scope="col" className="px-4 py-3">Resultado</th>
              <th scope="col" className="px-4 py-3"><span className="sr-only">Acciones</span></th>
            </tr>
          </thead>
          <tbody className={entries.isFetching && !entries.isPending ? "opacity-60" : ""}>
            {entries.isPending ? (
              <Row><Loading>Cargando la bitácora…</Loading></Row>
            ) : entries.isError ? (
              <Row error>{entries.error instanceof ApiError ? entries.error.message : "No fue posible cargar la bitácora."}</Row>
            ) : rows.length === 0 ? (
              <Row>No hay registros con los filtros aplicados.</Row>
            ) : (
              rows.map((entry) => (
                <tr key={entry.id} onClick={() => setSelected(entry.id)}
                  className={`cursor-pointer border-t border-slate-100 align-top hover:bg-slate-50 ${entry.id === selected ? "bg-slate-50" : ""}`}>
                  <td className="px-4 py-3 whitespace-nowrap">{dateTime.format(new Date(entry.occurred_at))}</td>
                  <td className="px-4 py-3"><ActorCell entry={entry} /></td>
                  <td className="px-4 py-3">
                    <p className="font-medium">{entry.action_label}</p>
                    <p className="text-xs text-slate-500">
                      {[entityAfterAction(entry.action_label, entry.entity_label), entry.reference].filter(Boolean).join(" · ")}
                    </p>
                  </td>
                  <td className="max-w-xs px-4 py-3 text-slate-700">{entry.reason || <span className="text-slate-500">—</span>}</td>
                  <td className="px-4 py-3">
                    <Badge tone={entry.result === "FAILURE" ? "danger" : "success"}>{entry.result_label}</Badge>
                  </td>
                  <td className="px-4 py-3 text-right">
                    {/* The whole row opens the detail too; the button says so and works with the keyboard. */}
                    <Button size="sm" variant="secondary"
                      onClick={(e) => { e.stopPropagation(); setSelected(entry.id); }}>
                      Ver detalle
                    </Button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {entries.data && entries.data.count > 0 && (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-sm text-slate-600">
          <span>{entries.data.count} registros</span>
          {entries.data.total_pages > 1 && (
            <div className="flex items-center gap-2">
              <Button shortcut="prev-page" variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Anterior</Button>
              <span>Página {entries.data.page} de {entries.data.total_pages}</span>
              <Button shortcut="next-page" variant="secondary" disabled={page >= entries.data.total_pages} onClick={() => setPage(page + 1)}>
                Siguiente
              </Button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function ActorCell({ entry }: { entry: AuditEntry }) {
  return (
    <>
      <p>{entry.actor_name}</p>
      <p className="text-xs text-slate-500">{entry.actor_type_label}</p>
      {entry.targeted_account && (
        <p className="mt-1 text-xs text-warning-800" title="El intento se hizo sobre esta cuenta; no prueba que su dueño lo haya hecho.">
          Cuenta afectada, no necesariamente quien lo intentó
        </p>
      )}
    </>
  );
}

function EntryDetail({ id, onClose }: { id: string; onClose: () => void }) {
  const detail = useAuditDetail(id);
  if (detail.isPending) return <Panel title="Detalle de la actividad" onClose={onClose}>Cargando el detalle…</Panel>;
  if (detail.isError || !detail.data) {
    return <Panel title="Detalle de la actividad" onClose={onClose}>No fue posible cargar el detalle.</Panel>;
  }
  const { entry, source_ip, actor_label, old_values, new_values } = detail.data;
  const link = entry.entity_id && entry.entity_id !== "-" ? entityLink(entry, new_values ?? old_values) : null;
  const keys = Array.from(new Set([...Object.keys(old_values ?? {}), ...Object.keys(new_values ?? {})]));

  return (
    <Panel
      title={[entry.action_label, entityAfterAction(entry.action_label, entry.entity_label), entry.reference].filter(Boolean).join(" · ")}
      onClose={onClose}
    >
      <dl className=" grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2 lg:grid-cols-3">
        <Field label="Fecha y hora">{dateTime.format(new Date(entry.occurred_at))} (Bogotá)</Field>
        <Field label="Actor">{entry.user_id ? `${entry.actor_name} · ${entry.actor_type_label}` : entry.actor_name}</Field>
        <Field label="Etiqueta registrada">{actor_label || "—"}</Field>
        <Field label="IP de origen">{source_ip || "—"}</Field>
        <Field label="Resultado">{entry.result_label}</Field>
        <Field label="Id de la entidad"><span className="font-mono text-xs break-all">{entry.entity_id}</span></Field>
      </dl>
      {entry.reason && <p className="mt-3 text-sm"><span className="text-slate-500">Motivo:</span> {entry.reason}</p>}
      {entry.targeted_account && (
        <Alert tone="warning" role="none" className="mt-3">
          En intentos fallidos y bloqueos, el usuario indicado es la cuenta afectada. Esto no prueba que su dueño haya
          hecho el intento.
        </Alert>
      )}
      {keys.length > 0 && (
        <table className="mt-4 w-full text-left text-sm">
          <thead className="text-left text-xs font-semibold tracking-wide text-slate-600 uppercase">
            <tr><th scope="col" className="py-2 pr-4">Campo</th><th scope="col" className="py-2 pr-4">Antes</th><th scope="col" className="py-2">Después</th></tr>
          </thead>
          <tbody>
            {keys.map((key) => {
              const before = format(old_values?.[key]);
              const after = format(new_values?.[key]);
              return (
                <tr key={key} className={`border-t border-slate-100 align-top ${before !== after && old_values ? "bg-warning-50/50" : ""}`}>
                  <td className="py-2 pr-4 font-mono text-xs">{key}</td>
                  <td className="py-2 pr-4 text-xs break-all text-slate-600">{old_values ? before : "—"}</td>
                  <td className="py-2 text-xs break-all">{new_values ? after : "—"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
      {link && (
        <p className="mt-4 text-sm">
          <Link to={link} className="text-accent-700 hover:underline">Abrir el registro relacionado</Link>
        </p>
      )}
    </Panel>
  );
}

function format(value: unknown): string {
  if (value === undefined) return "";
  if (value === null) return "—";
  return typeof value === "string" ? value : JSON.stringify(value);
}

/** The detail of an entry, in a dialog: the table behind keeps its scroll and the row stays marked. */
function Panel({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  return (
    <Modal open title={title} size="xl" onClose={onClose}>
      {children}
    </Modal>
  );
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-slate-500">{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

function Row({ error = false, children }: { error?: boolean; children: ReactNode }) {
  return (
    <tr>
      <td colSpan={6} className={`px-4 py-10 text-center ${error ? "text-danger-700" : "text-slate-500"}`}>{children}</td>
    </tr>
  );
}
