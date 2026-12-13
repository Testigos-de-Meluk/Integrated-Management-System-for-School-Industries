import { useQuery } from "@tanstack/react-query";
import { useId, useState } from "react";

import { api, type Paginated } from "@/shared/api/http";

import type { Customer } from "./api";

/**
 * Finds a registered customer while typing, like the filters' suggestions: by NIT / document
 * when the text has digits, by name otherwise (quotation review and "Generar O.T."). Inactive
 * customers are listed, but cannot be chosen.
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
  const inputId = useId();
  const listId = useId();
  const [text, setText] = useState("");
  const query = text.trim();
  const byTaxId = /\d/.test(query);
  // No request until there are 2 characters to search for.
  const { data, isFetching } = useQuery({
    queryKey: ["customer-picker", byTaxId ? "tax_id" : "name", query],
    queryFn: () =>
      api.get<Paginated<Customer>>("/customers/", { [byTaxId ? "tax_id" : "name"]: query, page: 1, page_size: 8 }),
    enabled: query.length >= 2,
  });
  const results = query.length >= 2 ? (data?.results ?? []) : [];

  return (
    <div className="relative">
      <label htmlFor={inputId} className="sr-only">{label}</label>
      <input
        id={inputId}
        role="combobox"
        aria-expanded={results.length > 0}
        aria-controls={listId}
        aria-autocomplete="list"
        placeholder="NIT, documento o nombre del cliente"
        className="field"
        value={text}
        onChange={(e) => setText(e.target.value)}
        autoComplete="off"
      />
      {results.length > 0 && (
        <ul id={listId} aria-label="Clientes encontrados"
          className="absolute z-10 mt-1 w-full overflow-hidden rounded-md border border-slate-200 bg-white shadow-lg">
          {results.map((customer) => (
            <li key={customer.id}>
              <button
                type="button"
                disabled={!customer.is_active}
                className="w-full px-3 py-2 text-left text-sm hover:bg-slate-50 disabled:cursor-not-allowed disabled:hover:bg-white"
                onClick={() => {
                  onPick(customer);
                  setText("");
                }}
              >
                <span className={customer.is_active ? "font-medium" : "font-medium text-slate-500"}>{customer.name}</span>{" "}
                <span className="font-mono text-xs text-slate-500">{customer.tax_id}</span>
                {!customer.is_active && <span className="block text-xs text-slate-500">{inactiveHint}</span>}
              </button>
            </li>
          ))}
        </ul>
      )}
      {query.length >= 2 && data && !isFetching && data.results.length === 0 && (
        <p className="mt-1 text-xs text-slate-600">No hay clientes que coincidan.</p>
      )}
    </div>
  );
}
