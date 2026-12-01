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
