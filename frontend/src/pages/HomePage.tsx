import type { ReactNode } from "react";
import { Link } from "react-router";

import { SystemStatus } from "@/features/system/SystemStatus";
import { useDashboard, type Task } from "@/features/reports/api";
import { useSession } from "@/shared/auth/session";
import { formatDateOnly } from "@/shared/format";
import { Alert, Loading } from "@/shared/ui/Feedback";
import { entityAfterAction } from "@/shared/auditText";

const dateTime = new Intl.DateTimeFormat("es-CO", { dateStyle: "medium", timeStyle: "short", timeZone: "America/Bogota" });
const time = new Intl.DateTimeFormat("es-CO", { timeStyle: "short", timeZone: "America/Bogota" });
const dayKey = new Intl.DateTimeFormat("en-CA", { timeZone: "America/Bogota" }); // YYYY-MM-DD in Bogotá
const dayLabel = new Intl.DateTimeFormat("es-CO", { weekday: "long", day: "numeric", month: "long", timeZone: "America/Bogota" });

/** Recent activity grouped by day (Hoy, Ayer, then the date), newest first as it arrives. */
function byDay<T extends { occurred_at: string }>(items: T[]): [string, T[]][] {
  const today = dayKey.format(new Date());
  const yesterday = dayKey.format(new Date(Date.now() - 86_400_000));
  const groups = new Map<string, T[]>();
  for (const item of items) {
    const date = new Date(item.occurred_at);
    const key = dayKey.format(date);
    const label = key === today ? "Hoy" : key === yesterday ? "Ayer" : dayLabel.format(date);
    groups.set(label, [...(groups.get(label) ?? []), item]);
  }
  return [...groups.entries()];
}

const TASK_TEXT: Record<Task["kind"], { label: string; action: string; link: (t: Task) => string; urgent?: boolean }> = {
  REVIEW_QUOTATION: { label: "Revisar cotización", action: "Revisar", link: (t) => `/cotizaciones/${t.id}` },
  GENERATE_WORK_ORDER: { label: "Generar O.T. de la cotización aprobada", action: "Generar O.T.", link: () => "/ordenes-trabajo" },
  OVERDUE_WORK_ORDER: { label: "O.T. atrasada", action: "Ver O.T.", link: (t) => `/ordenes-trabajo/${t.id}`, urgent: true },
};

/**
 * Home (Other views mockup, adapted): what is pending today. Each user sees only the sections
 * of their role; the backend leaves the others empty.
 */
