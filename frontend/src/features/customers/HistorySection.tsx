import { useState } from "react";
import { Link } from "react-router";

import { QUOTATION_STATUS_LABELS, type QuotationStatus } from "@/features/quotations/api";
import { WORK_ORDER_STATUS_LABELS, type WorkOrderStatus } from "@/features/work-orders/api";
import { hasPermission, useSession } from "@/shared/auth/session";
import { Button } from "@/shared/ui/Button";

import { useCustomerHistory, type HistoryType } from "./api";
import { Loading } from "@/shared/ui/Feedback";

const dateFormat = new Intl.DateTimeFormat("es-CO", { dateStyle: "medium", timeZone: "America/Bogota" });

const TABS: { type: HistoryType; label: string; empty: string }[] = [
  { type: "QUOTATION", label: "Cotizaciones", empty: "Este cliente aún no tiene cotizaciones." },
  { type: "WORK_ORDER", label: "Órdenes de trabajo", empty: "Este cliente aún no tiene órdenes de trabajo." },
];

/** 360° history (US 2.20): quotations and work orders in two tabs, each with its own pages. */
export function HistorySection({ customerId }: { customerId: string }) {
  const [type, setType] = useState<HistoryType>("QUOTATION");
  const [pages, setPages] = useState<Record<HistoryType, number>>({ QUOTATION: 1, WORK_ORDER: 1 });
  const page = pages[type];
  const history = useCustomerHistory(customerId, type, page);
  const { user } = useSession();
  // Links only where the user can open the document (the backend enforces it anyway).
  const canOpen =
    type === "QUOTATION" ? hasPermission(user, "QUOTATION_MANAGE") : hasPermission(user, "WORK_ORDER_MANAGE");
  const tab = TABS.find((t) => t.type === type)!;
  const setPage = (next: number) => setPages({ ...pages, [type]: next });

  const statusLabel = (status: string) =>
    type === "QUOTATION"
      ? (QUOTATION_STATUS_LABELS[status as QuotationStatus] ?? status)
      : (WORK_ORDER_STATUS_LABELS[status as WorkOrderStatus] ?? status);
  const linkTo = (id: string) => (type === "QUOTATION" ? `/cotizaciones/${id}` : `/ordenes-trabajo/${id}`);

  return (
    <section className="card p-5">
      <h2 className="mb-3 section-title">Historial de cotizaciones y órdenes de trabajo</h2>
      <div role="tablist" aria-label="Tipo de documento" className="mb-4 flex gap-6 border-b border-slate-200">
        {TABS.map((t) => (
          <button key={t.type} type="button" role="tab" aria-selected={t.type === type}
            onClick={() => setType(t.type)}
            className="tab">
            {t.label}
          </button>
        ))}
      </div>

      {history.isError ? (
        <p role="alert" className="text-sm text-danger-700">No fue posible cargar el historial. Intente de nuevo.</p>
      ) : history.isPending ? (
        <Loading>Cargando historial…</Loading>
      ) : history.data.results.length === 0 ? (
        <p className="text-sm text-slate-500">{tab.empty}</p>
      ) : (
        <>
          <table className="w-full text-left text-sm">
            <thead className="text-left text-xs font-semibold tracking-wide text-slate-600 uppercase">
              <tr>
                <th scope="col" className="py-2">Referencia</th>
                <th scope="col" className="py-2">Fecha</th>
                <th scope="col" className="py-2">Estado</th>
              </tr>
            </thead>
            <tbody>
              {history.data.results.map((entry) => (
                <tr key={entry.id} className="table-row">
                  <td className="py-2 font-mono text-xs">
                    {canOpen ? (
                      <Link to={linkTo(entry.id)} className="text-accent-700 hover:underline">{entry.reference}</Link>
                    ) : (
                      entry.reference
                    )}
                  </td>
                  <td className="py-2">{dateFormat.format(new Date(entry.date))}</td>
                  <td className="py-2">{statusLabel(entry.status)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {history.data.total_pages > 1 && (
            <div className="mt-3 flex items-center justify-end gap-2 text-sm text-slate-600">
              <Button icon="chevron-left" shortcut="prev-page" variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Anterior</Button>
              <span>Página {history.data.page} de {history.data.total_pages}</span>
              <Button iconEnd="chevron-right" shortcut="next-page" variant="secondary" disabled={page >= history.data.total_pages} onClick={() => setPage(page + 1)}>
                Siguiente
              </Button>
            </div>
          )}
        </>
      )}
    </section>
  );
}
