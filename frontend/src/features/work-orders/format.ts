import type { WorkOrderItem } from "./api";

/** Today in Bogotá as YYYY-MM-DD. */
export function todayIso(): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "America/Bogota" }).format(new Date());
}

/** "Silla × 40, Mesa × 10 y 2 más": the first items of an O.T. in one line. */
export function itemsText(items: Pick<WorkOrderItem, "description" | "quantity">[], limit = 2): string {
  const shown = items.slice(0, limit).map((i) => `${i.description} × ${i.quantity}`);
  const rest = items.length - limit;
  return rest > 0 ? `${shown.join(", ")} y ${rest} más` : shown.join(", ");
}

/**
 * Days an O.T. is late: its agreed date passed and it was not dispatched (Pendiente or Registrada
 * en Odoo). 0 when it is on time, dispatched (Conciliada) or annulled.
 */
export function daysLate(order: { status: string; agreed_delivery_date: string }, today: string): number {
  if (order.status !== "PENDING" && order.status !== "REGISTERED_IN_ACCOUNTING") return 0;
  const day = (iso: string) => Date.UTC(Number(iso.slice(0, 4)), Number(iso.slice(5, 7)) - 1, Number(iso.slice(8, 10)));
  return Math.max(0, Math.round((day(today) - day(order.agreed_delivery_date)) / 86_400_000));
}
