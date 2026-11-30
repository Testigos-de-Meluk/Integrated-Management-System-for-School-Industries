import { useState, type FormEvent, type ReactNode } from "react";

import { ProductPicker } from "@/features/products/ProductPicker";
import { ApiError } from "@/shared/api/http";
import { formatCOP, formatDateOnly } from "@/shared/format";
import { Button } from "@/shared/ui/Button";

import {
  IMPORT_STATUS_LABELS,
  IMPORT_STATUS_STYLES,
  SAMPLE_STATUS_LABELS,
  useImports,
  useReviewSample,
  useSamples,
  useUploadChat,
  type PriceImport,
  type PriceSample,
  type SampleStatus,
} from "./api";

const dateTime = new Intl.DateTimeFormat("es-CO", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "America/Bogota",
});
const inputClass =
  "w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-slate-500";

const message = (err: unknown, fallback: string) => (err instanceof ApiError ? err.message : fallback);

/**
 * WhatsApp price history (FR-02-24, US 2.42, US 2.43): upload an exported chat, the AI extracts
 * candidate prices, and each one is matched to a catalog product and confirmed or discarded. The
 * confirmed prices only feed the price ranges of products without approved quotations.
 */
export function PriceHistoryPage() {
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<string | null>(null);
  const imports = useImports(page);
  const batches = imports.data?.results ?? [];
  const current = batches.find((b) => b.id === selected) ?? null;

  return (
    <div className="mx-auto max-w-7xl">
      <div className="mb-6">
        <p className="text-sm text-slate-500">Inicio / Historial de precios</p>
        <h1 className="text-2xl font-semibold">Historial de precios de WhatsApp</h1>
        <p className="text-sm text-slate-600">
          Suba un chat exportado de WhatsApp para aprovechar los precios que ya se dieron. Solo se usan para estimar
          el rango de precios de productos que todavía no tienen cotizaciones aprobadas; no cambian el catálogo.
        </p>
      </div>

      <UploadForm onUploaded={(batch) => setSelected(batch.id)} />

      <h2 className="mt-8 mb-2 text-base font-semibold">Importaciones</h2>
      <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
        <table className="w-full min-w-[760px] text-left text-sm">
          <thead className="bg-slate-100 text-xs tracking-wide text-slate-600 uppercase">
            <tr>
              <th className="px-4 py-3">Subido</th>
              <th className="px-4 py-3">Archivo</th>
              <th className="px-4 py-3">Estado</th>
              <th className="px-4 py-3">Muestras</th>
              <th className="px-4 py-3" />
            </tr>
          </thead>
          <tbody>
            {imports.isPending ? (
              <Row cols={5}>Cargando…</Row>
            ) : imports.isError ? (
              <Row cols={5} error>{message(imports.error, "No fue posible cargar las importaciones.")}</Row>
            ) : batches.length === 0 ? (
              <Row cols={5}>Todavía no se ha importado ningún chat.</Row>
            ) : (
              batches.map((batch) => (
                <tr key={batch.id} className={`border-t border-slate-100 align-top ${batch.id === selected ? "bg-slate-50" : ""}`}>
                  <td className="px-4 py-3 whitespace-nowrap">
                    {dateTime.format(new Date(batch.uploaded_at))}
                    <p className="text-xs text-slate-500">{batch.uploaded_by_name}</p>
                  </td>
                  <td className="px-4 py-3">
                    <p className="font-mono text-xs">{batch.file_name}</p>
                    <p className="text-xs text-slate-500">{batch.fragments} fragmentos con precio</p>
                  </td>
                  <td className="px-4 py-3">
                    <span className={`rounded-full px-2 py-0.5 text-xs ${IMPORT_STATUS_STYLES[batch.status]}`}>
                      {IMPORT_STATUS_LABELS[batch.status]}
                    </span>
                    {batch.failure_detail && <p className="mt-1 text-xs text-red-700">{batch.failure_detail}</p>}
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-600">
                    {batch.pending} pendientes · {batch.confirmed} confirmadas · {batch.discarded} descartadas
                  </td>
                  <td className="px-4 py-3 text-right">
                    <Button variant="secondary" disabled={batch.pending + batch.confirmed + batch.discarded === 0}
                      onClick={() => setSelected(batch.id)}>
                      Revisar
                    </Button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
      {imports.data && imports.data.total_pages > 1 && (
        <div className="mt-3 flex items-center justify-end gap-2 text-sm text-slate-600">
          <Button variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Anterior</Button>
          <span>Página {imports.data.page} de {imports.data.total_pages}</span>
          <Button variant="secondary" disabled={page >= imports.data.total_pages} onClick={() => setPage(page + 1)}>
            Siguiente
          </Button>
        </div>
      )}

      {current && <Review batch={current} />}
    </div>
  );
}

function UploadForm({ onUploaded }: { onUploaded: (batch: PriceImport) => void }) {
  const upload = useUploadChat();
  const [file, setFile] = useState<File | null>(null);
  const [dateOrder, setDateOrder] = useState<"" | "DMY" | "MDY">("");
  const [askOrder, setAskOrder] = useState(false);
  const [notice, setNotice] = useState<{ tone: "ok" | "error"; text: string } | null>(null);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!file) return;
    setNotice(null);
    try {
      const batch = await upload.mutateAsync({ file, dateOrder });
      setNotice({
        tone: "ok",
        text:
          batch.fragments > 0
            ? `Se leyó el chat: ${batch.fragments} fragmentos con precio. La IA los está procesando…`
            : "Se leyó el chat, pero no se encontraron mensajes con precios.",
      });
      setFile(null);
      setAskOrder(false);
      setDateOrder("");
      onUploaded(batch);
    } catch (err) {
      if (err instanceof ApiError && err.code === "DATE_ORDER_REQUIRED") setAskOrder(true);
      setNotice({ tone: "error", text: message(err, "No fue posible importar el chat.") });
    }
  };

  return (
    <form onSubmit={submit} className="rounded-lg border border-slate-200 bg-white p-4 text-sm">
      <div className="flex flex-wrap items-end gap-3">
        <label className="text-xs text-slate-600">
          Chat exportado (.txt, .md o .zip, máximo 5 MB)
          <input type="file" accept=".txt,.md,.zip" className="mt-1 block text-sm"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
        </label>
        {askOrder && (
          <label className="text-xs text-slate-600">
            Las fechas del chat están como
            <select className={inputClass} value={dateOrder} onChange={(e) => setDateOrder(e.target.value as "" | "DMY" | "MDY")}>
              <option value="">Elija…</option>
              <option value="DMY">día/mes (28/11/26)</option>
              <option value="MDY">mes/día (11/28/26)</option>
            </select>
          </label>
        )}
        <Button type="submit" disabled={!file || upload.isPending || (askOrder && !dateOrder)}>
          {upload.isPending ? "Leyendo…" : "Importar chat"}
        </Button>
      </div>
      <p className="mt-3 text-xs text-slate-500">
        En WhatsApp: abra el chat → ⋮ / nombre del contacto → «Exportar chat» → «Sin archivos». El archivo se lee y se
        descarta; antes de enviar fragmentos a la IA se quitan nombres, teléfonos y correos.
      </p>
      {notice && (
        <p role="status" className={`mt-3 rounded-md p-3 ${notice.tone === "ok" ? "bg-green-50 text-green-800" : "bg-red-50 text-red-800"}`}>
          {notice.text}
        </p>
      )}
    </form>
  );
}

function Review({ batch }: { batch: PriceImport }) {
  const [status, setStatus] = useState<SampleStatus | "">("PENDING_REVIEW");
  const [page, setPage] = useState(1);
  const samples = useSamples(batch.id, status, page);
  const rows = samples.data?.results ?? [];

  return (
    <section className="mt-8">
      <div className="mb-2 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold">Revisión de {batch.file_name}</h2>
          <p className="text-xs text-slate-500">
            Asocie cada precio a un producto del catálogo, corrija cantidad o precio si hace falta (IVA incluido) y
            confírmelo, o descártelo.
          </p>
        </div>
        <label className="text-xs text-slate-600">
          Mostrar
          <select className={inputClass} value={status} onChange={(e) => { setStatus(e.target.value as SampleStatus | ""); setPage(1); }}>
            <option value="PENDING_REVIEW">Pendientes</option>
            <option value="CONFIRMED">Confirmadas</option>
            <option value="DISCARDED">Descartadas</option>
            <option value="">Todas</option>
          </select>
        </label>
      </div>
      <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
        <table className="w-full min-w-[1000px] text-left text-sm">
          <thead className="bg-slate-100 text-xs tracking-wide text-slate-600 uppercase">
            <tr>
              <th className="px-4 py-3">Fecha</th>
              <th className="px-4 py-3">Texto del chat</th>
              <th className="px-4 py-3">Producto del catálogo</th>
              <th className="px-4 py-3">Cantidad</th>
              <th className="px-4 py-3">Precio unitario</th>
              <th className="px-4 py-3" />
            </tr>
          </thead>
          <tbody>
            {samples.isPending ? (
              <Row cols={6}>Cargando…</Row>
            ) : rows.length === 0 ? (
              <Row cols={6}>No hay muestras en esta vista.</Row>
            ) : (
              rows.map((sample) => <SampleRow key={sample.id} sample={sample} />)
            )}
          </tbody>
        </table>
      </div>
      {samples.data && samples.data.total_pages > 1 && (
        <div className="mt-3 flex items-center justify-end gap-2 text-sm text-slate-600">
          <Button variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Anterior</Button>
          <span>Página {samples.data.page} de {samples.data.total_pages}</span>
          <Button variant="secondary" disabled={page >= samples.data.total_pages} onClick={() => setPage(page + 1)}>
            Siguiente
          </Button>
        </div>
      )}
    </section>
  );
}

function SampleRow({ sample }: { sample: PriceSample }) {
  const review = useReviewSample();
  const [product, setProduct] = useState<{ id: string; code: string; name: string } | null>(
    sample.product_id ? { id: sample.product_id, code: sample.product_code, name: sample.product_name } : null,
  );
  const [quantity, setQuantity] = useState(String(sample.quantity));
  const [price, setPrice] = useState(String(Number(sample.unit_price)));
  const [error, setError] = useState<string | null>(null);
  const pending = sample.status === "PENDING_REVIEW";

  const act = async (action: "confirm" | "discard") => {
    setError(null);
    try {
      await review.mutateAsync({
        id: sample.id,
        action,
        review: { product_id: product?.id ?? null, quantity: Number(quantity), unit_price: Number(price) },
      });
    } catch (err) {
      setError(message(err, "No fue posible guardar la muestra."));
    }
  };

  return (
    <tr className="border-t border-slate-100 align-top">
      <td className="px-4 py-3 whitespace-nowrap">{formatDateOnly(sample.observed_on)}</td>
      <td className="max-w-xs px-4 py-3 text-slate-700">{sample.extracted_product_text}</td>
      <td className="w-72 px-4 py-3">
        {product ? (
          <div className="flex items-start justify-between gap-2">
            <span>
              {product.name} <span className="text-xs text-slate-500">{product.code}</span>
            </span>
            {pending && (
              <button type="button" className="text-xs text-red-700 hover:underline" onClick={() => setProduct(null)}>
                Cambiar
              </button>
            )}
          </div>
        ) : pending ? (
          <ProductPicker compact label="Producto del catálogo" onPick={(p) => setProduct(p)} />
        ) : (
          <span className="text-slate-500">—</span>
        )}
      </td>
      <td className="w-28 px-4 py-3">
        {pending ? (
          <input type="number" min="1" aria-label={`Cantidad de ${sample.extracted_product_text}`}
            className={inputClass} value={quantity} onChange={(e) => setQuantity(e.target.value)} />
        ) : (
          sample.quantity
        )}
      </td>
      <td className="w-40 px-4 py-3">
        {pending ? (
          <input type="number" min="1" aria-label={`Precio unitario de ${sample.extracted_product_text}`}
            className={inputClass} value={price} onChange={(e) => setPrice(e.target.value)} />
        ) : (
          formatCOP(sample.unit_price)
        )}
      </td>
      <td className="px-4 py-3">
        {pending ? (
          <div className="flex justify-end gap-2">
            <Button variant="secondary" disabled={review.isPending} onClick={() => act("discard")}>Descartar</Button>
            <Button disabled={review.isPending || !product} title={product ? undefined : "Elija primero el producto"}
              onClick={() => act("confirm")}>
              Confirmar
            </Button>
          </div>
        ) : (
          <p className="text-right text-xs text-slate-500">
            {SAMPLE_STATUS_LABELS[sample.status]}
            {sample.reviewed_by_name && ` · ${sample.reviewed_by_name}`}
          </p>
        )}
        {error && <p role="alert" className="mt-2 text-right text-xs text-red-700">{error}</p>}
      </td>
    </tr>
  );
}

function Row({ cols, error = false, children }: { cols: number; error?: boolean; children: ReactNode }) {
  return (
    <tr>
      <td colSpan={cols} className={`px-4 py-10 text-center ${error ? "text-red-700" : "text-slate-500"}`}>
        {children}
      </td>
    </tr>
  );
}
