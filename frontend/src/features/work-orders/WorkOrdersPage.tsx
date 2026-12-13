import { useState, type FormEvent, type ReactNode } from "react";
import { Link, useLocation, useNavigate } from "react-router";

import { ApiError } from "@/shared/api/http";
import { formatDateOnly, formatDateShort } from "@/shared/format";
import { Button } from "@/shared/ui/Button";
import { buttonClass } from "@/shared/ui/buttonStyles";
import { Modal } from "@/shared/ui/Modal";
import { NonBusinessDayWarning } from "@/shared/calendar/businessDays";

import { daysLate, itemsText, todayIso } from "./format";
import { hasPermission, useSession } from "@/shared/auth/session";

import {
  useAvailableQuotations,
  useGenerateWorkOrder,
  useWorkOrders,
  WORK_ORDER_STATUS_LABELS,
  WORK_ORDER_STATUS_TONES,
  type AvailableQuotation,
  type WorkOrderFilters,
  type WorkOrderStatus,
  type WorkOrderSummary,
} from "./api";
import { CustomerLookup, type ChosenCustomer } from "./CustomerLookup";
import { Alert, Badge, Loading } from "@/shared/ui/Feedback";
import { Icon } from "@/shared/ui/Icon";
import { showToast } from "@/shared/ui/toast";
import { useRememberedState } from "@/shared/rememberedState";
import { listSuggestions } from "@/shared/api/suggestions";
import { SuggestInput } from "@/shared/ui/SuggestInput";

const PAGE_SIZE = 20;
const EMPTY: WorkOrderFilters = {
  number: "",
  quotation_number: "",
  customer: "",
  product: "",
  agreed_from: "",
  agreed_to: "",
  status: "",
};
const inputClass =
  "field";

