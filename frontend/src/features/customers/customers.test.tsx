import { screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { page, renderPage, signIn } from "@/test/render";
import { server } from "@/test/server";

import type { Customer, Note } from "./api";
import { CustomerProfilePage } from "./CustomerProfilePage";
import { CustomersPage } from "./CustomersPage";

const school: Customer = {
  id: "c1", customer_type: "LEGAL_ENTITY", tax_id: "900123456-8", name: "Colegio Prueba S.A.S.",
  address: "Calle 1 # 2-3", primary_phone: "6010000000", email: "compras@example.com",
  commercial_contact: "Ana Prueba", status: "ACTIVE", is_active: true,
};

describe("CustomersPage: register a customer (US 2.16)", () => {
  it("validates the form, adapts the labels to the type and shows the server's NIT error", async () => {
    signIn("ADMIN");
    let created: unknown = null;
    server.use(
      http.get("/api/customers/", () => HttpResponse.json(page([]))),
      http.post("/api/customers/", async ({ request }) => {
        created = await request.json();
        return HttpResponse.json(
          { detail: "Revise los datos.", errors: { tax_id: ["El dígito de verificación del NIT no es válido."] } },
          { status: 400 },
        );
      }),
    );
    const { user } = renderPage(<CustomersPage />);
    expect(await screen.findByText("No hay clientes registrados.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Registrar cliente" }));
    const form = screen.getByRole("dialog");

    await user.click(within(form).getByRole("button", { name: "Registrar cliente" }));
    expect(within(form).getAllByText("Este campo es obligatorio.").length).toBeGreaterThanOrEqual(4);

    await user.click(within(form).getByLabelText("Persona natural"));
    expect(within(form).getByLabelText("Número de documento *")).toBeInTheDocument();
    expect(within(form).getByLabelText("Nombre completo *")).toBeInTheDocument();
    await user.click(within(form).getByLabelText("Persona jurídica"));

    await user.type(within(form).getByLabelText("NIT *"), "900123456-1");
    await user.type(within(form).getByLabelText("Razón social *"), "Colegio Prueba S.A.S.");
    await user.type(within(form).getByLabelText("Dirección (fiscal o de domicilio) *"), "Calle 1 # 2-3");
    await user.type(within(form).getByLabelText("Teléfono principal *"), "601 000 0000");
    await user.type(within(form).getByLabelText("Correo electrónico *"), "compras@example.com");
    await user.click(within(form).getByRole("button", { name: "Registrar cliente" }));

    expect(await within(form).findByText("El dígito de verificación del NIT no es válido.")).toBeInTheDocument();
    expect(created).toMatchObject({ customer_type: "LEGAL_ENTITY", tax_id: "900123456-1", name: "Colegio Prueba S.A.S." });
  });
});

describe("CustomerProfilePage (360° view)", () => {
  function profileApi(customer: Customer, notes: Note[] = []) {
    const sent: Record<string, unknown> = {};
    let current = customer;
    server.use(
      http.get("/api/customers/by-tax-id/:taxId/", () => HttpResponse.json(current)),
      http.get("/api/customers/c1/history/", ({ request }) =>
        HttpResponse.json(
          page(
            new URL(request.url).searchParams.get("type") === "WORK_ORDER"
              ? []
              : [{ id: "q1", document_type: "QUOTATION", reference: "COT-20261201-00001", date: "2026-12-01", status: "Aprobada" }],
          ),
        ),
      ),
      http.get("/api/customers/c1/notes/", () => HttpResponse.json(page(notes, { page_size: 10 }))),
      http.post("/api/customers/c1/notes/", async ({ request }) => {
        sent.note = await request.json();
        return HttpResponse.json({}, { status: 201 });
      }),
      http.post("/api/customers/c1/deactivate/", () => {
        current = { ...current, status: "INACTIVE", is_active: false };
        sent.deactivated = true;
        return HttpResponse.json(current);
      }),
    );
    return sent;
  }

  const renderProfile = () =>
    renderPage(<CustomerProfilePage />, { route: "/clientes/900123456-8", path: "/clientes/:taxId" });

  it("shows the customer, the 360° history in two tabs and the notes", async () => {
    signIn("OPERATOR");
    profileApi(school);
    const { user } = renderProfile();
    expect(await screen.findByRole("heading", { name: "Colegio Prueba S.A.S." })).toBeInTheDocument();
    expect(await screen.findByText("COT-20261201-00001")).toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: "Órdenes de trabajo" }));
    expect(await screen.findByText("Este cliente aún no tiene órdenes de trabajo.")).toBeInTheDocument();
  });

  it("adds a note (not empty) and deactivates the customer after confirming", async () => {
    signIn("ADMIN");
    const sent = profileApi(school);
    const { user } = renderProfile();
    await user.click(await screen.findByRole("button", { name: "Agregar nota" }));
    expect(screen.getByRole("alert")).toHaveTextContent("La nota no puede estar vacía.");
    await user.type(screen.getByLabelText("Agregar nota"), "Prefiere entregas los lunes.");
    await user.click(screen.getByRole("button", { name: "Agregar nota" }));
    await expect.poll(() => sent.note).toEqual({ content: "Prefiere entregas los lunes." });

    await user.click(screen.getByRole("button", { name: "Desactivar cliente" }));
    expect(screen.getByRole("dialog")).toHaveTextContent("su historial se conserva");
    await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Desactivar" }));
    expect(await screen.findByRole("button", { name: "Reactivar cliente" })).toBeInTheDocument();
    expect(sent.deactivated).toBe(true);
  });

  it("explains when the customer does not exist", async () => {
    signIn("ADMIN");
    server.use(
      http.get("/api/customers/by-tax-id/:taxId/", () =>
        HttpResponse.json({ detail: "No existe un cliente con ese NIT o documento.", errors: {} }, { status: 404 }),
      ),
    );
    renderProfile();
    expect(await screen.findByText("No existe un cliente con ese NIT o documento.")).toBeInTheDocument();
  });
});
