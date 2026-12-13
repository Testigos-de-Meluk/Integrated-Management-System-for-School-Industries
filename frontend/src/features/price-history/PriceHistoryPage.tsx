import { BackButton } from "@/shared/ui/BackButton";
import { useState, type FormEvent, type ReactNode } from "react";
import { Link, useParams } from "react-router";

import { ProductPicker } from "@/features/products/ProductPicker";
import { ApiError } from "@/shared/api/http";
import { formatCOP, formatDateShort } from "@/shared/format";
import { Button } from "@/shared/ui/Button";
import { buttonClass } from "@/shared/ui/buttonStyles";

import {
  IMPORT_STATUS_LABELS,
  IMPORT_STATUS_TONES,
  SAMPLE_STATUS_LABELS,
  useImport,
  useImports,
  useReviewSample,
  useSamples,
  useUploadChat,
  type PriceImport,
  type PriceSample,
  type SampleStatus,
} from "./api";
import { Badge, Alert, Loading } from "@/shared/ui/Feedback";

const dateTime = new Intl.DateTimeFormat("es-CO", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "America/Bogota",
});
const inputClass =
  "field";

const message = (err: unknown, fallback: string) => (err instanceof ApiError ? err.message : fallback);

/**
 * WhatsApp price history (FR-02-24, US 2.42, US 2.43): upload an exported chat, the AI extracts
 * candidate prices, and each one is matched to a catalog product and confirmed or discarded. The
 * confirmed prices only feed the price ranges of products without approved quotations.
 */
