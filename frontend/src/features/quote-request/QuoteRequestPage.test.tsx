import { screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";

import { page, renderPage } from "@/test/render";
import { server } from "@/test/server";

import { QuoteRequestPage } from "./QuoteRequestPage";

const chair = { id: "p1", code: "SIL-501", name: "Silla escolar", unit_of_measure: "Unidad" };
const desk = { id: "p2", code: "MES-502", name: "Mesa bipersonal", unit_of_measure: "Unidad" };

type EstimateLine = { product_id: string; quantity: number };

/** Chairs have price history; desks are estimated by the AI; anything else has no price. */
function estimateOf(items: EstimateLine[]) {
  const lines = items.map(({ product_id, quantity }) => {
    const product = product_id === "p1" ? chair : desk;
    const priced = product_id === "p1";
    return {
      product_id,
      product_code: product.code,
      description: product.name,
      unit_of_measure: "Unidad",
      quantity,
      unit_price_min: priced ? "120000" : "200000",
      unit_price_max: priced ? "150000" : "260000",
      subtotal_min: String((priced ? 120000 : 200000) * quantity),
      subtotal_max: String((priced ? 150000 : 260000) * quantity),
      price_source: priced ? "HISTORY" : "AI",
    };
  });
  const sum = (key: "subtotal_min" | "subtotal_max") => String(lines.reduce((t, l) => t + Number(l[key]), 0));
  return { items: lines, total_min: sum("subtotal_min"), total_max: sum("subtotal_max"), unpriced_items: 0 };
}

function publicApi({ freeText = false } = {}) {
  const requests: unknown[] = [];
  server.use(
    http.get("/api/chatbot/assistant/", () => HttpResponse.json({ free_text_enabled: freeText })),
    http.get("/api/chatbot/catalog/", ({ request }) => {
      const search = new URL(request.url).searchParams.get("search") ?? "";
      return HttpResponse.json(page([chair, desk].filter((p) => p.name.toLowerCase().includes(search.toLowerCase()))));
    }),
    http.post("/api/chatbot/estimate/", async ({ request }) => {
      const { items } = (await request.json()) as { items: EstimateLine[] };
      return HttpResponse.json(estimateOf(items));
    }),
    http.post("/api/chatbot/quotations/", async ({ request }) => {
      const body = (await request.json()) as { items: EstimateLine[] };
      requests.push(body);
      return HttpResponse.json(
        {
          ...estimateOf(body.items),
          id: "q1",
          number: "COT-20261201-00001",
          issued_at: "2026-12-01T10:00:00-05:00",
          valid_until: "2026-12-16",
          requester_name: "Ana Prueba",
          requester_email: "ana.prueba@example.com",
          estimated_dispatch_date: null,
          access_key: "clave-de-acceso",
        },
        { status: 201 },
      );
    }),
  );
  return requests;
}

async function fillContact(user: ReturnType<typeof renderPage>["user"]) {
  await user.type(screen.getByLabelText("Nombre completo *"), "Ana Prueba");
  await user.type(screen.getByLabelText("Correo electrónico *"), "ana.prueba@example.com");
  await user.type(screen.getByLabelText("Teléfono celular *"), "300 000 0000");
  await user.click(screen.getByRole("checkbox"));
  await user.click(screen.getByRole("button", { name: "Continuar a productos" }));
}

describe("public quotation portal /cotizar (3 steps, no account)", () => {
  it("validates the contact data and requires the Law 1581 consent", async () => {
    publicApi();
    const { user } = renderPage(<QuoteRequestPage />);
    await user.type(screen.getByLabelText("Correo electrónico *"), "no-es-correo");
    await user.type(screen.getByLabelText("Teléfono celular *"), "abc");
    await user.type(screen.getByLabelText("NIT (opcional)"), "NIT-X");
    await user.click(screen.getByRole("button", { name: "Continuar a productos" }));
    expect(screen.getByText("Este campo es obligatorio.")).toBeInTheDocument();
    expect(screen.getByText("Ingrese un correo electrónico válido.")).toBeInTheDocument();
    expect(screen.getByText("Ingrese un teléfono válido (solo números, espacios o +).")).toBeInTheDocument();
    expect(screen.getByText("Use solo números, puntos y guion.")).toBeInTheDocument();
    expect(screen.getByText("Debe autorizar el tratamiento de sus datos para continuar.")).toBeInTheDocument();
  });

  it("selects products, shows the live estimate and gets the preliminary quotation", async () => {
    const requests = publicApi();
    const { user } = renderPage(<QuoteRequestPage />);
    await fillContact(user);

    const chairCard = (await screen.findByText("Silla escolar")).closest("li")!;
    const quantity = within(chairCard).getByLabelText("Cantidad");
    await user.clear(quantity);
    expect(within(chairCard).getByText("Ingrese una cantidad entre 1 y 100.000.")).toBeInTheDocument();
    await user.type(quantity, "40");
    await user.click(within(chairCard).getByRole("button", { name: "Agregar" }));
    const deskCard = screen.getByText("Mesa bipersonal").closest("li")!;
    await user.click(within(deskCard).getByRole("button", { name: "Agregar" }));

    expect(await screen.findByText("$5.000.000 – $6.260.000")).toBeInTheDocument();
    expect(screen.getByText(/«Estimado con IA»/)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Generar cotización" }));
    expect(await screen.findByText("Tu cotización preliminar está lista")).toBeInTheDocument();
    expect(requests[0]).toMatchObject({
      full_name: "Ana Prueba",
      data_consent: true,
      items: [
        { product_id: "p1", quantity: 40 },
        { product_id: "p2", quantity: 1 },
      ],
    });
    expect(screen.getByText("Estimado con IA (productos similares)")).toBeInTheDocument();
    expect(screen.getByText("Por confirmar por la empresa")).toBeInTheDocument();
    expect(screen.getByText("Hasta el 16 de diciembre de 2026")).toBeInTheDocument();
  });

  it("removes a product and filters the catalog by search", async () => {
    publicApi();
    const { user } = renderPage(<QuoteRequestPage />);
    await fillContact(user);
    const chairCard = (await screen.findByText("Silla escolar")).closest("li")!;
    await user.click(within(chairCard).getByRole("button", { name: "Agregar" }));
    expect(within(chairCard).getByRole("button", { name: "Actualizar" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Quitar" }));
    expect(screen.getByText("Aún no has agregado productos.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Generar cotización" })).toBeDisabled();

    await user.type(screen.getByLabelText("Buscar producto"), "mesa");
    await vi.waitFor(() => expect(screen.queryByText("Silla escolar")).not.toBeInTheDocument());
    expect(screen.getByText("Mesa bipersonal")).toBeInTheDocument();
  });

  it("free text: the assistant proposes catalog products and nothing is added until confirmed", async () => {
    publicApi({ freeText: true });
    server.use(
      http.post("/api/chatbot/proposal/", () =>
        HttpResponse.json({
          items: [{ product_id: "p1", product_code: "SIL-501", description: "Silla escolar", unit_of_measure: "Unidad", quantity: 105 }],
          unavailable: ["tablero"],
        }),
      ),
    );
    const { user } = renderPage(<QuoteRequestPage />);
    await fillContact(user);
    const needs = await screen.findByLabelText("Describe lo que necesitas (opcional)");
    await user.type(needs, "sillas para 3 salones de 35 y un tablero");
    await user.click(screen.getByRole("button", { name: "Proponer productos" }));
    expect(await screen.findByText("Propuesta del asistente: revisa y confirma")).toBeInTheDocument();
    expect(screen.getByText("No disponibles en el catálogo: tablero.")).toBeInTheDocument();
    expect(screen.getByText("Aún no has agregado productos.")).toBeInTheDocument();

    const amount = screen.getByLabelText("Cantidad de Silla escolar");
    await user.clear(amount);
    await user.type(amount, "100");
    await user.click(screen.getByRole("button", { name: "Agregar a mi selección" }));
    expect(screen.getByText(/100 × Silla escolar/)).toBeInTheDocument();
  });

  it("explains when the assistant was used too many times", async () => {
    publicApi({ freeText: true });
    server.use(http.post("/api/chatbot/proposal/", () => HttpResponse.json({ detail: "x", errors: {} }, { status: 429 })));
    const { user } = renderPage(<QuoteRequestPage />);
    await fillContact(user);
    await user.type(await screen.findByLabelText(/Describe lo que necesitas/), "sillas para primaria");
    await user.click(screen.getByRole("button", { name: "Proponer productos" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Has usado el asistente muchas veces.");
  });

  it("explains a rate-limited request and lets the requester email the quotation", async () => {
    publicApi();
    let limited = true;
    server.use(
      http.post("/api/chatbot/quotations/", () => {
        if (limited) {
          limited = false;
          return HttpResponse.json({ detail: "x", errors: {} }, { status: 429 });
        }
        return HttpResponse.json({
          ...estimateOf([{ product_id: "p1", quantity: 1 }]),
          id: "q1", number: "COT-20261201-00001", issued_at: "", valid_until: "2026-12-16",
          requester_name: "Ana Prueba", requester_email: "ana.prueba@example.com",
          estimated_dispatch_date: "2026-12-18", access_key: "clave",
        });
      }),
      http.post("/api/chatbot/quotations/q1/email/", async ({ request }) => {
        expect(await request.json()).toEqual({ key: "clave" }); // the key travels in the body, never in the URL
        return HttpResponse.json({ sent_to: "ana.prueba@example.com" });
      }),
    );
    const { user } = renderPage(<QuoteRequestPage />);
    await fillContact(user);
    await user.click(within((await screen.findByText("Silla escolar")).closest("li")!).getByRole("button", { name: "Agregar" }));
    await user.click(screen.getByRole("button", { name: "Generar cotización" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Has enviado muchas solicitudes.");
    await user.click(screen.getByRole("button", { name: "Generar cotización" }));
    expect(await screen.findByText("18 de diciembre de 2026 (sujeta a confirmación)")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Recibir por correo" }));
    expect(await screen.findByText("Enviamos la cotización a ana.prueba@example.com.")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Hacer otra solicitud" }));
    // A new request keeps the contact data and starts again at the products.
    expect(await screen.findByText("Aún no has agregado productos.")).toBeInTheDocument();
  });
});
