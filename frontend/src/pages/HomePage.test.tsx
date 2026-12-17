import { screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";

import { WeeklyReportPage } from "@/features/reports/WeeklyReportPage";
import { renderPage, signIn } from "@/test/render";
import { server } from "@/test/server";

import { HomePage } from "./HomePage";

const adminDashboard = {
  pending_quotations: 2,
  received_last_7_days: 5,
  approved_without_order: 1,
  pending_export: 3,
  to_reconcile: 4,
  overdue: 1,
  pending_price_samples: 6,
  backup: { latest_file_name: "x.enc", latest_created_at: "2026-11-30T23:00:00Z", latest_integrity: "VALID", corrupted: 0 },
  next_tasks: [
    { kind: "REVIEW_QUOTATION", id: "q1", reference: "COT-20261125-00007", detail: "Colegio Prueba", since: "2026-11-25" },
    { kind: "OVERDUE_WORK_ORDER", id: "w1", reference: "OT-20261110-00002", detail: "Colegio Prueba", since: "2026-11-20" },
  ],
  week: { first_day: "2026-11-30", last_day: "2026-12-06", received: 1, approved: 1, rejected: 0, pending: 0 },
  activity: [
    { id: "a1", occurred_at: "2026-12-01T15:00:00Z", actor_name: "Ana Prueba", action_label: "Aprobó", entity_label: "Cotización", reference: "COT-20261125-00007" },
  ],
};

const operatorDashboard = {
  ...adminDashboard,
  pending_quotations: null,
  received_last_7_days: null,
  approved_without_order: null,
  pending_price_samples: null,
  backup: null,
  next_tasks: [],
  week: null,
  activity: null,
};

function dashboard(data: object) {
  server.use(
    http.get("/api/reports/dashboard/", () => HttpResponse.json(data)),
    http.get("/api/health/", () => HttpResponse.json({ status: "ok", checks: { database: "ok", redis: "ok" } })),
  );
}

describe("HomePage: what is pending today, per role", () => {
  it("the Administrador sees every card, the 5 steps, the next tasks, the week and the activity", async () => {
    signIn("ADMIN");
    dashboard(adminDashboard);
    renderPage(<HomePage />);
    expect(await screen.findByText("Cotizaciones por revisar")).toBeInTheDocument();
    expect(screen.getByText("Precios de WhatsApp por revisar")).toBeInTheDocument();
    expect(screen.getByText("Último respaldo:")).toBeInTheDocument();
    expect(screen.getByText("· Íntegro")).toBeInTheDocument();
    expect(screen.getByText("Flujo de pedidos")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Revisar" })).toHaveAttribute("href", "/cotizaciones/q1");
    expect(screen.getByRole("link", { name: "Ver O.T." })).toHaveAttribute("href", "/ordenes-trabajo/w1");
    expect(screen.getByText("solicitud")).toBeInTheDocument(); // singular: "1 solicitud"
    expect(screen.getByText("Actividad reciente")).toBeInTheDocument();
    expect(await screen.findByText(/Ana Prueba: aprobó · Cotización/)).toBeInTheDocument();
  });

  it("keeps the week's bars inside the card when more requests were decided than received", async () => {
    // Regression: 4 approvals of older requests against 3 received drew a bar of 133 %.
    signIn("ADMIN");
    dashboard({ ...adminDashboard, week: { ...adminDashboard.week, received: 3, approved: 4, pending: 0, rejected: 1 } });
    renderPage(<HomePage />);
    expect(await screen.findByText("Reporte de la semana")).toBeInTheDocument();
    expect(screen.getByTestId("week-bar-Aprobadas").style.width).toBe("100%");
    expect(screen.getByTestId("week-bar-Pendientes").style.width).toBe("0%");
    expect(screen.getByTestId("week-bar-Rechazadas").style.width).toBe("25%");
  });

  it("only the Superadministrador sees the server status; the flow marks where work piles up", async () => {
    signIn("ADMIN");
    dashboard(adminDashboard);
    const { unmount } = renderPage(<HomePage />);
    expect(await screen.findByText("Flujo de pedidos")).toBeInTheDocument();
    expect(screen.queryByText(/Servidor:/)).not.toBeInTheDocument();
    // to_reconcile (4) is the stage where most work waits: it is the bottleneck, in amber.
    expect(screen.getByRole("link", { name: "Paso 5, Conciliar (despacho): 4" }).className).toContain("bg-warning-50");
    expect(screen.getByRole("link", { name: "Paso 1, Cliente cotiza: 5" }).className).toContain("bg-accent-50");
    unmount();

    signIn("SUPERADMIN");
    renderPage(<HomePage />);
    expect(await screen.findByText(/Servidor: operativo/)).toBeInTheDocument();
  });

  it("the Operador sees only the work order sections", async () => {
    signIn("OPERATOR");
    dashboard(operatorDashboard);
    renderPage(<HomePage />);
    expect(await screen.findByText("O.T. pendientes de exportar a Odoo")).toBeInTheDocument();
    expect(screen.queryByText("Cotizaciones por revisar")).not.toBeInTheDocument();
    expect(screen.queryByText("Último respaldo:")).not.toBeInTheDocument();
    expect(screen.queryByText("Reporte de la semana")).not.toBeInTheDocument();
    expect(screen.queryByText("Actividad reciente")).not.toBeInTheDocument();
    expect(screen.getByText("No hay tareas pendientes.")).toBeInTheDocument();
    // Regression: the steps of other roles were links that the keyboard could still open.
    expect(screen.getByText("Revisión y aprobación")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Revisión y aprobación/ })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Exportar a Odoo/ })).toBeInTheDocument();
  });

  it("warns about corrupted backups and says when the dashboard cannot load", async () => {
    signIn("ADMIN");
    dashboard({ ...adminDashboard, backup: { ...adminDashboard.backup, corrupted: 2 } });
    const { unmount } = renderPage(<HomePage />);
    expect(await screen.findByText("· 2 respaldo(s) corrupto(s)")).toBeInTheDocument();
    unmount();

    server.use(http.get("/api/reports/dashboard/", () => HttpResponse.json({ detail: "x", errors: {} }, { status: 500 })));
    renderPage(<HomePage />);
    expect(await screen.findByText("No fue posible cargar el tablero.")).toBeInTheDocument();
  });
});

