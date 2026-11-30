import type { ReactNode } from "react";
import { Link } from "react-router";

import { SystemStatus } from "@/features/system/SystemStatus";
import { useDashboard, type Task } from "@/features/reports/api";
import { hasPermission, useSession } from "@/shared/auth/session";
import { formatDateOnly } from "@/shared/format";

const dateTime = new Intl.DateTimeFormat("es-CO", { dateStyle: "medium", timeStyle: "short", timeZone: "America/Bogota" });

function greeting(): string {
  const hour = Number(new Intl.DateTimeFormat("es-CO", { hour: "numeric", hourCycle: "h23", timeZone: "America/Bogota" }).format(new Date()));
  return hour < 12 ? "Buenos días" : hour < 19 ? "Buenas tardes" : "Buenas noches";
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
  const firstName = user?.full_name.split(" ")[0] ?? "";
  const isAdmin = hasPermission(user, "AUDIT_LOG_VIEW");

  return (
    <div className="mx-auto max-w-7xl">
      <div className="mb-6">
        <p className="text-sm text-slate-500">Inicio</p>
        <h1 className="text-2xl font-semibold">{greeting()}, {firstName}</h1>
        <p className="text-sm text-slate-600">Estas son las tareas que necesitan su atención hoy.</p>
      </div>

      {isPending ? (
        <p className="text-sm text-slate-500">Cargando el tablero…</p>
      ) : isError || !data ? (
        <p className="rounded-md bg-red-50 p-3 text-sm text-red-800">No fue posible cargar el tablero.</p>
      ) : (
        <>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Card value={data.pending_quotations} label="Cotizaciones por revisar" to="/cotizaciones" />
            <Card value={data.pending_export} label="O.T. pendientes de exportar a Odoo" to="/exportacion-odoo" />
            <Card value={data.to_reconcile} label="O.T. por conciliar (esperan despacho)" to="/ordenes-trabajo" />
            <Card value={data.overdue} label="O.T. atrasadas" to="/ordenes-trabajo" urgent />
            <Card value={data.pending_price_samples} label="Precios de WhatsApp por revisar" to="/historial-precios" />
            {data.backup && <BackupCard backup={data.backup} />}
          </div>

          <Steps data={data} />

          <div className="mt-6 grid gap-4 lg:grid-cols-3">
            <section className="rounded-lg border border-slate-200 bg-white p-4 lg:col-span-2">
              <h2 className="text-base font-semibold">Lo próximo por resolver</h2>
              <p className="mb-3 text-xs text-slate-500">Las tareas más antiguas primero.</p>
              {data.next_tasks.length === 0 ? (
                <p className="py-6 text-center text-sm text-slate-500">No hay tareas pendientes. ¡Todo al día!</p>
              ) : (
                <ul className="divide-y divide-slate-100 text-sm">
                  {data.next_tasks.map((task) => {
                    const text = TASK_TEXT[task.kind];
                    return (
                      <li key={`${task.kind}-${task.id}`} className="flex flex-wrap items-center justify-between gap-2 py-2">
                        <div>
                          <p className={text.urgent ? "font-medium text-red-700" : "font-medium"}>
                            {text.label} <span className="font-mono text-xs">{task.reference}</span>
                          </p>
                          <p className="text-xs text-slate-500">
                            {task.detail} · {task.kind === "OVERDUE_WORK_ORDER" ? "entrega acordada" : "desde"} {formatDateOnly(task.since)}
                          </p>
                        </div>
                        <Link to={text.link(task)} className="text-sm text-red-700 hover:underline">{text.action} →</Link>
                      </li>
                    );
                  })}
                </ul>
              )}
            </section>

            {data.week && (
              <section className="rounded-lg border border-slate-200 bg-white p-4">
                <h2 className="text-base font-semibold">Reporte de la semana</h2>
                <p className="text-xs text-slate-500">
                  {formatDateOnly(data.week.first_day)} – {formatDateOnly(data.week.last_day)} · Cotizaciones
                </p>
                <p className="mt-3 text-3xl font-semibold">{data.week.received} <span className="text-base font-normal">{data.week.received === 1 ? "solicitud" : "solicitudes"}</span></p>
                <Bar label="Aprobadas" value={data.week.approved} total={data.week.received} />
                <Bar label="Pendientes" value={data.week.pending} total={data.week.received} />
                <Bar label="Rechazadas" value={data.week.rejected} total={data.week.received} />
                <Link to="/informe-semanal" className="mt-4 inline-block rounded-md border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-50">
                  Ver informe
                </Link>
              </section>
            )}
          </div>

          {data.activity && (
            <section className="mt-4 rounded-lg border border-slate-200 bg-white p-4">
              <h2 className="mb-2 text-base font-semibold">Actividad reciente</h2>
              <ul className="space-y-1 text-sm">
                {data.activity.map((item) => (
                  <li key={item.id}>
                    <span className="text-xs text-slate-500">{dateTime.format(new Date(item.occurred_at))}</span>{" "}
                    {item.actor_name}: {item.action_label.toLowerCase()} · {item.entity_label}
                    {item.reference && <span className="font-mono text-xs"> {item.reference}</span>}
                  </li>
                ))}
              </ul>
              <Link to="/bitacora" className="mt-2 inline-block text-sm text-red-700 hover:underline">Consultar bitácora →</Link>
            </section>
          )}
        </>
      )}

      {isAdmin && (
        <div className="mt-6 border-t border-slate-200 pt-3 text-xs text-slate-500">
          <SystemStatus />
        </div>
      )}
    </div>
  );
}

