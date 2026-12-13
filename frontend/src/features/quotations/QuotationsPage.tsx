import { type FormEvent, type ReactNode } from "react";
import { Link } from "react-router";

import { ApiError } from "@/shared/api/http";
import { formatCOP, formatRange } from "@/shared/format";
import { Button } from "@/shared/ui/Button";
import { buttonClass } from "@/shared/ui/buttonStyles";

import {
  QUOTATION_STATUS_LABELS,
  QUOTATION_STATUS_TONES,
  useQuotations,
  type QuotationFilters,
  type QuotationStatus,
  type QuotationSummary,
} from "./api";
import { Badge, Loading } from "@/shared/ui/Feedback";
import { useRememberedState } from "@/shared/rememberedState";
import { listSuggestions } from "@/shared/api/suggestions";
import { SuggestInput } from "@/shared/ui/SuggestInput";

const PAGE_SIZE = 20;
const EMPTY: QuotationFilters = {
  issued_from: "",
  issued_to: "",
  contact: "",
  product: "",
  total_min: "",
  total_max: "",
  status: "",
};
const inputClass =
  "field";

const dateTime = new Intl.DateTimeFormat("es-CO", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "America/Bogota",
});

/** Review tray of the quotations requested in the virtual assistant (US 2.25, US 2.26). */
export function QuotationsPage() {
  const [draft, setDraft] = useRememberedState<QuotationFilters>("quotations.draft", EMPTY);
  const [filters, setFilters] = useRememberedState<QuotationFilters>("quotations.filters", EMPTY);
  const [page, setPage] = useRememberedState("quotations.page", 1);
  const { data, isPending, isError, error, isFetching } = useQuotations(filters, page, PAGE_SIZE);

  const search = (event: FormEvent) => {
    event.preventDefault();
    setFilters(draft);
    setPage(1);
  };
  const set = (field: keyof QuotationFilters) => (value: string) =>
    setDraft({ ...draft, [field]: value });

  const filtered = Object.values(filters).some(Boolean);

  return (
    <div className="mx-auto max-w-7xl">
      <div className="page-header block">
        <h1 className="page-title">Cotizaciones</h1>
      </div>

      <form
        onSubmit={search}
        className="filter-bar"
      >
        <label className="field-label">
          Emitida desde
          <input type="date" className={inputClass} value={draft.issued_from}
            onChange={(e) => set("issued_from")(e.target.value)} />
        </label>
        <label className="field-label">
          Emitida hasta
          <input type="date" className={inputClass} value={draft.issued_to}
            onChange={(e) => set("issued_to")(e.target.value)} />
        </label>
        <label className="field-label filter-wide">
          Solicitante
          <SuggestInput source="quotations.contact" placeholder="Nombre, correo, teléfono, institución o NIT" value={draft.contact}
            suggest={listSuggestions<QuotationSummary>("/quotations/", "contact", (r) => [r.requester_name, r.requester_institution, r.requester_email])}
            onValueChange={(value) => setDraft({ ...draft, contact: value })} />
        </label>
        <label className="field-label">
          Producto
          <SuggestInput source="catalog.name" placeholder="Código o descripción" value={draft.product}
            suggest={listSuggestions<{ name: string; code: string }>("/products/", "name", (r) => r.name)}
            onValueChange={(value) => setDraft({ ...draft, product: value })} />
        </label>
        <label className="field-label">
          Monto desde (COP)
          <input inputMode="numeric" placeholder="Mínimo" className={inputClass} value={draft.total_min}
            onChange={(e) => set("total_min")(e.target.value.replace(/\D/g, ""))} />
        </label>
        <label className="field-label">
          Monto hasta (COP)
          <input inputMode="numeric" placeholder="Máximo" className={inputClass}
            value={draft.total_max} onChange={(e) => set("total_max")(e.target.value.replace(/\D/g, ""))} />
        </label>
        <label className="field-label">
          Estado
          <select className={inputClass} value={draft.status}
            onChange={(e) => set("status")(e.target.value as QuotationStatus | "")}>
            <option value="">Todos los estados</option>
            {Object.entries(QUOTATION_STATUS_LABELS).map(([value, label]) => (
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
              <th scope="col" className="px-4 py-3">Emitida</th>
              <th scope="col" className="px-4 py-3">Solicitante</th>
              <th scope="col" className="px-4 py-3">Productos</th>
              <th scope="col" className="px-4 py-3 text-right">Monto</th>
              <th scope="col" className="px-4 py-3">Estado</th>
              <th scope="col" className="px-4 py-3 text-right"><span className="sr-only">Acciones</span></th>
            </tr>
          </thead>
          <tbody className={`transition-opacity duration-(--duration-base) ${isFetching && !isPending ? "opacity-60" : ""}`}>
            {isPending ? (
              <Message><Loading>Cargando cotizaciones…</Loading></Message>
            ) : isError ? (
              <Message tone="error">
                {error instanceof ApiError ? error.message : "No fue posible cargar las cotizaciones."}
              </Message>
            ) : data.results.length === 0 ? (
              <Message>
                {filtered
                  ? "No se encontraron cotizaciones con los filtros aplicados."
                  : "Aún no hay solicitudes de cotización."}
              </Message>
            ) : (
              data.results.map((quotation) => <Row key={quotation.id} quotation={quotation} />)
            )}
          </tbody>
        </table>
      </div>

      {data && data.count > 0 && (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-sm text-slate-600">
          <span>
            Mostrando {(data.page - 1) * data.page_size + 1}–
            {Math.min(data.page * data.page_size, data.count)} de {data.count} cotizaciones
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

function Row({ quotation }: { quotation: QuotationSummary }) {
  const products = quotation.products;
  const editable = quotation.status === "PENDING_REVIEW" || quotation.status === "MODIFIED";
  return (
    <tr className="table-row align-top">
      {/* The number is the anchor of the row. */}
      <td className="px-4 py-3 font-mono text-xs font-semibold text-slate-900">{quotation.number}</td>
      <td className="px-4 py-3 whitespace-nowrap">{dateTime.format(new Date(quotation.issued_at))}</td>
      <td className="px-4 py-3">
        <p className="font-medium">{quotation.requester_name}</p>
        <p className="text-xs text-slate-500">{quotation.requester_email} · {quotation.requester_phone}</p>
        {quotation.requester_institution && (
          <p className="text-xs text-slate-500">{quotation.requester_institution}</p>
        )}
      </td>
      <td className="px-4 py-3 text-slate-700" title={products.length > 2 ? products.join(", ") : undefined}>
        {products.slice(0, 2).join(", ")}
        {products.length > 2 && <span className="text-slate-500"> +{products.length - 2} más</span>}
      </td>
      <td className="px-4 py-3 text-right whitespace-nowrap">
        {quotation.final_total !== null ? (
          <span className="font-medium">{formatCOP(quotation.final_total)}</span>
        ) : (
          <>
            <span>{formatRange(quotation.total_min, quotation.total_max, "Por confirmar")}</span>
            {quotation.unpriced_items > 0 && (
              <p className="text-xs text-warning-700">{quotation.unpriced_items} sin precio</p>
            )}
          </>
        )}
      </td>
      <td className="px-4 py-3">
        <Badge tone={QUOTATION_STATUS_TONES[quotation.status]}>
          {QUOTATION_STATUS_LABELS[quotation.status]}
        </Badge>
        {/* What comes next for an approved quotation: its work order (generated on that screen). */}
        {quotation.status === "APPROVED" && (
          <p className={`mt-1 text-xs ${quotation.has_work_order ? "text-slate-600" : "font-medium text-warning-800"}`}>
            {quotation.has_work_order ? "Con O.T." : "Sin O.T."}
          </p>
        )}
      </td>
      <td className="px-4 py-3 text-right">
        <Link to={`/cotizaciones/${quotation.id}`} className={buttonClass()}>
          {editable ? "Revisar" : "Ver"}
        </Link>
      </td>
    </tr>
  );
}

function Message({ tone = "info", children }: { tone?: "info" | "error"; children: ReactNode }) {
  return (
    <tr>
      <td colSpan={7} className={`px-4 py-10 text-center ${tone === "error" ? "text-danger-700" : "text-slate-500"}`}>
        {children}
      </td>
    </tr>
  );
}
