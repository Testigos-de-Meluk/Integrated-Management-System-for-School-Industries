import { describe, expect, it, vi } from "vitest";

import { itemsText, todayIso } from "./format";

describe("work order formats", () => {
  it("summarizes the first items and how many more there are", () => {
    const items = [
      { description: "Silla escolar", quantity: 40 },
      { description: "Mesa", quantity: 10 },
      { description: "Tablero", quantity: 2 },
      { description: "Locker", quantity: 1 },
    ];
    expect(itemsText(items)).toBe("Silla escolar × 40, Mesa × 10 y 2 más");
    expect(itemsText(items.slice(0, 2))).toBe("Silla escolar × 40, Mesa × 10");
    expect(itemsText(items, 1)).toBe("Silla escolar × 40 y 3 más");
  });

  it("today is the date in Bogotá, not in UTC", () => {
    vi.useFakeTimers({ now: new Date("2026-12-01T03:00:00Z") });
    expect(todayIso()).toBe("2026-11-30");
    vi.useRealTimers();
  });
});