const report = {
  first_day: "2026-11-23",
  last_day: "2026-11-29",
  received: 4,
  approved: 3,
  rejected: 1,
  still_pending: 0,
  approval_rate: 75,
  approved_total: "7500000",
  average_response_business_days: 1.5,
  work_orders_generated: 2,
  work_orders_exported: 2,
  work_orders_dispatched: 2,
  dispatched_on_time: 1,
  dispatched_late: 1,
  work_orders_cancelled: 0,
  top_products: [{ code: "SIL-501", description: "Silla escolar", quotations: 3, units: 1200 }],
};

describe("WeeklyReportPage", () => {
  it("shows the week's indicators and moves to the previous week", async () => {
    vi.useFakeTimers({ toFake: ["Date"], now: new Date("2026-11-28T15:00:00Z") });
    signIn("ADMIN");
    const weeks: string[] = [];
    server.use(
      http.get("/api/reports/weekly/", ({ request }) => {
        weeks.push(new URL(request.url).searchParams.get("week")!);
        return HttpResponse.json(report);
      }),
    );
    const { user } = renderPage(<WeeklyReportPage />);
    expect(await screen.findByText("$7.500.000")).toBeInTheDocument();
    expect(screen.getByText("75 %")).toBeInTheDocument();
    expect(screen.getByText("1,5 días hábiles")).toBeInTheDocument();
    expect(screen.getByText("1.200")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Semana siguiente" })).toBeDisabled();

    await user.click(screen.getByRole("button", { name: "Semana anterior" }));
    await vi.waitFor(() => expect(weeks.at(-1)).toBe("2026-11-16"));
    expect(weeks[0]).toBe("2026-11-23");
    vi.useRealTimers();
  });

  it("explains when the PDF cannot be downloaded", async () => {
    signIn("ADMIN");
    server.use(
      http.get("/api/reports/weekly/", () => HttpResponse.json({ ...report, top_products: [], approval_rate: null })),
      http.get("/api/reports/weekly/pdf/", () => HttpResponse.json({ detail: "Semana no válida.", errors: {} }, { status: 400 })),
    );
    const { user } = renderPage(<WeeklyReportPage />);
    expect(await screen.findByText("No se recibieron cotizaciones esta semana.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Descargar PDF" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Semana no válida.");
  });
});