/** Work orders (US 2.35, US 2.36) and "Generar O.T." from approved quotations (US 2.37). */
export function WorkOrdersPage() {
  const [draft, setDraft] = useRememberedState<WorkOrderFilters>("workOrders.draft", EMPTY);
  const [filters, setFilters] = useRememberedState<WorkOrderFilters>("workOrders.filters", EMPTY);
  const [page, setPage] = useRememberedState("workOrders.page", 1);
  // "Generar nueva O.T." of an annulled order comes here with the dialog already open.
  const [generating, setGenerating] = useState(Boolean((useLocation().state as { generate?: boolean } | null)?.generate));
  const { data, isPending, isError, error, isFetching } = useWorkOrders(filters, page, PAGE_SIZE);

  const search = (event: FormEvent) => {
    event.preventDefault();
    setFilters(draft);
    setPage(1);
  };
  const set = (field: keyof WorkOrderFilters) => (value: string) => setDraft({ ...draft, [field]: value });
  const filtered = Object.values(filters).some(Boolean);

  return (
    <div className="mx-auto max-w-7xl">
      <div className="page-header">
        <div>
          <h1 className="page-title">Órdenes de trabajo</h1>
        </div>
        <Button shortcut="new" icon="file-plus" onClick={() => setGenerating(true)}>Generar O.T.</Button>
      </div>

      <form
        onSubmit={search}
        className="filter-bar"
      >
        <label className="field-label">
          Número de O.T.
          <SuggestInput source="workOrders.number" placeholder="OT-…" value={draft.number}
            suggest={listSuggestions<WorkOrderSummary>("/work-orders/", "number", (r) => r.number)}
            onValueChange={(value) => setDraft({ ...draft, number: value })} />
        </label>
        <label className="field-label">
          Cotización de origen
          <SuggestInput source="workOrders.quotation" placeholder="COT-…" value={draft.quotation_number}
            suggest={listSuggestions<WorkOrderSummary>("/work-orders/", "quotation_number", (r) => r.quotation_number)}
            onValueChange={(value) => setDraft({ ...draft, quotation_number: value })} />
        </label>
        <label className="field-label">
          Cliente
          <SuggestInput source="workOrders.customer" placeholder="Nombre o NIT" value={draft.customer}
            suggest={listSuggestions<WorkOrderSummary>("/work-orders/", "customer", (r) => [r.customer_name, r.customer_tax_id])}
            onValueChange={(value) => setDraft({ ...draft, customer: value })} />
        </label>
        <label className="field-label">
          Producto
          <SuggestInput source="catalog.name" placeholder="Código o descripción" value={draft.product}
            suggest={listSuggestions<{ name: string; code: string }>("/products/", "name", (r) => r.name)}
            onValueChange={(value) => setDraft({ ...draft, product: value })} />
        </label>
        <label className="field-label">
          Entrega acordada desde
          <input type="date" className={inputClass} value={draft.agreed_from}
            onChange={(e) => set("agreed_from")(e.target.value)} />
        </label>
        <label className="field-label">
          Entrega acordada hasta
          <input type="date" className={inputClass} value={draft.agreed_to}
            onChange={(e) => set("agreed_to")(e.target.value)} />
        </label>
        <label className="field-label">
          Estado
          <select className={inputClass} value={draft.status}
            onChange={(e) => set("status")(e.target.value as WorkOrderStatus | "")}>
            <option value="">Todos los estados</option>
            {Object.entries(WORK_ORDER_STATUS_LABELS).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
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
              <th scope="col" className="px-4 py-3">Número</th>
              <th scope="col" className="px-4 py-3">Cliente</th>
              <th scope="col" className="px-4 py-3">Productos</th>
              <th scope="col" className="px-4 py-3">Entrega acordada</th>
              <th scope="col" className="px-4 py-3">Estado</th>
              <th scope="col" className="px-4 py-3 text-right"><span className="sr-only">Acciones</span></th>
            </tr>
          </thead>
          <tbody className={`transition-opacity duration-(--duration-base) ${isFetching && !isPending ? "opacity-60" : ""}`}>
            {isPending ? (
              <Message><Loading>Cargando órdenes de trabajo…</Loading></Message>
            ) : isError ? (
              <Message tone="error">
                {error instanceof ApiError ? error.message : "No fue posible cargar las órdenes de trabajo."}
              </Message>
            ) : data.results.length === 0 ? (
              <Message>
                {filtered
                  ? "No se encontraron órdenes de trabajo con los filtros aplicados."
                  : "Aún no hay órdenes de trabajo. Genere la primera desde una cotización aprobada."}
              </Message>
            ) : (
              data.results.map((order) => <Row key={order.id} order={order} />)
            )}
          </tbody>
        </table>
      </div>

      {data && data.count > 0 && (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-sm text-slate-600">
          <span>
            Mostrando {(data.page - 1) * data.page_size + 1}–
            {Math.min(data.page * data.page_size, data.count)} de {data.count} órdenes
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

      <GenerateDialog open={generating} onClose={() => setGenerating(false)} />
    </div>
  );
}

function Row({ order }: { order: WorkOrderSummary }) {
  const { user } = useSession();
  const late = daysLate(order, todayIso());
  return (
    <tr className="table-row align-top">
      <td className="px-4 py-3">
        <p className="font-mono text-xs font-semibold text-slate-900">{order.number}</p>
        {/* The source quotation opens for whoever may review quotations (not the Operador). */}
        {hasPermission(user, "QUOTATION_MANAGE") ? (
          <Link to={`/cotizaciones/${order.quotation_id}`} className="font-mono text-xs text-accent-700 hover:underline">
            {order.quotation_number}
          </Link>
        ) : (
          <p className="font-mono text-xs text-slate-500">{order.quotation_number}</p>
        )}
      </td>
      <td className="px-4 py-3">
        <p className="font-medium">{order.customer_name}</p>
        <p className="text-xs text-slate-500">{order.customer_tax_id}</p>
      </td>
      <td className="px-4 py-3 text-slate-700">{itemsText(order.items)}</td>
      <td className="px-4 py-3 whitespace-nowrap">
        {formatDateShort(order.agreed_delivery_date)}
        {late > 0 && (
          <p className="text-xs font-medium text-danger-700">Atrasada {late} {late === 1 ? "día" : "días"}</p>
        )}
      </td>
      <td className="px-4 py-3">
        <Badge tone={WORK_ORDER_STATUS_TONES[order.status]}>
          {WORK_ORDER_STATUS_LABELS[order.status]}
        </Badge>
      </td>
      <td className="px-4 py-3 text-right">
        <Link to={`/ordenes-trabajo/${order.id}`} className={buttonClass()}>
          {order.status === "PENDING" ? "Ver o editar" : "Ver"}
        </Link>
      </td>
    </tr>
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

/** Step 1: choose an approved quotation without an active O.T. Step 2: confirm the details. */
function GenerateDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<AvailableQuotation | null>(null);
  const { data, isPending, isError } = useAvailableQuotations(search.trim(), page, open);

  const close = () => {
    setSelected(null);
    setSearch("");
    setPage(1);
    onClose();
  };

  return (
    <Modal open={open} title="Generar orden de trabajo" onClose={close} size="lg">
      {selected ? (
        <ConfirmGeneration quotation={selected} onBack={() => setSelected(null)} onDone={close} />
      ) : (
        <div className="space-y-3 text-sm">
          <p className="text-slate-600">Cotizaciones aprobadas que aún no tienen una orden de trabajo activa.</p>
          <input aria-label="Buscar cotización" placeholder="Número, solicitante, institución o NIT"
            className={inputClass} value={search}
            onChange={(e) => { setSearch(e.target.value); setPage(1); }} />
          {isPending ? (
            <Loading>Cargando cotizaciones…</Loading>
          ) : isError ? (
            <p className="text-danger-700">No fue posible cargar las cotizaciones aprobadas.</p>
          ) : data.results.length === 0 ? (
            <p className="rounded-md bg-slate-50 p-3 text-slate-600">
              {search.trim()
                ? "Ninguna cotización aprobada coincide con la búsqueda."
                : "No hay cotizaciones aprobadas pendientes de orden de trabajo."}
            </p>
          ) : (
            <ul className="max-h-80 divide-y divide-slate-100 overflow-y-auto rounded-md border border-slate-200">
              {data.results.map((quotation) => (
                <li key={quotation.id}>
                  <button type="button" onClick={() => setSelected(quotation)}
                    className="group flex w-full items-center gap-3 px-3 py-3 text-left transition-colors hover:bg-accent-50/60">
                    <span className="min-w-0 flex-1">
                    <span className="font-mono text-xs">{quotation.number}</span>
                    <span className="block font-medium">
                      {quotation.customer_name || quotation.requester_institution || quotation.requester_name}
                    </span>
                    <span className="block text-xs text-slate-600">{itemsText(quotation.items)}</span>
                    </span>
                    <Icon name="arrow-right" className="text-slate-400 transition-transform group-hover:translate-x-0.5 group-hover:text-accent-700" />
                  </button>
                </li>
              ))}
            </ul>
          )}
          {data && data.total_pages > 1 && (
            <div className="flex items-center justify-end gap-2 text-xs text-slate-600">
              <Button shortcut="prev-page" variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Anterior</Button>
              <span>Página {data.page} de {data.total_pages}</span>
              <Button shortcut="next-page" variant="secondary" disabled={page >= data.total_pages} onClick={() => setPage(page + 1)}>
                Siguiente
              </Button>
            </div>
          )}
          <div className="flex justify-end border-t border-slate-200 pt-3">
            <Button variant="secondary" onClick={close}>Cancelar</Button>
          </div>
        </div>
      )}
    </Modal>
  );
}

function ConfirmGeneration({
  quotation,
  onBack,
  onDone,
}: {
  quotation: AvailableQuotation;
  onBack: () => void;
  onDone: () => void;
}) {
  const navigate = useNavigate();
  const generate = useGenerateWorkOrder();
  const today = todayIso();
  const usableDispatch = quotation.dispatch_date && quotation.dispatch_date >= today ? quotation.dispatch_date : "";
  const [agreed, setAgreed] = useState(usableDispatch);
  const [customer, setCustomer] = useState<ChosenCustomer | null>(null);
  const [error, setError] = useState<string | null>(null);
  const needsCustomer = quotation.customer_id === null;
  const inactiveCustomer = quotation.customer_id !== null && quotation.customer_active === false;

  const submit = async () => {
    setError(null);
    try {
      const order = await generate.mutateAsync({
        quotation_id: quotation.id,
        customer_id: needsCustomer ? (customer?.id ?? null) : null,
        agreed_delivery_date: agreed || null,
      });
      showToast(`Orden de trabajo ${order.number} generada. Quedó en la cola de exportación a Odoo.`);
      onDone();
      navigate(`/ordenes-trabajo/${order.id}`);
    } catch (err) {
      if (err instanceof ApiError) {
        const messages = Object.values(err.fieldErrors).flat();
        setError(messages.length ? messages.join(" ") : err.message);
      } else {
        setError("No fue posible conectar con el servidor. Intente de nuevo.");
      }
    }
  };

  return (
    <div className="space-y-4 text-sm">
      <div className="rounded-md bg-slate-50 p-3">
        <p className="font-mono text-xs">{quotation.number}</p>
        <p className="font-medium">{quotation.requester_name}</p>
        {quotation.requester_institution && <p className="text-xs text-slate-500">{quotation.requester_institution}</p>}
        <ul className="mt-2 list-disc pl-6 text-slate-700">
          {quotation.items.map((item) => (
            <li key={item.product_id}>
              {item.description} × {item.quantity} {item.unit_of_measure.toLowerCase()}
            </li>
          ))}
        </ul>
      </div>

      <div>
        <p className="mb-1 font-medium text-slate-700">Cliente</p>
        {needsCustomer ? (
          <>
            <p className="mb-2 text-xs text-slate-500">
              La cotización no tiene cliente. El que elija quedará vinculado también a la cotización.
            </p>
            <CustomerLookup chosen={customer} onChoose={setCustomer} />
          </>
        ) : (
          <p className={inactiveCustomer ? "text-danger-700" : ""}>
            {quotation.customer_name}
            {inactiveCustomer && " · Inactivo: reactívelo en Clientes para generar la orden."}
          </p>
        )}
      </div>

      <label className="block">
        <span className="mb-1 block font-medium text-slate-700">Fecha acordada de entrega</span>
        <input type="date" min={today} className={inputClass} value={agreed}
          onChange={(e) => setAgreed(e.target.value)} />
        <NonBusinessDayWarning date={agreed} />
        <span className="mt-1 block text-xs text-slate-500">
          {quotation.dispatch_date
            ? usableDispatch
              ? "Tomada de la fecha de despacho de la cotización."
              : `La fecha de despacho de la cotización (${formatDateOnly(quotation.dispatch_date)}) ya pasó: indique una nueva.`
            : "La cotización no tiene fecha de despacho: indique una."}
        </span>
      </label>

      {error && <Alert tone="danger">{error}</Alert>}
      {/* Both buttons on the right, as in every dialog. */}
      <div className="flex justify-end gap-2">
        <Button variant="secondary" onClick={onBack}>Volver</Button>
        <Button
          loading={generate.isPending}
          disabled={!agreed || (needsCustomer && !customer) || inactiveCustomer}
          onClick={submit}
        >
          {generate.isPending ? "Generando…" : "Generar O.T."}
        </Button>
      </div>
    </div>
  );
}