export function HomePage() {
  const { user } = useSession();
  const { data, isPending, isError } = useDashboard();
  // The server status is technical: only the Superadministrador sees it.
  const isSuperadmin = user?.role === "SUPERADMIN";

  return (
    <div className="mx-auto max-w-7xl">
      <div className="page-header block">
        <h1 className="page-title">Inicio</h1>
      </div>

      {isPending ? (
        <Loading>Cargando el tablero…</Loading>
      ) : isError || !data ? (
        <Alert tone="danger">No fue posible cargar el tablero.</Alert>
      ) : (
        <>
          {/* One row of operational cards; the technical state (last backup) goes on its own line. */}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <Card value={data.pending_quotations} label="Cotizaciones por revisar" to="/cotizaciones" />
            <Card value={data.pending_export} label="O.T. pendientes de exportar a Odoo" to="/exportacion-odoo" />
            <Card value={data.to_reconcile} label="O.T. por conciliar (esperan despacho)" to="/ordenes-trabajo" />
            <Card value={data.overdue} label="O.T. atrasadas" to="/ordenes-trabajo" urgent />
            <Card value={data.pending_price_samples} label="Precios de WhatsApp por revisar" to="/historial-precios" />
          </div>
          {data.backup && <BackupLine backup={data.backup} />}

          <Steps data={data} />

          <div className="mt-6 grid gap-4 lg:grid-cols-3">
            <section className="card p-4 lg:col-span-2">
              <h2 className="section-title">Lo próximo por resolver</h2>
              <p className="mb-3 text-xs text-slate-500">Las tareas más antiguas primero.</p>
              {data.next_tasks.length === 0 ? (
                <p className="py-6 text-center text-sm text-slate-500">No hay tareas pendientes.</p>
              ) : (
                <ul className="divide-y divide-slate-100 text-sm">
                  {data.next_tasks.map((task) => {
                    const text = TASK_TEXT[task.kind];
                    return (
                      <li key={`${task.kind}-${task.id}`} className="flex flex-wrap items-center justify-between gap-2 py-2">
                        <div>
                          <p className={text.urgent ? "font-medium text-danger-700" : "font-medium"}>
                            {text.label} <span className="font-mono text-xs">{task.reference}</span>
                          </p>
                          <p className="text-xs text-slate-500">
                            {task.detail} · {task.kind === "OVERDUE_WORK_ORDER" ? "entrega acordada" : "desde"} {formatDateOnly(task.since)}
                          </p>
                        </div>
                        <Link to={text.link(task)} className="text-sm text-accent-700 hover:underline">{text.action}</Link>
                      </li>
                    );
                  })}
                </ul>
              )}
            </section>

            {data.week && (
              <section className="card p-4">
                <h2 className="section-title">Reporte de la semana</h2>
                <p className="text-xs text-slate-500">
                  {formatDateOnly(data.week.first_day)} – {formatDateOnly(data.week.last_day)} · Cotizaciones
                </p>
                <p className="mt-3 text-3xl font-semibold">{data.week.received} <span className="text-base font-normal">{data.week.received === 1 ? "solicitud" : "solicitudes"}</span></p>
                {/* Decisions of the week include requests received in earlier weeks, so a bar can
                    exceed the week's requests: scale them all against the largest number shown. */}
                {(() => {
                  const scale = Math.max(data.week.received, data.week.approved, data.week.pending, data.week.rejected);
                  return (
                    <>
                      <Bar label="Aprobadas" value={data.week.approved} total={scale} />
                      <Bar label="Pendientes" value={data.week.pending} total={scale} />
                      <Bar label="Rechazadas" value={data.week.rejected} total={scale} />
                    </>
                  );
                })()}
                <Link to="/informe-semanal" className="mt-4 inline-block rounded-md border border-slate-300 px-3 py-2 text-sm hover:bg-slate-50">
                  Ver informe
                </Link>
              </section>
            )}
          </div>

          {data.activity && (
            <section className="mt-4 card p-4">
              <h2 className="mb-2 section-title">Actividad reciente</h2>
              {byDay(data.activity).map(([day, items]) => (
                <div key={day} className="mt-2 first:mt-0">
                  <h3 className="text-xs font-semibold text-slate-600">{day}</h3>
                  <ul className="mt-1 space-y-1 text-sm">
                    {items.map((item) => (
                      <li key={item.id} className="flex gap-3">
                        <span className="w-16 shrink-0 text-xs text-slate-500 tabular-nums">{time.format(new Date(item.occurred_at))}</span>
                        <span>
                          {item.actor_name}: {item.action_label.toLowerCase()}
                          {entityAfterAction(item.action_label, item.entity_label) && ` · ${item.entity_label}`}
                          {item.reference && <span className="font-mono text-xs"> {item.reference}</span>}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
              <Link to="/bitacora" className="mt-2 inline-block text-sm text-accent-700 hover:underline">Ver bitácora</Link>
            </section>
          )}
        </>
      )}

      {isSuperadmin && (
        <div className="mt-6 border-t border-slate-200 pt-3 text-xs text-slate-500">
          <SystemStatus />
        </div>
      )}
    </div>
  );
}

/**
 * Few's rule for dashboards: highlight exceptions only. At 0 a card is quiet (grey figure); with
 * pending work it shows a blue mark; when the work is late (urgent) it turns red.
 */
function Card({ value, label, to, urgent = false }: { value: number | null; label: string; to: string; urgent?: boolean }) {
  if (value === null) return null;
  const state = value === 0 ? "quiet" : urgent ? "late" : "pending";
  const border = { quiet: "border-slate-200", pending: "border-slate-200 border-l-accent-700", late: "border-danger-300 border-l-danger-700" }[state];
  const figure = { quiet: "text-slate-500", pending: "text-slate-900", late: "text-danger-700" }[state];
  return (
    <Link to={to} className={`rounded-lg border border-l-4 bg-white p-4 transition-[background-color,box-shadow] hover:bg-slate-50 hover:shadow-sm ${border}`}>
      <p className="text-xs text-slate-600">{label}</p>
      <p className={`mt-1 text-3xl font-semibold tabular-nums ${figure}`}>{value}</p>
      {state === "quiet" && <p className="text-xs text-slate-500">Al día</p>}
    </Link>
  );
}

/** The last backup as one line under the cards: technical state, apart from the day's work. */
function BackupLine({ backup }: { backup: NonNullable<ReturnType<typeof useDashboard>["data"]>["backup"] }) {
  if (!backup) return null;
  const bad = backup.corrupted > 0 || backup.latest_integrity === "CORRUPTED" || !backup.latest_created_at;
  const state =
    backup.corrupted > 0 ? `${backup.corrupted} respaldo(s) corrupto(s)` : backup.latest_integrity === "VALID" ? "Íntegro" : "Sin verificar";
  return (
    <p className="mt-3 text-sm text-slate-600">
      <Link to="/respaldos" className="inline-flex items-center gap-2 hover:underline">
        <span aria-hidden="true" className={`h-2 w-2 rounded-full ${bad ? "bg-danger-600" : "bg-success-600"}`} />
        <span>Último respaldo:</span>
        <span className={bad ? "font-medium text-danger-700" : "font-medium text-slate-800"}>
          {backup.latest_created_at ? dateTime.format(new Date(backup.latest_created_at)) : "Todavía no hay respaldos"}
        </span>
        <span>· {state}</span>
      </Link>
    </p>
  );
}

type Step = { label: string; value: number | null; to: string; inflow?: boolean };

/**
 * The order flow (US 1.26.2) as a pipeline: one step per stage, joined by drawn connectors. Few's
 * dashboard rule: color only what needs attention. A step at 0 stays grey, a step with work is
 * blue, and the stage where most work waits (the bottleneck) is amber. The first step counts what
 * came in (last 7 days), not what waits, so it is never the bottleneck.
 */
function Steps({ data }: { data: NonNullable<ReturnType<typeof useDashboard>["data"]> }) {
  const steps: Step[] = [
    { label: "Cliente cotiza", value: data.received_last_7_days, to: "/cotizaciones", inflow: true },
    { label: "Revisión y aprobación", value: data.pending_quotations, to: "/cotizaciones" },
    { label: "Generar O.T.", value: data.approved_without_order, to: "/ordenes-trabajo" },
    { label: "Exportar a Odoo", value: data.pending_export, to: "/exportacion-odoo" },
    { label: "Conciliar (despacho)", value: data.to_reconcile, to: "/ordenes-trabajo" },
  ];
  if (steps.every((s) => s.value === null)) return null;
  const waiting = steps.filter((s) => !s.inflow && s.value !== null).map((s) => s.value as number);
  const most = Math.max(0, ...waiting);
  return (
    <section className="mt-6 card p-4" aria-labelledby="flow-title">
      <h2 id="flow-title" className="mb-4 section-title">Flujo de pedidos</h2>
      <ol className="flex flex-col gap-2 lg:flex-row lg:items-stretch lg:gap-0">
        {steps.map((step, index) => {
          const tone =
            step.value === null ? "none" : !step.inflow && step.value > 0 && step.value === most ? "bottleneck" : step.value > 0 ? "busy" : "idle";
          return (
            <li key={step.label} className="flex flex-1 items-stretch lg:min-w-0">
              <FlowStep step={step} number={index + 1} tone={tone} />
              {index < steps.length - 1 && <Connector />}
            </li>
          );
        })}
      </ol>
      <p className="mt-3 text-xs text-slate-600">
        Paso 1: solicitudes recibidas en los últimos 7 días. Pasos 2 a 5: todo lo que está pendiente hoy en
        esa etapa, sin importar cuándo llegó{most > 0 && "; en ámbar, donde más se acumula"}.
      </p>
    </section>
  );
}

const FLOW_TONES = {
  none: "border-dashed border-slate-200 text-slate-500",
  idle: "border-slate-200 bg-white text-slate-600 hover:bg-slate-50",
  busy: "border-accent-200 bg-accent-50 text-accent-900 hover:border-accent-300",
  bottleneck: "border-warning-200 bg-warning-50 text-warning-900 hover:border-warning-600",
} as const;

function FlowStep({ step, number, tone }: { step: Step; number: number; tone: keyof typeof FLOW_TONES }) {
  const body = (
    <>
      <span className="text-xs">Paso {number}</span>
      <span className="font-medium">{step.label}</span>
      {step.value !== null && <span className="mt-1 text-2xl font-semibold tabular-nums">{step.value}</span>}
    </>
  );
  const box = `flex w-full flex-col rounded-(--radius-control) border px-3 py-2 transition-colors duration-(--duration-fast) ${FLOW_TONES[tone]}`;
  // Another role's step: plain text, so the keyboard cannot open it either.
  if (step.value === null) return <p className={box}>{body}</p>;
  return (
    <Link to={step.to} className={box} aria-label={`Paso ${number}, ${step.label}: ${step.value}`}>
      {body}
    </Link>
  );
}

/** Drawn arrow between two steps: down on narrow screens, right on wide ones. Decorative. */
function Connector() {
  return (
    <span aria-hidden="true" className="flex shrink-0 items-center justify-center py-1 text-slate-400 lg:w-8 lg:py-0">
      <svg viewBox="0 0 32 16" className="h-4 w-8 rotate-90 lg:rotate-0" fill="none" stroke="currentColor" strokeWidth="1.5">
        <path d="M2 8h26M22 3l6 5-6 5" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    </span>
  );
}

function Bar({ label, value, total }: { label: string; value: number; total: number }): ReactNode {
  const percent = total ? Math.min(100, Math.round((value / total) * 100)) : 0;
  return (
    <div className="mt-2 text-xs">
      <div className="flex justify-between"><span>{label}</span><span>{value}</span></div>
      <div className="mt-1 h-2 rounded bg-slate-100"><div data-testid={`week-bar-${label}`} className="h-2 rounded bg-slate-700" style={{ width: `${percent}%` }} /></div>
    </div>
  );
}
