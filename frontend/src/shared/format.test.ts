import { describe, expect, it } from "vitest";

import { dateFormat, formatCOP, formatDateOnly, formatRange } from "./format";

describe("display formats", () => {
  it("formats whole Colombian pesos with dots", () => {
    expect(formatCOP("9800000")).toBe("$9.800.000");
    expect(formatCOP(150000)).toBe("$150.000");
    expect(formatCOP("0")).toBe("$0");
  });

  it("formats a price range, a single price, or the placeholder", () => {
    expect(formatRange("120000", "150000")).toBe("$120.000 – $150.000");
    expect(formatRange("150000", "150000")).toBe("$150.000");
    expect(formatRange(null, null)).toBe("Precio por confirmar");
    expect(formatRange("1", null, "—")).toBe("—");
  });

  it("shows a date without time as that same day (no time-zone shift)", () => {
    expect(formatDateOnly("2026-12-07")).toBe("7 de diciembre de 2026");
    expect(formatDateOnly("2027-01-01")).toBe("1 de enero de 2027");
  });

  it("shows timestamps in Bogotá time", () => {
    // 03:00 UTC on 1 December is still 30 November in Bogotá (UTC-5).
    expect(dateFormat.format(new Date("2026-12-01T03:00:00Z"))).toBe("30 de noviembre de 2026");
  });
});
