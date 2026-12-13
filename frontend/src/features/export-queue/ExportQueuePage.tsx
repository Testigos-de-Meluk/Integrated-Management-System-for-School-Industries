import { useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type ReactNode } from "react";
import { Link } from "react-router";

import { itemsText } from "@/features/work-orders/format";
import { ApiError } from "@/shared/api/http";
import { formatDateShort } from "@/shared/format";
import { Button } from "@/shared/ui/Button";
import { ConfirmDialog } from "@/shared/ui/ConfirmDialog";

import { BatchesTab } from "./BatchesTab";
import {
  downloadBatch,
  useExportQueue,
  useExportWorkOrders,
  type QueueEntry,
  type QueueFilters,
} from "./api";
import { Loading } from "@/shared/ui/Feedback";
import { useRememberedState } from "@/shared/rememberedState";
import { listSuggestions } from "@/shared/api/suggestions";
import { SuggestInput } from "@/shared/ui/SuggestInput";

const PAGE_SIZE = 20;
const EMPTY: QueueFilters = { created_from: "", created_to: "", customer: "", number: "" };
const inputClass =
  "field";
const dateTime = new Intl.DateTimeFormat("es-CO", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "America/Bogota",
});

type Tab = "queue" | "batches";

/**
 * "Exportación a Odoo" (US 2.31 … US 2.34): the queue of work orders waiting to be exported and the
 * exported batches. Generating the file moves the selected O.T.s to "Registrada en Odoo"; the file
 * is imported by hand in Odoo (Ventas → Pedidos → Importar registros).
 */
export function ExportQueuePage() {
  const [tab, setTab] = useRememberedState<Tab>("exportQueue.tab", "queue");
  // How many wait, next to the tab name (the same unfiltered query as the queue's first page).
  const pending = useExportQueue(EMPTY, 1, PAGE_SIZE).data?.count;

  return (
    <div className="mx-auto max-w-7xl">
      <div className="page-header block">
        <h1 className="page-title">Exportación a Odoo</h1>
      </div>
      <div role="tablist" aria-label="Exportación a Odoo" className="mb-6 flex gap-6 border-b border-slate-200">
        <button type="button" role="tab" id="tab-queue" aria-controls="panel-export" aria-selected={tab === "queue"}
          className="tab" onClick={() => setTab("queue")}>
          Pendientes de exportar{pending !== undefined && ` (${pending})`}
        </button>
        <button type="button" role="tab" id="tab-batches" aria-controls="panel-export" aria-selected={tab === "batches"}
          className="tab" onClick={() => setTab("batches")}>
          Lotes exportados
        </button>
      </div>
      <div key={tab} id="panel-export" role="tabpanel" aria-labelledby={`tab-${tab}`} className="animate-enter">
        {tab === "queue" ? <QueueTab onExported={() => setTab("batches")} /> : <BatchesTab />}
      </div>
    </div>
  );
}

