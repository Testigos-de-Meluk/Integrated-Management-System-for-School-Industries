import { useState, type FormEvent, type ReactNode } from "react";

import { ApiError } from "@/shared/api/http";
import { hasPermission, useSession } from "@/shared/auth/session";
import { Button } from "@/shared/ui/Button";
import { Menu } from "@/shared/ui/Menu";
import { Modal } from "@/shared/ui/Modal";

import {
  STATUS_LABELS,
  useChangeProductStatus,
  useProducts,
  type Product,
  type ProductFilters,
  type ProductStatus,
} from "./api";
import { ProductFormModal } from "./ProductFormModal";
import { Alert, Badge, Loading } from "@/shared/ui/Feedback";
import { useRememberedState } from "@/shared/rememberedState";
import { listSuggestions } from "@/shared/api/suggestions";
import { SuggestInput } from "@/shared/ui/SuggestInput";
import { showToast } from "@/shared/ui/toast";

const PAGE_SIZE = 20;
const EMPTY_FILTERS: ProductFilters = { code: "", name: "", unit_of_measure: "", status: "" };

const inputClass =
  "field";

export function ProductsPage() {
  const { user } = useSession();
  const canEdit = hasPermission(user, "CATALOG_EDIT");

  const [draftFilters, setDraftFilters] = useRememberedState<ProductFilters>("products.draftFilters", EMPTY_FILTERS);
  const [filters, setFilters] = useRememberedState<ProductFilters>("products.filters", EMPTY_FILTERS);
  const [page, setPage] = useRememberedState("products.page", 1);
  const { data, isPending, isError, error, isFetching } = useProducts(filters, page, PAGE_SIZE);

  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Product | null>(null);
  const [statusTarget, setStatusTarget] = useState<Product | null>(null);

  const hasActiveFilters = Object.values(filters).some(Boolean);

  const applyFilters = (event: FormEvent) => {
    event.preventDefault();
    setFilters(draftFilters);
    setPage(1);
  };

  const clearFilters = () => {
    setDraftFilters(EMPTY_FILTERS);
    setFilters(EMPTY_FILTERS);
    setPage(1);
  };

  const openCreate = () => {
    setEditing(null);
    setFormOpen(true);
  };

  /**
   * After saving, the product must be visible: with filters applied (or several pages) it could be
   * left out, which looked as if the list had not refreshed. Then the list shows only that product
   * and says how to see the whole catalog again.
   */
  const showSaved = (product: Product, created: boolean) => {
    const verb = created ? "registrado" : "actualizado";
    const mightBeHidden = hasActiveFilters || (created && (data?.total_pages ?? 1) > 1);
    if (!mightBeHidden) {
      showToast(`Producto ${product.code} ${verb}.`);
      return;
    }
    const onlyThis = { ...EMPTY_FILTERS, code: product.code };
    setDraftFilters(onlyThis);
    setFilters(onlyThis);
    setPage(1);
    showToast(`Producto ${product.code} ${verb}.`);
  };

  const openEdit = (product: Product) => {
    setEditing(product);
    setFormOpen(true);
  };

  return (
    <div className="mx-auto max-w-6xl">
      <div className="page-header">
        <div>
          <h1 className="page-title">Catálogo de productos</h1>
        </div>
        {canEdit && <Button shortcut="new" icon="plus" onClick={openCreate}>Nuevo producto</Button>}
      </div>

      <form
        onSubmit={applyFilters}
        className="filter-bar"
      >
        <label className="field-label">
          Código
          <SuggestInput source="products.code" value={draftFilters.code}
            suggest={listSuggestions<Product>("/products/", "code", (r) => r.code)}
            onValueChange={(value) => setDraftFilters({ ...draftFilters, code: value })} />
        </label>
        <label className="field-label">
          Descripción
          <SuggestInput source="products.name" value={draftFilters.name}
            suggest={listSuggestions<Product>("/products/", "name", (r) => r.name)}
            onValueChange={(value) => setDraftFilters({ ...draftFilters, name: value })} />
        </label>
        <label className="field-label">
          Unidad de medida
          <SuggestInput source="products.unit" value={draftFilters.unit_of_measure}
            suggest={listSuggestions<Product>("/products/", "unit_of_measure", (r) => r.unit_of_measure)}
            onValueChange={(value) => setDraftFilters({ ...draftFilters, unit_of_measure: value })} />
        </label>
        <label className="field-label">
          Estado
          <select
          className={inputClass}
          value={draftFilters.status}
          onChange={(e) =>
            setDraftFilters({ ...draftFilters, status: e.target.value as ProductStatus | "" })
          }
        >
          <option value="">Todos los estados</option>
          <option value="ACTIVE">Activo</option>
          <option value="INACTIVE">Inactivo</option>
        </select>
        </label>
        <div className="filter-actions">
          <Button type="submit" variant="secondary">
            Buscar
          </Button>
          <Button variant="ghost" onClick={clearFilters}>
            Limpiar
          </Button>
        </div>
      </form>

      {hasActiveFilters && (
        // The list itself says it is filtered (a saved product may be shown alone), instead of a
        // toast explaining how to see the rest.
        <p className="mb-2 text-sm text-slate-600">
          Lista filtrada.{" "}
          <button type="button" className="font-medium text-accent-700 hover:underline" onClick={clearFilters}>
            Ver todo el catálogo
          </button>
        </p>
      )}

      <div className="table-wrap">
        <table className="w-full min-w-[640px] text-left text-sm">
          <thead className="table-head">
            <tr>
              <th scope="col" className="px-4 py-3">Código</th>
              <th scope="col" className="px-4 py-3">Descripción</th>
              <th scope="col" className="px-4 py-3">Unidad</th>
              <th scope="col" className="px-4 py-3">Estado</th>
              {canEdit && <th scope="col" className="px-4 py-3 text-right"><span className="sr-only">Acciones</span></th>}
            </tr>
          </thead>
          <tbody className={`transition-opacity duration-(--duration-base) ${isFetching && !isPending ? "opacity-60" : ""}`}>
            {isPending ? (
              <MessageRow colSpan={canEdit ? 5 : 4}><Loading>Cargando productos…</Loading></MessageRow>
            ) : isError ? (
              <MessageRow colSpan={canEdit ? 5 : 4} tone="error">
                {error instanceof ApiError ? error.message : "No fue posible cargar el catálogo."}
              </MessageRow>
            ) : data.results.length === 0 ? (
              <MessageRow colSpan={canEdit ? 5 : 4}>
                {hasActiveFilters
                  ? "No se encontraron productos con los filtros aplicados."
                  : "No hay productos registrados en el catálogo."}
              </MessageRow>
            ) : (
              data.results.map((product) => (
                <tr key={product.id} className="table-row">
                  <td className="px-4 py-3 font-mono text-xs">{product.code}</td>
                  <td className="px-4 py-3">{product.name}</td>
                  <td className="px-4 py-3">{product.unit_of_measure}</td>
                  <td className="px-4 py-3">
                    <StatusBadge status={product.status} />
                  </td>
                  {canEdit && (
                    <td className="px-4 py-3 text-right whitespace-nowrap">
                      {/* One visible action per row; changing the status is in the row menu. */}
                      <div className="flex items-center justify-end gap-1">
                        <Button size="sm" variant="secondary" onClick={() => openEdit(product)}>
                          Editar
                        </Button>
                        <Menu
                          label={`Más acciones de ${product.code}`}
                          items={[
                            {
                              label: product.status === "ACTIVE" ? "Desactivar…" : "Activar…",
                              danger: product.status === "ACTIVE",
                              onSelect: () => setStatusTarget(product),
                            },
                          ]}
                        />
                      </div>
                    </td>
                  )}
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
            {Math.min(data.page * data.page_size, data.count)} de {data.count} productos
          </span>
          {data.total_pages > 1 && (
            <div className="flex items-center gap-2">
              <Button shortcut="prev-page" variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>
                Anterior
              </Button>
              <span>
                Página {data.page} de {data.total_pages}
              </span>
              <Button shortcut="next-page"
                variant="secondary"
                disabled={page >= data.total_pages}
                onClick={() => setPage(page + 1)}
              >
                Siguiente
              </Button>
            </div>
          )}
        </div>
      )}

      {!canEdit && (
        <Alert tone="info" role="none" className="mt-6">
          Vista de solo consulta: su rol no permite registrar ni modificar productos.
        </Alert>
      )}

      <ProductFormModal open={formOpen} product={editing} onSaved={showSaved} onClose={() => setFormOpen(false)} />
      <ChangeStatusModal product={statusTarget} onClose={() => setStatusTarget(null)} />
    </div>
  );
}

function StatusBadge({ status }: { status: ProductStatus }) {
  return <Badge tone={status === "ACTIVE" ? "success" : "neutral"}>{STATUS_LABELS[status]}</Badge>;
}

function MessageRow({
  colSpan,
  tone = "info",
  children,
}: {
  colSpan: number;
  tone?: "info" | "error";
  children: ReactNode;
}) {
  return (
    <tr>
      <td
        colSpan={colSpan}
        className={`px-4 py-10 text-center ${tone === "error" ? "text-danger-700" : "text-slate-500"}`}
      >
        {children}
      </td>
    </tr>
  );
}

/** Explicit confirmation before a high-impact action (NFR-03-02). */
function ChangeStatusModal({ product, onClose }: { product: Product | null; onClose: () => void }) {
  const changeStatus = useChangeProductStatus();
  const activate = product?.status === "INACTIVE";

  const confirm = async () => {
    if (!product) return;
    try {
      await changeStatus.mutateAsync({ id: product.id, activate });
      onClose();
    } catch {
      // The error message is shown below.
    }
  };

  return (
    <Modal
      open={product !== null}
      title={activate ? "Activar producto" : "Desactivar producto"}
      onClose={() => {
        changeStatus.reset();
        onClose();
      }}
    >
      {product && (
        <div className="space-y-4 text-sm">
          <p>
            {activate
              ? `¿Activar ${product.code} · ${product.name}? Volverá a estar disponible para nuevas cotizaciones.`
              : `¿Desactivar ${product.code} · ${product.name}? No se podrá seleccionar en nuevas cotizaciones, pero seguirá visible en el historial.`}
          </p>
          {changeStatus.error && (
            <Alert tone="danger">
              {changeStatus.error.message}
            </Alert>
          )}
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={onClose}>
              Cancelar
            </Button>
            <Button
              variant={activate ? "primary" : "danger"}
              loading={changeStatus.isPending}
              onClick={confirm}
            >
              {activate ? "Activar" : "Desactivar"}
            </Button>
          </div>
        </div>
      )}
    </Modal>
  );
}
