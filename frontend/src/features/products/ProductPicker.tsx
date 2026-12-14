import { api, type Paginated } from "@/shared/api/http";
import { Highlighted, SearchPicker } from "@/shared/ui/SearchPicker";

import type { Product } from "./api";

export type PickedProduct = { id: string; code: string; name: string; unit_of_measure: string };

/** ACTIVE products whose name or code contains the text (name matches first). */
async function searchProducts(text: string): Promise<Product[]> {
  const ask = (field: "name" | "code") =>
    api.get<Paginated<Product>>("/products/", { [field]: text, status: "ACTIVE", page: 1, page_size: 8 });
  const [byName, byCode] = await Promise.all([ask("name"), ask("code")]);
  const seen = new Set<string>();
  return [...byName.results, ...byCode.results]
    .filter((product) => !seen.has(product.id) && seen.add(product.id))
    .slice(0, 8);
}

/** Chooses an ACTIVE catalog product while typing (quotation review, work orders, WhatsApp review). */
export function ProductPicker({
  onPick,
  label = "Agregar producto del catálogo",
  compact = false,
}: {
  onPick: (product: PickedProduct) => void;
  label?: string;
  compact?: boolean;
}) {
  return (
    <SearchPicker<Product>
      label={label}
      showLabel={!compact}
      className={compact ? "" : "mt-4 max-w-md"}
      placeholder="Escriba el nombre o el código del producto"
      source="products"
      search={searchProducts}
      keyOf={(product) => product.id}
      emptyText="No hay productos activos que coincidan."
      onPick={onPick}
      renderOption={(product, text) => (
        <>
          <Highlighted value={product.name} text={text} />{" "}
          <span className="font-mono text-xs text-slate-600">
            <Highlighted value={product.code} text={text} />
          </span>
        </>
      )}
    />
  );
}
