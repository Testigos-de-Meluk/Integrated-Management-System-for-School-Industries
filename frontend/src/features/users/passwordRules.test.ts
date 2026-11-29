import { describe, expect, it } from "vitest";
import { z } from "zod";

import { PASSWORD_RULE, refinePassword, satisfiesPolicy } from "./passwordRules";

describe("password policy (same rule as the backend, FR-01-11)", () => {
  it.each([
    ["Segura#2026", true],
    ["Ñandú#2026x", true], // any cased letter counts, as str.isupper()/islower() in Python
    ["corta#1A", true],
    ["Corta#1", false], // 7 characters
    ["sinmayuscula#1", false],
    ["SINMINUSCULA#1", false],
    ["SinNumero#", false],
    ["SinEspecial1", false],
    [`Aa1#${"x".repeat(61)}`, false], // 65 characters
  ])("%s → %s", (password, valid) => {
    expect(satisfiesPolicy(password)).toBe(valid);
  });

  const schema = z
    .object({ password: z.string().optional(), generate_password: z.boolean() })
    .superRefine(refinePassword);

  it("accepts a generated password without asking for one", () => {
    expect(schema.safeParse({ generate_password: true }).success).toBe(true);
  });

  it("asks for a manual password, and explains the rule when it is weak", () => {
    const missing = schema.safeParse({ generate_password: false, password: "" });
    expect(missing.error?.issues[0]).toMatchObject({
      path: ["password"],
      message: "Ingrese una contraseña o solicite una generada automáticamente.",
    });
    const weak = schema.safeParse({ generate_password: false, password: "debil" });
    expect(weak.error?.issues[0].message).toBe(PASSWORD_RULE);
    expect(schema.safeParse({ generate_password: false, password: "Segura#2026" }).success).toBe(true);
  });
});
