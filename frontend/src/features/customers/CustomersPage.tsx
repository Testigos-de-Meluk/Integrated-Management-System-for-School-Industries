import { useState, type FormEvent, type ReactNode } from "react";
import { Link } from "react-router";

import { ApiError } from "@/shared/api/http";
import { Button } from "@/shared/ui/Button";
import { buttonClass } from "@/shared/ui/buttonStyles";

import {
  STATUS_LABELS,
  TYPE_LABELS,
  useCustomers,
  type CustomerFilters,
  type CustomerStatus,
  type CustomerType, type Customer } from "./api";
import { CustomerFormModal } from "./CustomerFormModal";
import { Badge, Loading } from "@/shared/ui/Feedback";
import { useRememberedState } from "@/shared/rememberedState";
import { listSuggestions } from "@/shared/api/suggestions";
import { SuggestInput } from "@/shared/ui/SuggestInput";

const PAGE_SIZE = 20;
const EMPTY: CustomerFilters = { tax_id: "", name: "", commercial_contact: "", status: "", customer_type: "" };
const inputClass =
  "field";

/** Customer list (US 2.14, US 2.15). */
export function CustomersPage() {
  const [draft, setDraft] = useRememberedState<CustomerFilters>("customers.draft", EMPTY);
  const [filters, setFilters] = useRememberedState<CustomerFilters>("customers.filters", EMPTY);
  const [page, setPage] = useRememberedState("customers.page", 1);
  const [formOpen, setFormOpen] = useState(false);
  const { data, isPending, isError, error, isFetching } = useCustomers(filters, page, PAGE_SIZE);

  const search = (event: FormEvent) => {
    event.preventDefault();
    setFilters(draft);
    setPage(1);
  };

  const emptyMessage = filters.tax_id
    ? "No existe un cliente con ese NIT o número de documento."
    : Object.values(filters).some(Boolean)
      ? "No se encontraron clientes con los filtros aplicados."
      : "No hay clientes registrados.";

  return (
    <div className="mx-auto max-w-7xl">
      <div className="page-header">
        <div>
          <h1 className="page-title">Clientes</h1>
        </div>
        <Button shortcut="new" icon="user-plus" onClick={() => setFormOpen(true)}>Registrar cliente</Button>
      </div>

      <form
        onSubmit={search}
        className="filter-bar"
      >
        <label className="field-label">
          NIT o documento
          <SuggestInput source="customers.tax_id" value={draft.tax_id}
            suggest={listSuggestions<Customer>("/customers/", "tax_id", (r) => r.tax_id)}
            onValueChange={(value) => setDraft({ ...draft, tax_id: value })} />
        </label>
        <label className="field-label">
          Nombre o razón social
          <SuggestInput source="customers.name" value={draft.name}
            suggest={listSuggestions<Customer>("/customers/", "name", (r) => r.name)}
            onValueChange={(value) => setDraft({ ...draft, name: value })} />
        </label>
        <label className="field-label">
          Contacto comercial
          <SuggestInput source="customers.contact" value={draft.commercial_contact}
            suggest={listSuggestions<Customer>("/customers/", "commercial_contact", (r) => r.commercial_contact)}
            onValueChange={(value) => setDraft({ ...draft, commercial_contact: value })} />
        </label>
        <label className="field-label">
          Tipo
          <select className={inputClass} value={draft.customer_type ?? ""}
            onChange={(e) => setDraft({ ...draft, customer_type: e.target.value as CustomerType | "" })}>
            <option value="">Todos los tipos</option>
            <option value="LEGAL_ENTITY">{TYPE_LABELS.LEGAL_ENTITY}</option>
            <option value="NATURAL_PERSON">{TYPE_LABELS.NATURAL_PERSON}</option>
          </select>
        </label>
        <label className="field-label">
          Estado
          <select className={inputClass} value={draft.status}
          onChange={(e) => setDraft({ ...draft, status: e.target.value as CustomerStatus | "" })}>
          <option value="">Todos los estados</option>
          <option value="ACTIVE">Activo</option>
          <option value="INACTIVE">Inactivo</option>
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
        <table className="w-full min-w-[760px] text-left text-sm">
          <thead className="table-head">
            <tr>
              <th scope="col" className="px-4 py-3">NIT / documento</th>
              <th scope="col" className="px-4 py-3">Nombre o razón social</th>
              <th scope="col" className="px-4 py-3">Tipo</th>
              <th scope="col" className="px-4 py-3">Teléfono principal</th>
              <th scope="col" className="px-4 py-3">Estado</th>
              <th scope="col" className="px-4 py-3 text-right"><span className="sr-only">Acciones</span></th>
            </tr>
          </thead>
          <tbody className={`transition-opacity duration-(--duration-base) ${isFetching && !isPending ? "opacity-60" : ""}`}>
            {isPending ? (
              <Message><Loading>Cargando clientes…</Loading></Message>
            ) : isError ? (
              <Message tone="error">
                {error instanceof ApiError ? error.message : "No fue posible cargar los clientes."}
              </Message>
            ) : data.results.length === 0 ? (
              <Message>{emptyMessage}</Message>
            ) : (
              data.results.map((customer) => (
                <tr key={customer.id} className="table-row">
                  <td className="px-4 py-3 font-mono text-xs tabular-nums">{customer.tax_id}</td>
                  <td className="px-4 py-3">
                    <p className="font-medium">{customer.name}</p>
                    {/* The commercial contact, when there is one (companies), under the name. */}
                    {customer.commercial_contact && (
                      <p className="text-xs text-slate-600">Contacto: {customer.commercial_contact}</p>
                    )}
                  </td>
                  <td className="px-4 py-3">{TYPE_LABELS[customer.customer_type]}</td>
                  <td className="px-4 py-3 whitespace-nowrap text-slate-700 tabular-nums">{customer.primary_phone}</td>
                  <td className="px-4 py-3">
                    <Badge tone={customer.is_active ? "success" : "neutral"}>
                      {STATUS_LABELS[customer.status]}
                    </Badge>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <Link to={`/clientes/${encodeURIComponent(customer.tax_id)}`}
                      className={buttonClass()}>
                      Ver ficha
                    </Link>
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
            Mostrando {(data.page - 1) * data.page_size + 1}–
            {Math.min(data.page * data.page_size, data.count)} de {data.count} clientes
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

      <CustomerFormModal open={formOpen} customer={null} onClose={() => setFormOpen(false)} />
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