function Card({ value, label, to, urgent = false }: { value: number | null; label: string; to: string; urgent?: boolean }) {
  if (value === null) return null;
  return (
    <Link to={to} className={`rounded-lg border bg-white p-4 hover:bg-slate-50 ${urgent && value > 0 ? "border-red-300" : "border-slate-200"}`}>
      <p className="text-xs text-slate-500">{label}</p>
      <p className={`mt-1 text-3xl font-semibold ${urgent && value > 0 ? "text-red-700" : ""}`}>{value}</p>
    </Link>
  );
}

function BackupCard({ backup }: { backup: NonNullable<ReturnType<typeof useDashboard>["data"]>["backup"] }) {
  if (!backup) return null;
  const bad = backup.corrupted > 0 || backup.latest_integrity === "CORRUPTED" || !backup.latest_created_at;
  return (
    <Link to="/respaldos" className={`rounded-lg border bg-white p-4 hover:bg-slate-50 ${bad ? "border-red-300" : "border-slate-200"}`}>
      <p className="text-xs text-slate-500">Último respaldo</p>
      <p className={`mt-1 text-sm font-medium ${bad ? "text-red-700" : ""}`}>
        {backup.latest_created_at ? dateTime.format(new Date(backup.latest_created_at)) : "Todavía no hay respaldos"}
      </p>
      <p className="text-xs text-slate-500">
        {backup.corrupted > 0 ? `${backup.corrupted} respaldo(s) corrupto(s)` : backup.latest_integrity === "VALID" ? "Íntegro" : "Sin verificar"}
      </p>
    </Link>
  );
}

function Steps({ data }: { data: NonNullable<ReturnType<typeof useDashboard>["data"]> }) {
  const steps: { label: string; value: number | null; to: string }[] = [
    { label: "Cliente cotiza (últimos 7 días)", value: data.received_last_7_days, to: "/cotizaciones" },
    { label: "Revisión y aprobación", value: data.pending_quotations, to: "/cotizaciones" },
    { label: "Generar O.T.", value: data.approved_without_order, to: "/ordenes-trabajo" },
    { label: "Exportar a Odoo", value: data.pending_export, to: "/exportacion-odoo" },
    { label: "Conciliar (despacho)", value: data.to_reconcile, to: "/ordenes-trabajo" },
  ];
  const visible = steps.filter((s) => s.value !== null);
  if (visible.length === 0) return null;
  return (
    <section className="mt-6 rounded-lg border border-slate-200 bg-white p-4">
      <h2 className="mb-3 text-base font-semibold">El proceso, paso a paso</h2>
      <ol className="grid gap-2 sm:grid-cols-5">
        {steps.map((step, index) => (
          <li key={step.label}>
            {step.value === null ? (
              // Another role's step: plain text, so the keyboard cannot open it either.
              <p className="rounded-md border border-dashed border-slate-200 px-3 py-2 text-sm text-slate-500">
                <span className="mr-1 text-xs">{index + 1}.</span>
                {step.label}
              </p>
            ) : (
              <Link to={step.to} className="block rounded-md border border-slate-200 px-3 py-2 text-sm hover:bg-slate-50">
                <span className="mr-1 text-xs text-slate-500">{index + 1}.</span>
                {step.label}
                <span className="ml-1 font-semibold">· {step.value}</span>
              </Link>
            )}
          </li>
        ))}
      </ol>
    </section>
  );
}

function Bar({ label, value, total }: { label: string; value: number; total: number }): ReactNode {
  const percent = total ? Math.round((value / total) * 100) : 0;
  return (
    <div className="mt-2 text-xs">
      <div className="flex justify-between"><span>{label}</span><span>{value}</span></div>
      <div className="mt-1 h-1.5 rounded bg-slate-100"><div className="h-1.5 rounded bg-slate-700" style={{ width: `${percent}%` }} /></div>
    </div>
  );
}
