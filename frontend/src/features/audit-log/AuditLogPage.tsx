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

const dateTime = new Intl.DateTimeFormat("es-CO", {
  dateStyle: "medium",
  timeStyle: "medium",
  timeZone: "America/Bogota",
});
const inputClass =
  "w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-slate-500";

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
  const [draft, setDraft] = useState<AuditFilters>(initial);
  const [filters, setFilters] = useState<AuditFilters>(initial);
  const [page, setPage] = useState(1);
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
      <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm text-slate-500">Inicio / Bitácora</p>
          <h1 className="text-2xl font-semibold">Bitácora de actividad</h1>
          <p className="text-sm text-slate-600">
            Quién hizo qué, cuándo y con qué resultado. Solo lectura: nadie puede modificar ni eliminar sus registros.
          </p>
        </div>
        <Button variant="secondary" disabled={exporting || entries.data?.count === 0} onClick={runExport}>
          {exporting ? "Exportando…" : "Exportar a Excel"}
        </Button>
      </div>
      {notice && <p role="alert" className="mb-4 rounded-md bg-red-50 p-3 text-sm text-red-800">{notice}</p>}

      <form onSubmit={search} className="mb-4 grid gap-3 rounded-lg border border-slate-200 bg-white p-4 sm:grid-cols-2 lg:grid-cols-4">
        <label className="text-xs text-slate-600">
          Desde
          <input type="date" className={inputClass} value={draft.occurred_from} onChange={(e) => set("occurred_from")(e.target.value)} />
        </label>
        <label className="text-xs text-slate-600">
          Hasta
          <input type="date" className={inputClass} value={draft.occurred_to} onChange={(e) => set("occurred_to")(e.target.value)} />
        </label>
        <label className="text-xs text-slate-600">
          Usuario
          <select className={inputClass} value={draft.user_id} onChange={(e) => set("user_id")(e.target.value)}>
            <option value="">Todos</option>
            {options.data?.users.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </select>
        </label>
        <label className="text-xs text-slate-600">
          Acción
          <select className={inputClass} value={draft.action} onChange={(e) => set("action")(e.target.value)}>
            <option value="">Todas</option>
            {options.data?.actions.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </select>
        </label>
        <label className="text-xs text-slate-600">
          Módulo o entidad
          <select className={inputClass} value={draft.entity_type} onChange={(e) => set("entity_type")(e.target.value)}>
            <option value="">Todos</option>
            {options.data?.entity_types.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </select>
        </label>
        <label className="text-xs text-slate-600">
          Resultado
          <select className={inputClass} value={draft.result} onChange={(e) => set("result")(e.target.value)}>
            <option value="">Todos</option>
            <option value="SUCCESS">Éxito</option>
            <option value="FAILURE">Fallo</option>
          </select>
        </label>
        <label className="text-xs text-slate-600">
          Buscar
          <input placeholder="COT-…, OT-…, archivo, correo, motivo" className={inputClass} value={draft.text}
            onChange={(e) => set("text")(e.target.value)} />
        </label>
        <div className="flex items-end gap-2">
          <Button type="submit" className="flex-1">Buscar</Button>
          <Button variant="secondary" onClick={() => { const fresh = initial(); setDraft(fresh); setFilters(fresh); setPage(1); setSelected(null); }}>
            Limpiar
          </Button>
        </div>
      </form>

      {selected && <EntryDetail id={selected} onClose={() => setSelected(null)} />}

      <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
        <table className="w-full min-w-[960px] text-left text-sm">
          <thead className="bg-slate-100 text-xs tracking-wide text-slate-600 uppercase">
            <tr>
              <th className="px-4 py-3">Fecha y hora</th>
              <th className="px-4 py-3">Actor</th>
              <th className="px-4 py-3">Acción y entidad</th>
              <th className="px-4 py-3">Motivo</th>
              <th className="px-4 py-3">Resultado</th>
            </tr>
          </thead>
          <tbody className={entries.isFetching && !entries.isPending ? "opacity-60" : ""}>
            {entries.isPending ? (
              <Row>Cargando la bitácora…</Row>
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
                      {entry.entity_label}{entry.reference && ` · ${entry.reference}`}
                    </p>
                  </td>
                  <td className="max-w-xs px-4 py-3 text-slate-700">{entry.reason || <span className="text-slate-500">—</span>}</td>
                  <td className="px-4 py-3">
                    <span className={`rounded-full px-2 py-0.5 text-xs ${entry.result === "FAILURE" ? "bg-red-50 text-red-800" : "bg-green-50 text-green-800"}`}>
                      {entry.result_label}
                    </span>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {entries.data && entries.data.count > 0 && (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-sm text-slate-600">
          <span>{entries.data.count} registros. Seleccione uno para ver el detalle.</span>
          <div className="flex items-center gap-2">
            <Button variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Anterior</Button>
            <span>Página {entries.data.page} de {entries.data.total_pages}</span>
            <Button variant="secondary" disabled={page >= entries.data.total_pages} onClick={() => setPage(page + 1)}>
              Siguiente
            </Button>
          </div>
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
        <p className="mt-1 text-xs text-amber-800" title="El intento se hizo sobre esta cuenta; no prueba que su dueño lo haya hecho.">
          Cuenta afectada, no necesariamente quien lo intentó
        </p>
      )}
    </>
  );
}

function EntryDetail({ id, onClose }: { id: string; onClose: () => void }) {
  const detail = useAuditDetail(id);
  if (detail.isPending) return <Panel onClose={onClose}>Cargando el detalle…</Panel>;
  if (detail.isError || !detail.data) return <Panel onClose={onClose}>No fue posible cargar el detalle.</Panel>;
  const { entry, source_ip, actor_label, old_values, new_values } = detail.data;
  const link = entry.entity_id && entry.entity_id !== "-" ? entityLink(entry, new_values ?? old_values) : null;
  const keys = Array.from(new Set([...Object.keys(old_values ?? {}), ...Object.keys(new_values ?? {})]));

  return (
    <Panel onClose={onClose}>
      <h2 className="text-base font-semibold">
        {entry.action_label} · {entry.entity_label}{entry.reference && ` ${entry.reference}`}
      </h2>
      <dl className="mt-3 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2 lg:grid-cols-3">
        <Field label="Fecha y hora">{dateTime.format(new Date(entry.occurred_at))} (Bogotá)</Field>
        <Field label="Actor">{entry.user_id ? `${entry.actor_name} · ${entry.actor_type_label}` : entry.actor_name}</Field>
        <Field label="Etiqueta registrada">{actor_label || "—"}</Field>
        <Field label="IP de origen">{source_ip || "—"}</Field>
        <Field label="Resultado">{entry.result_label}</Field>
        <Field label="Id de la entidad"><span className="font-mono text-xs break-all">{entry.entity_id}</span></Field>
      </dl>
      {entry.reason && <p className="mt-3 text-sm"><span className="text-slate-500">Motivo:</span> {entry.reason}</p>}
      {entry.targeted_account && (
        <p className="mt-3 rounded-md bg-amber-50 p-3 text-sm text-amber-900">
          En intentos fallidos y bloqueos, el usuario indicado es la cuenta afectada. Esto no prueba que su dueño haya
          hecho el intento.
        </p>
      )}
      {keys.length > 0 && (
        <table className="mt-4 w-full text-left text-sm">
          <thead className="text-xs tracking-wide text-slate-500 uppercase">
            <tr><th className="py-2 pr-4">Campo</th><th className="py-2 pr-4">Antes</th><th className="py-2">Después</th></tr>
          </thead>
          <tbody>
            {keys.map((key) => {
              const before = format(old_values?.[key]);
              const after = format(new_values?.[key]);
              return (
                <tr key={key} className={`border-t border-slate-100 align-top ${before !== after && old_values ? "bg-amber-50/50" : ""}`}>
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
          <Link to={link} className="text-red-700 hover:underline">Abrir el registro relacionado →</Link>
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

function Panel({ onClose, children }: { onClose: () => void; children: ReactNode }) {
  return (
    <section className="mb-4 rounded-lg border border-slate-300 bg-white p-5 shadow-sm">
      <div className="float-right">
        <Button variant="secondary" onClick={onClose}>Cerrar</Button>
      </div>
      {children}
    </section>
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
      <td colSpan={5} className={`px-4 py-10 text-center ${error ? "text-red-700" : "text-slate-500"}`}>{children}</td>
    </tr>
  );
}
