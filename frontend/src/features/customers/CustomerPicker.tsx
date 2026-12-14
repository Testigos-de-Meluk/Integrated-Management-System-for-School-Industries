import { api, type Paginated } from "@/shared/api/http";
import { Highlighted, SearchPicker } from "@/shared/ui/SearchPicker";

import type { Customer } from "./api";

/** Searches by NIT / document when the text has digits, by name otherwise. */
async function searchCustomers(text: string): Promise<Customer[]> {
  const field = /\d/.test(text) ? "tax_id" : "name";
  const page = await api.get<Paginated<Customer>>("/customers/", { [field]: text, page: 1, page_size: 8 });
  return page.results;
}

/**
 * Chooses a registered customer while typing (quotation review, "Generar O.T.", O.T. detail).
 * Inactive customers are listed, but cannot be chosen.
 */
export function CustomerPicker({
  onPick,
  label = "NIT o documento del cliente",
  inactiveHint = "Inactivo: reactívelo en Clientes para usarlo",
}: {
  onPick: (customer: Customer) => void;
  label?: string;
  inactiveHint?: string;
}) {
  return (
    <SearchPicker<Customer>
      label={label}
      placeholder="Escriba el NIT, documento o nombre del cliente"
      source="customers"
      search={searchCustomers}
      keyOf={(customer) => customer.id}
      isDisabled={(customer) => !customer.is_active}
      emptyText="No hay clientes que coincidan."
      onPick={onPick}
      renderOption={(customer, text) => {
        const byTaxId = /\d/.test(text);
        return (
          <>
            <Highlighted value={customer.name} text={byTaxId ? "" : text} />{" "}
            <span className="font-mono text-xs text-slate-600">
              <Highlighted value={customer.tax_id} text={byTaxId ? text : ""} />
            </span>
            {!customer.is_active && <span className="block text-xs text-slate-600">{inactiveHint}</span>}
          </>
        );
      }}
    />
  );
}