function QueueTab({ onExported }: { onExported: () => void }) {
  const [draft, setDraft] = useRememberedState<QueueFilters>("exportQueue.draft", EMPTY);
  const [filters, setFilters] = useRememberedState<QueueFilters>("exportQueue.filters", EMPTY);
  const [page, setPage] = useRememberedState("exportQueue.page", 1);
  // Kept across pages and filters: the batch is built from several searches (US 2.33).
  const [selected, setSelected] = useState<Map<string, string>>(new Map());
  const { data, isPending, isError, error, isFetching } = useExportQueue(filters, page, PAGE_SIZE);

  const search = (event: FormEvent) => {
    event.preventDefault();
    setFilters(draft);
    setPage(1);
  };
  const set = (field: keyof QueueFilters) => (value: string) => setDraft({ ...draft, [field]: value });
  const filtered = Object.values(filters).some(Boolean);

  const toggle = (entry: QueueEntry) => {
    const next = new Map(selected);
    if (next.has(entry.work_order_id)) next.delete(entry.work_order_id);
    else next.set(entry.work_order_id, entry.number);
    setSelected(next);
  };
  const pageEntries = data?.results ?? [];
  const allOnPage = pageEntries.length > 0 && pageEntries.every((e) => selected.has(e.work_order_id));
  const togglePage = () => {
    const next = new Map(selected);
    pageEntries.forEach((e) => (allOnPage ? next.delete(e.work_order_id) : next.set(e.work_order_id, e.number)));
    setSelected(next);
  };

  const queryClient = useQueryClient();
  const exportOrders = useExportWorkOrders();
  const [confirming, setConfirming] = useState(false);
  const [notice, setNotice] = useState<{ tone: "ok" | "warn"; text: string } | null>(null);

  const generate = async () => {
    let batch;
    try {
      batch = await exportOrders.mutateAsync([...selected.keys()]);
    } catch (err) {
      // Exported or annulled by someone else meanwhile: show the current queue.
      if (err instanceof ApiError && err.status === 409) {
        void queryClient.invalidateQueries({ queryKey: ["export-queue"] });
      }
      throw err;
    }
    setSelected(new Map());
    try {
      await downloadBatch(batch);
      setNotice({
        tone: "ok",
        text: `Se generó ${batch.file_name} con ${batch.work_orders.length} orden(es); ya están «Registrada en Odoo». Impórtelo en Odoo.`,
      });
    } catch {
      setNotice({
        tone: "warn",
        text: `Se generó ${batch.file_name}, pero no se pudo descargar. Descárguelo desde «Lotes exportados».`,
      });
    }
  };


  // Nothing waits and nothing is filtered: a calm empty state instead of filters and a selection bar.
  if (!filtered && data && data.count === 0 && selected.size === 0 && !notice) {
    return (
      <div className="card p-10 text-center">
        <p className="font-medium text-slate-800">No hay órdenes de trabajo pendientes de exportar.</p>
        <p className="mt-1 text-sm text-slate-600">Las O.T. nuevas aparecerán aquí al generarse.</p>
        <Button variant="secondary" className="mt-4" onClick={onExported}>Ver lotes exportados</Button>
      </div>
    );
  }
  return (
    <div>
      {notice && (
        <div
          role="status"
          className={`mb-4 flex flex-wrap items-center justify-between gap-2 rounded-md p-3 text-sm ${
            notice.tone === "ok" ? "bg-success-50 text-success-800" : "bg-warning-50 text-warning-900"
          }`}
        >
          <span>{notice.text}</span>
          <Button variant="secondary" onClick={onExported}>Ver lotes exportados</Button>
        </div>
      )}

      <form
        onSubmit={search}
        className="filter-bar"
      >
        <label className="field-label">
          Generada desde
          <input type="date" className={inputClass} value={draft.created_from}
            onChange={(e) => set("created_from")(e.target.value)} />
        </label>
        <label className="field-label">
          Generada hasta
          <input type="date" className={inputClass} value={draft.created_to}
            onChange={(e) => set("created_to")(e.target.value)} />
        </label>
        <label className="field-label">
          Cliente
          <SuggestInput source="exportQueue.customer" placeholder="Nombre o NIT" value={draft.customer}
            suggest={listSuggestions<QueueEntry>("/accounting-export/queue/", "customer", (r) => [r.customer_name, r.customer_tax_id])}
            onValueChange={(value) => setDraft({ ...draft, customer: value })} />
        </label>
        <label className="field-label">
          Número de O.T.
          <SuggestInput source="exportQueue.number" placeholder="OT-…" value={draft.number}
            suggest={listSuggestions<QueueEntry>("/accounting-export/queue/", "number", (r) => r.number)}
            onValueChange={(value) => setDraft({ ...draft, number: value })} />
        </label>
        <div className="filter-actions">
          <Button type="submit" variant="secondary">Buscar</Button>
          <Button variant="ghost" onClick={() => { setDraft(EMPTY); setFilters(EMPTY); setPage(1); }}>
            Limpiar
          </Button>
        </div>
      </form>

      <div className="mb-3 flex flex-wrap items-center justify-between gap-3 card p-3 text-sm">
        <span>
          {selected.size === 0
            ? "Ninguna orden seleccionada."
            : `${selected.size} ${selected.size === 1 ? "orden seleccionada" : "órdenes seleccionadas"}: ${[...selected.values()].join(", ")}`}
        </span>
        <div className="flex items-center gap-2">
          {selected.size > 0 && (
            <Button variant="secondary" onClick={() => setSelected(new Map())}>Quitar selección</Button>
          )}
          <Button icon="file-spreadsheet" disabled={selected.size === 0} onClick={() => setConfirming(true)}>
            Generar archivo para Odoo
          </Button>
        </div>
      </div>

      <ConfirmDialog
        open={confirming}
        title="Generar archivo para Odoo"
        confirmLabel="Generar y descargar"
        onConfirm={generate}
        onClose={() => setConfirming(false)}
      >
        <p>
          Se generará un archivo con {selected.size} {selected.size === 1 ? "orden" : "órdenes"} de trabajo:{" "}
          <span className="font-mono text-xs">{[...selected.values()].join(", ")}</span>.
        </p>
        <p className="mt-2">
          Quedarán como «Registrada en Odoo», saldrán de la cola y ya no se podrán editar. Luego importe el archivo en
          Odoo (Ventas → Pedidos → Importar registros).
        </p>
      </ConfirmDialog>

      <div className="table-wrap">
        <table className="w-full min-w-[900px] text-left text-sm">
          <thead className="table-head">
            <tr>
              <th scope="col" className="w-10 px-4 py-3">
                <input type="checkbox" aria-label="Seleccionar todas las de esta página"
                  checked={allOnPage} onChange={togglePage} disabled={pageEntries.length === 0} />
              </th>
              <th scope="col" className="px-4 py-3">Orden de trabajo</th>
              <th scope="col" className="px-4 py-3">Generada</th>
              <th scope="col" className="px-4 py-3">Cliente</th>
              <th scope="col" className="px-4 py-3">Productos</th>
              <th scope="col" className="px-4 py-3">Entrega acordada</th>
            </tr>
          </thead>
          <tbody className={`transition-opacity duration-(--duration-base) ${isFetching && !isPending ? "opacity-60" : ""}`}>
            {isPending ? (
              <Message><Loading>Cargando la cola de exportación…</Loading></Message>
            ) : isError ? (
              <Message tone="error">
                {error instanceof ApiError ? error.message : "No fue posible cargar la cola de exportación."}
              </Message>
            ) : pageEntries.length === 0 ? (
              <Message>
                {filtered
                  ? "No se encontraron órdenes con los filtros aplicados."
                  : "No hay órdenes de trabajo pendientes de exportar."}
              </Message>
            ) : (
              pageEntries.map((entry) => (
                <tr key={entry.work_order_id} className="table-row align-top">
                  <td className="px-4 py-3">
                    <input type="checkbox" aria-label={`Seleccionar ${entry.number}`}
                      checked={selected.has(entry.work_order_id)} onChange={() => toggle(entry)} />
                  </td>
                  <td className="px-4 py-3">
                    <Link to={`/ordenes-trabajo/${entry.work_order_id}`} className="font-mono text-xs text-accent-700 hover:underline">
                      {entry.number}
                    </Link>
                    <p className="font-mono text-xs text-slate-500">{entry.quotation_number}</p>
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap">{dateTime.format(new Date(entry.created_at))}</td>
                  <td className="px-4 py-3">
                    <p className="font-medium">{entry.customer_name}</p>
                    <p className="text-xs text-slate-500">{entry.customer_tax_id}</p>
                  </td>
                  <td className="px-4 py-3 text-slate-700">{itemsText(entry.items)}</td>
                  <td className="px-4 py-3 whitespace-nowrap">{formatDateShort(entry.agreed_delivery_date)}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {data && data.count > 0 && (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-sm text-slate-600">
          <span>
            Mostrando {(data.page - 1) * data.page_size + 1}–
            {Math.min(data.page * data.page_size, data.count)} de {data.count} órdenes pendientes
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
    </div>
  );
}

function Message({ tone = "info", children }: { tone?: "info" | "error"; children: ReactNode }) {
  return (
    <tr>
      <td colSpan={6} className={`px-4 py-10 text-center ${tone === "error" ? "text-danger-700" : "text-slate-500"}`}>
        {children}
      </td>
    </tr>
  );
}
