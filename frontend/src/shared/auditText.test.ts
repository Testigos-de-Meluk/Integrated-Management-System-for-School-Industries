import { describe, expect, it } from "vitest";

import { entityAfterAction } from "./auditText";

describe("entityAfterAction", () => {
  it("leaves the entity out when the action already names it", () => {
    expect(entityAfterAction("Cierre de sesión", "Sesión")).toBeNull();
    expect(entityAfterAction("Creación de respaldo", "Respaldo")).toBeNull();
    expect(entityAfterAction("Aprobación", "Cotización")).toBe("Cotización");
  });
});
