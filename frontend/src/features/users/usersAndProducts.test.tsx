import { screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { ProductsPage } from "@/features/products/ProductsPage";
import { page, renderPage, signIn } from "@/test/render";
import { server } from "@/test/server";

import type { UserAccount } from "./api";
import { UsersPage } from "./UsersPage";

const operator: UserAccount = {
  id: "u2", full_name: "Luis Operador", email: "luis.operador@example.com", job_title: "Jefe de planta",
  role: "OPERATOR", status: "ACTIVE", last_access_at: null, is_locked: true, locked_until: "2026-12-01T15:15:00Z",
};

describe("UsersPage: accounts and permissions", () => {
  function usersApi() {
    const sent: Record<string, unknown> = {};
    server.use(
      http.get("/api/users/", () => HttpResponse.json(page([operator]))),
      http.post("/api/users/", async ({ request }) => {
        sent.created = await request.json();
        return HttpResponse.json({ ...operator, id: "u3" }, { status: 201 });
      }),
      http.post("/api/users/u2/password/", async ({ request }) => {
        sent.password = await request.json();
        return HttpResponse.json(operator);
      }),
      http.post("/api/users/u2/unlock/", () => {
        sent.unlocked = true;
        return HttpResponse.json({ ...operator, is_locked: false });
      }),
    );
    return sent;
  }

  it("creates an account with a manual password that follows the policy", async () => {
    signIn("ADMIN");
    const sent = usersApi();
    const { user } = renderPage(<UsersPage />);
    expect(await screen.findByText("Luis Operador")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Crear cuenta" }));
    const form = screen.getByRole("dialog");
    await user.type(within(form).getByLabelText("Nombre completo *"), "Marta Prueba");
    await user.type(within(form).getByLabelText("Correo electrónico *"), "marta.prueba@example.com");
    await user.type(within(form).getByLabelText("Cargo *"), "Asistente");
    await user.selectOptions(within(form).getByLabelText("Rol *"), "OPERATOR");
    await user.click(within(form).getByLabelText("Ingresarla manualmente"));
    await user.type(within(form).getByLabelText("Contraseña"), "debil");
    await user.click(within(form).getByRole("button", { name: "Crear cuenta" }));
    // Shown as the field's error (not only as its hint) and read out with the field.
    const password = within(form).getByLabelText("Contraseña");
    expect(password).toHaveAttribute("aria-invalid", "true");
    expect(password).toHaveAccessibleDescription(/Mínimo 8 caracteres, con al menos una mayúscula/);
    expect(sent.created).toBeUndefined();

    await user.clear(within(form).getByLabelText("Contraseña"));
    await user.type(within(form).getByLabelText("Contraseña"), "Segura#2026");
    await user.click(within(form).getByRole("button", { name: "Crear cuenta" }));
    await expect.poll(() => sent.created).toMatchObject({
      full_name: "Marta Prueba",
      email: "marta.prueba@example.com",
      role: "OPERATOR",
      generate_password: false,
      password: "Segura#2026",
    });
  });

  it("generates a new password and unlocks a locked account", async () => {
    signIn("ADMIN");
    const sent = usersApi();
    const { user } = renderPage(<UsersPage />);
    expect(await screen.findByText("Bloqueada")).toBeInTheDocument();

    // Secondary actions live in the row menu (⋮).
    await user.click(screen.getByRole("button", { name: "Más acciones de luis.operador@example.com" }));
    await user.click(screen.getByRole("menuitem", { name: "Cambiar contraseña" }));
    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveTextContent("se cerrarán las sesiones abiertas de esta cuenta");
    await user.click(within(dialog).getByRole("button", { name: "Cambiar contraseña" }));
    await expect.poll(() => sent.password).toMatchObject({ generate_password: true });

    await user.click(await screen.findByRole("button", { name: "Más acciones de luis.operador@example.com" }));
    await user.click(await screen.findByRole("menuitem", { name: "Desbloquear" }));
    await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Desbloquear" }));
    await expect.poll(() => sent.unlocked).toBe(true);
  });

  it("nobody can deactivate their own account", async () => {
    signIn("ADMIN", { id: "u2" });
    usersApi();
    const { user } = renderPage(<UsersPage />);
    const menus = await screen.findAllByRole("button", { name: /^Más acciones de / });
    for (const menu of menus) {
      await user.click(menu);
      const deactivate = screen.queryByRole("menuitem", { name: /Desactivar/ });
      if (deactivate?.hasAttribute("disabled")) {
        expect(deactivate).toHaveTextContent("No puede desactivar su propia cuenta");
        return;
      }
      await user.keyboard("{Escape}");
    }
    throw new Error("the own account offered Desactivar");
  });
});

describe("ProductsPage: catalog", () => {
  it("validates the code format and shows the server's duplicate error", async () => {
    signIn("ADMIN");
    server.use(
      http.get("/api/products/", () => HttpResponse.json(page([]))),
      http.post("/api/products/", () =>
        HttpResponse.json(
          { detail: "Revise los datos.", errors: { code: ["El código SIL-001 ya se encuentra registrado."] } },
          { status: 400 },
        ),
      ),
    );
    const { user } = renderPage(<ProductsPage />);
    expect(await screen.findByText("No hay productos registrados en el catálogo.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Nuevo producto" }));
    const form = screen.getByRole("dialog");
    await user.type(within(form).getByLabelText("Código *"), "SIL 001");
    await user.type(within(form).getByLabelText("Descripción o nombre *"), "Silla escolar");
    await user.click(within(form).getByRole("button", { name: /Guardar|Registrar|Crear/ }));
    expect(within(form).getByText("Use solo letras, números y guiones (por ejemplo, SIL-001).")).toBeInTheDocument();

    await user.clear(within(form).getByLabelText("Código *"));
    await user.type(within(form).getByLabelText("Código *"), "SIL-001");
    await user.click(within(form).getByRole("button", { name: /Guardar|Registrar|Crear/ }));
    expect(await within(form).findByText("El código SIL-001 ya se encuentra registrado.")).toBeInTheDocument();
  });

  it("every time it opens, the form starts with its own values and without old errors", async () => {
    signIn("ADMIN");
    server.use(
      http.get("/api/products/", () =>
        HttpResponse.json(page([{ id: "p1", code: "SIL-001", name: "Silla escolar", unit_of_measure: "Juego", status: "ACTIVE" }])),
      ),
    );
    const { user } = renderPage(<ProductsPage />);
    await user.click(await screen.findByRole("button", { name: "Editar" }));
    expect(within(screen.getByRole("dialog")).getByLabelText("Código *")).toHaveValue("SIL-001");
    expect(within(screen.getByRole("dialog")).getByLabelText("Unidad de medida *")).toHaveValue("Juego");
    await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Cancelar" }));

    await user.click(screen.getByRole("button", { name: "Nuevo producto" }));
    const form = screen.getByRole("dialog");
    expect(within(form).getByLabelText("Código *")).toHaveValue("");
    expect(within(form).getByLabelText("Unidad de medida *")).toHaveValue("Unidad");
    await user.click(within(form).getByRole("button", { name: "Registrar producto" }));
    expect(within(form).getAllByText("Este campo es obligatorio.")).toHaveLength(2);
    await user.click(within(form).getByRole("button", { name: "Cancelar" }));
    await user.click(screen.getByRole("button", { name: "Nuevo producto" }));
    expect(within(screen.getByRole("dialog")).queryByText("Este campo es obligatorio.")).not.toBeInTheDocument();
  });

  it("the Operador only consults the catalog", async () => {
    signIn("OPERATOR");
    server.use(
      http.get("/api/products/", () =>
        HttpResponse.json(page([{ id: "p1", code: "SIL-001", name: "Silla escolar", unit_of_measure: "Unidad", status: "ACTIVE" }])),
      ),
    );
    renderPage(<ProductsPage />);
    expect(await screen.findByText("Silla escolar")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Nuevo producto" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Editar" })).not.toBeInTheDocument();
  });

  it("asks before deactivating a product", async () => {
    signIn("ADMIN");
    let deactivated = false;
    server.use(
      http.get("/api/products/", () =>
        HttpResponse.json(page([{ id: "p1", code: "SIL-001", name: "Silla escolar", unit_of_measure: "Unidad", status: "ACTIVE" }])),
      ),
      http.post("/api/products/p1/deactivate/", () => {
        deactivated = true;
        return HttpResponse.json({ id: "p1", code: "SIL-001", name: "Silla escolar", unit_of_measure: "Unidad", status: "INACTIVE" });
      }),
    );
    const { user } = renderPage(<ProductsPage />);
    await user.click(await screen.findByRole("button", { name: "Más acciones de SIL-001" }));
    await user.click(screen.getByRole("menuitem", { name: "Desactivar…" }));
    expect(screen.getByRole("dialog")).toHaveTextContent("seguirá visible en el historial");
    await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Desactivar" }));
    await expect.poll(() => deactivated).toBe(true);
  });
});
