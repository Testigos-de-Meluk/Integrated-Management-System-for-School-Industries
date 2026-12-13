import { describe, expect, it, vi } from "vitest";

import { ApiError } from "@/shared/api/http";

import { applyServerErrors } from "./serverErrors";

describe("applyServerErrors", () => {
  const values = { email: "", full_name: "" };

  it("puts each field error under its input and returns no general message", () => {
    const setError = vi.fn();
    const error = new ApiError(400, {
      detail: "Revise los datos.",
      errors: { email: ["El correo ya está registrado.", "Otro"] },
    });
    expect(applyServerErrors(error, values, setError)).toBeNull();
    expect(setError).toHaveBeenCalledExactlyOnceWith("email", { message: "El correo ya está registrado." });
  });

  it("returns the server's message when no field of the form matches", () => {
    const setError = vi.fn();
    const error = new ApiError(409, { detail: "La cuenta está inactiva.", errors: { other: ["x"] } });
    expect(applyServerErrors(error, values, setError)).toBe("La cuenta está inactiva.");
    expect(setError).not.toHaveBeenCalled();
  });

  it("explains a connection failure", () => {
    expect(applyServerErrors(new TypeError("Failed to fetch"), values, vi.fn())).toBe(
      "No fue posible conectar con el servidor. Intente de nuevo.",
    );
  });
});