export function PriceHistoryPage() {
  const [page, setPage] = useState(1);
  const imports = useImports(page);
  const batches = imports.data?.results ?? [];

  return (
    <div className="mx-auto max-w-7xl">
      <div className="page-header block">
        <h1 className="page-title">Historial de precios de WhatsApp</h1>
        <p className="page-description">Los precios confirmados ayudan a estimar productos sin cotizaciones aprobadas. No cambian el catálogo.</p>
      </div>

      <UploadForm onUploaded={() => undefined} />

      <h2 className="mt-8 mb-2 section-title">Importaciones</h2>
      <div className="table-wrap">
        <table className="w-full min-w-[760px] text-left text-sm">
          <thead className="table-head">
            <tr>
              <th scope="col" className="px-4 py-3">Subido</th>
              <th scope="col" className="px-4 py-3">Archivo</th>
              <th scope="col" className="px-4 py-3">Estado</th>
              <th scope="col" className="px-4 py-3">Muestras</th>
              <th scope="col" className="px-4 py-3" />
            </tr>
          </thead>
          <tbody>
            {imports.isPending ? (
              <Row cols={5}><Loading>Cargando…</Loading></Row>
            ) : imports.isError ? (
              <Row cols={5} error>{message(imports.error, "No fue posible cargar las importaciones.")}</Row>
            ) : batches.length === 0 ? (
              <Row cols={5}>Todavía no se ha importado ningún chat.</Row>
            ) : (
              batches.map((batch) => (
                <tr key={batch.id} className={`border-t border-slate-100 align-top`}>
                  <td className="px-4 py-3 whitespace-nowrap">
                    {dateTime.format(new Date(batch.uploaded_at))}
                    <p className="text-xs text-slate-500">{batch.uploaded_by_name}</p>
                  </td>
                  <td className="px-4 py-3">
                    <p className="font-mono text-xs">{batch.file_name}</p>
                    {/* A fragment is a price message with its context; one may hold several prices (samples). */}
                    <p className="text-xs text-slate-500">
                      {batch.fragments} {batch.fragments === 1 ? "fragmento analizado" : "fragmentos analizados"}
                    </p>
                  </td>
                  <td className="px-4 py-3">
                    <Badge tone={IMPORT_STATUS_TONES[batch.status]}>
                      {IMPORT_STATUS_LABELS[batch.status]}
                    </Badge>
                    {batch.failure_detail && <p className="mt-1 text-xs text-danger-700">{batch.failure_detail}</p>}
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-600">
                    {batch.status === "FAILED" || batch.pending + batch.confirmed + batch.discarded === 0 ? (
                      "—"
                    ) : (
                      <>
                        {/* What still needs work stands out; zeros fade. */}
                        <span className={batch.pending > 0 ? "font-semibold text-warning-800" : "text-slate-500"}>
                          {batch.pending} {batch.pending === 1 ? "pendiente" : "pendientes"}
                        </span>
                        {" · "}
                        <span className={batch.confirmed > 0 ? "" : "text-slate-500"}>
                          {batch.confirmed} {batch.confirmed === 1 ? "confirmada" : "confirmadas"}
                        </span>
                        {" · "}
                        <span className={batch.discarded > 0 ? "" : "text-slate-500"}>
                          {batch.discarded} {batch.discarded === 1 ? "descartada" : "descartadas"}
                        </span>
                      </>
                    )}
                  </td>
                  <td className="px-4 py-3 text-right">
                    {/* A failed import has nothing to review: it is uploaded again. */}
                    {batch.status !== "FAILED" && batch.pending + batch.confirmed + batch.discarded > 0 && (
                      // The review is a page of its own (Historial de precios / archivo), like quotations.
                      <Link to={`/historial-precios/${batch.id}`} className={buttonClass()}>
                        {batch.pending > 0 ? "Revisar" : "Ver"}
                      </Link>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
      {imports.data && imports.data.total_pages > 1 && (
        <div className="mt-3 flex items-center justify-end gap-2 text-sm text-slate-600">
          <Button shortcut="prev-page" variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Anterior</Button>
          <span>Página {imports.data.page} de {imports.data.total_pages}</span>
          <Button shortcut="next-page" variant="secondary" disabled={page >= imports.data.total_pages} onClick={() => setPage(page + 1)}>
            Siguiente
          </Button>
        </div>
      )}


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
            ? `Se leyó el chat: ${batch.fragments} ${batch.fragments === 1 ? "fragmento" : "fragmentos"} con precio. La IA ${batch.fragments === 1 ? "lo" : "los"} está procesando…`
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
    <form onSubmit={submit} className="card p-4 text-sm">
      <div className="flex flex-wrap items-end gap-3">
        <div className="min-w-72 flex-1">
          <span id="chat-file-label" className="mb-2 block text-sm font-medium text-slate-700">
            Chat exportado (.txt, .md o .zip, máximo 5 MB)
          </span>
          {/* Our own file picker: drop the file here or click to choose it. The real input stays
              (visually hidden) for the keyboard and screen readers. */}
          <label
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              const dropped = e.dataTransfer.files?.[0];
              if (dropped) setFile(dropped);
            }}
            className="flex cursor-pointer items-center gap-3 rounded-(--radius-control) border-2 border-dashed border-slate-300 bg-slate-50 px-4 py-3 transition-colors hover:border-accent-600 focus-within:border-accent-600 focus-within:ring-2 focus-within:ring-accent-600"
          >
            <input type="file" accept=".txt,.md,.zip" className="sr-only" aria-labelledby="chat-file-label"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
            <span className={file ? "font-medium text-slate-900" : "text-slate-600"}>
              {file ? file.name : "Arrastre el archivo aquí o haga clic para elegirlo"}
            </span>
          </label>
        </div>
        {askOrder && (
          <label className="field-label">
            Las fechas del chat están como
            <select className={inputClass} value={dateOrder} onChange={(e) => setDateOrder(e.target.value as "" | "DMY" | "MDY")}>
              <option value="">Elija…</option>
              <option value="DMY">día/mes (28/11/26)</option>
              <option value="MDY">mes/día (11/28/26)</option>
            </select>
          </label>
        )}
        <Button icon="upload" type="submit" disabled={!file || upload.isPending || (askOrder && !dateOrder)}>
          {upload.isPending ? "Leyendo…" : "Importar chat"}
        </Button>
      </div>
      <p className="mt-3 text-xs text-slate-500">
        En WhatsApp: abra el chat → ⋮ / nombre del contacto → «Exportar chat» → «Sin archivos». El archivo se lee y se
        descarta; antes de enviar fragmentos a la IA se quitan nombres, teléfonos y correos.
      </p>
      {notice && (
        <Alert tone={notice.tone === "ok" ? "success" : "danger"} className="mt-3">
          {notice.text}
        </Alert>
      )}
    </form>
  );
}

/** One import's samples to review, on its own page with the width a work table needs. */
export function PriceImportPage() {
  const { importId = "" } = useParams();
  const batch = useImport(importId);
  return (
    <div className="mx-auto max-w-7xl">
      <BackButton to="/historial-precios" label="Volver al historial de precios" />
      <div className="page-header block">
        <p className="page-eyebrow"><Link to="/historial-precios">Historial de precios</Link> / {batch.data?.file_name ?? "…"}</p>
        <h1 className="page-title">Revisión de {batch.data?.file_name ?? "la importación"}</h1>
      </div>
      {batch.isPending ? (
        <Loading>Cargando la importación…</Loading>
      ) : batch.isError || !batch.data ? (
        <Alert tone="danger">No fue posible cargar la importación.</Alert>
      ) : (
        <Review batch={batch.data} />
      )}
    </div>
  );
}

function Review({ batch }: { batch: PriceImport }) {
  const [status, setStatus] = useState<SampleStatus | "">("PENDING_REVIEW");
  const [page, setPage] = useState(1);
  const samples = useSamples(batch.id, status, page);
  const rows = samples.data?.results ?? [];

  return (
    <section>
      <div className="mb-2 flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm text-slate-600">
            Asocie cada precio a un producto del catálogo, corrija cantidad o precio si hace falta (IVA incluido) y
            confírmelo, o descártelo.
          </p>
        </div>
        <label className="field-label">
          Mostrar
          <select className={inputClass} value={status} onChange={(e) => { setStatus(e.target.value as SampleStatus | ""); setPage(1); }}>
            <option value="PENDING_REVIEW">Pendientes</option>
            <option value="CONFIRMED">Confirmadas</option>
            <option value="DISCARDED">Descartadas</option>
            <option value="">Todas</option>
          </select>
        </label>
      </div>
      <div className="table-wrap">
        <table className="w-full min-w-[1000px] text-left text-sm">
          <thead className="table-head">
            <tr>
              <th scope="col" className="px-4 py-3">Fecha</th>
              <th scope="col" className="px-4 py-3">Texto del chat</th>
              <th scope="col" className="px-4 py-3">Producto del catálogo</th>
              <th scope="col" className="px-4 py-3">Cantidad</th>
              <th scope="col" className="px-4 py-3">Precio unitario</th>
              <th scope="col" className="px-4 py-3" />
            </tr>
          </thead>
          <tbody>
            {samples.isPending ? (
              <Row cols={6}><Loading>Cargando…</Loading></Row>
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
          <Button shortcut="prev-page" variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Anterior</Button>
          <span>Página {samples.data.page} de {samples.data.total_pages}</span>
          <Button shortcut="next-page" variant="secondary" disabled={page >= samples.data.total_pages} onClick={() => setPage(page + 1)}>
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
    <tr className="table-row align-top">
      <td className="px-4 py-3 whitespace-nowrap">{formatDateShort(sample.observed_on)}</td>
      <td className="max-w-xs px-4 py-3 text-slate-700">{sample.extracted_product_text}</td>
      <td className="w-72 px-4 py-3">
        {product ? (
          <div className="flex items-start justify-between gap-2">
            <span>
              {product.name} <span className="text-xs text-slate-500">{product.code}</span>
            </span>
            {pending && (
              <button type="button" className="text-xs text-accent-700 hover:underline" onClick={() => setProduct(null)}>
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
      {/* Thousands separators while typing ("415.000"): 650000 and 65000 are told apart at a glance. */}
      <td className="w-40 px-4 py-3">
        {pending ? (
          <input inputMode="numeric" aria-label={`Precio unitario de ${sample.extracted_product_text}`}
            className={`${inputClass} text-right tabular-nums`}
            value={price ? Number(price).toLocaleString("es-CO") : ""}
            onChange={(e) => setPrice(e.target.value.replace(/\D/g, ""))} />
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
        {error && <p role="alert" className="mt-2 text-right text-xs text-danger-700">{error}</p>}
      </td>
    </tr>
  );
}

function Row({ cols, error = false, children }: { cols: number; error?: boolean; children: ReactNode }) {
  return (
    <tr>
      <td colSpan={cols} className={`px-4 py-10 text-center ${error ? "text-danger-700" : "text-slate-500"}`}>
        {children}
      </td>
    </tr>
  );
}
