import { useState, type ReactNode } from "react";
import { Link } from "react-router";

import { ApiError } from "@/shared/api/http";
import { formatCOP, formatDateOnly } from "@/shared/format";
import { Button } from "@/shared/ui/Button";

import { downloadWeeklyReport, useWeeklyReport } from "./api";
import { Alert, Loading } from "@/shared/ui/Feedback";

/** YYYY-MM-DD of the Monday of the week that contains ``iso``, shifted by ``weeks``. */
function monday(iso: string, weeks = 0): string {
  const [y, m, d] = iso.split("-").map(Number);
  const day = new Date(Date.UTC(y, m - 1, d));
  const offset = (day.getUTCDay() + 6) % 7;
  day.setUTCDate(day.getUTCDate() - offset + weeks * 7);
  return day.toISOString().slice(0, 10);
}

const today = () => new Intl.DateTimeFormat("en-CA", { timeZone: "America/Bogota" }).format(new Date());

/** Weekly report (Monday–Sunday), with the previous weeks and a PDF download. */
export function WeeklyReportPage() {
  const thisWeek = monday(today());
  const [week, setWeek] = useState(thisWeek);
  const [error, setError] = useState<string | null>(null);
  const [downloading, setDownloading] = useState(false);
  const { data, isPending, isError } = useWeeklyReport(week);

  const download = async () => {
    setError(null);
    setDownloading(true);
    try {
      await downloadWeeklyReport(week);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No fue posible descargar el informe.");
    } finally {
      setDownloading(false);
    }
  };

  return (
    <div className="mx-auto max-w-5xl">
      <div className="page-header">
        <div>
          <p className="page-eyebrow"><Link to="/">Inicio</Link> / Informe semanal</p>
          <h1 className="page-title">Informe semanal</h1>
          {data && (
            <p className="page-description">
              Semana del {formatDateOnly(data.first_day)} al {formatDateOnly(data.last_day)}. Se envía por correo a los
              administradores cada lunes a las 7:00 a. m.
            </p>
          )}
        </div>
        <div className="flex gap-2">
          <Button variant="secondary" icon="chevron-left" shortcut="prev-page" onClick={() => setWeek(monday(week, -1))}>Semana anterior</Button>
          <Button iconEnd="chevron-right" shortcut="next-page" variant="secondary" disabled={week >= thisWeek} onClick={() => setWeek(monday(week, 1))}>Semana siguiente</Button>
          <Button icon="download" loading={downloading} onClick={download}>Descargar PDF</Button>
        </div>
      </div>
      {error && <Alert tone="danger" className="mb-4">{error}</Alert>}

      {isPending ? (
        <Loading>Cargando el informe…</Loading>
      ) : isError || !data ? (
        <Alert tone="danger">No fue posible cargar el informe.</Alert>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          <Section title="Cotizaciones">
            <Metric label="Solicitudes recibidas" value={data.received} />
            <Metric label="Aprobadas" value={data.approved} />
            <Metric label="Rechazadas" value={data.rejected} />
            <Metric label="Recibidas que siguen pendientes" value={data.still_pending} />
            <Metric label="Tasa de aprobación" value={data.approval_rate === null ? "—" : `${data.approval_rate.toLocaleString("es-CO")} %`} />
            <Metric label="Monto aprobado (IVA incluido)" value={formatCOP(data.approved_total)} />
            <Metric
              label="Tiempo promedio de respuesta"
              value={data.average_response_business_days === null ? "—" : `${data.average_response_business_days.toLocaleString("es-CO")} días hábiles`}
            />
          </Section>
          <Section title="Órdenes de trabajo">
            <Metric label="Generadas" value={data.work_orders_generated} />
            <Metric label="Exportadas a Odoo" value={data.work_orders_exported} />
            <Metric label="Despachadas" value={data.work_orders_dispatched} />
            <Metric label="Despachadas a tiempo" value={data.dispatched_on_time} />
            <Metric label="Despachadas con atraso" value={data.dispatched_late} urgent={data.dispatched_late > 0} />
            <Metric label="Anuladas" value={data.work_orders_cancelled} />
          </Section>
          <Section title="Productos más cotizados" wide>
            {data.top_products.length === 0 ? (
              <p className="text-sm text-slate-500">No se recibieron cotizaciones esta semana.</p>
            ) : (
              <table className="w-full text-left text-sm">
                <thead className="text-left text-xs font-semibold tracking-wide text-slate-600 uppercase">
                  <tr><th scope="col" className="py-2">Producto</th><th scope="col" className="py-2 text-right">Cotizaciones</th><th scope="col" className="py-2 text-right">Unidades</th></tr>
                </thead>
                <tbody>
                  {data.top_products.map((p) => (
                    <tr key={p.code} className="table-row">
                      <td className="py-2">{p.description} <span className="text-xs text-slate-500">{p.code}</span></td>
                      <td className="py-2 text-right">{p.quotations}</td>
                      <td className="py-2 text-right">{p.units.toLocaleString("es-CO")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </Section>
        </div>
      )}
    </div>
  );
}

function Section({ title, wide = false, children }: { title: string; wide?: boolean; children: ReactNode }) {
  return (
    <section className={`card p-4 ${wide ? "md:col-span-2" : ""}`}>
      <h2 className="mb-2 section-title">{title}</h2>
      {children}
    </section>
  );
}

function Metric({ label, value, urgent = false }: { label: string; value: ReactNode; urgent?: boolean }) {
  return (
    <div className="flex justify-between border-t border-slate-100 py-1.5 text-sm first:border-t-0">
      <span className="text-slate-600">{label}</span>
      <span className={`font-medium ${urgent ? "text-danger-700" : ""}`}>{value}</span>
    </div>
  );
}
