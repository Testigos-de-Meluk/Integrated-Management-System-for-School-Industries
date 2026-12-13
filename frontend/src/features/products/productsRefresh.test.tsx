import { screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { page, renderPage, signIn } from "@/test/render";
import { server } from "@/test/server";
import { Toaster } from "@/shared/ui/Toaster";

import { ProductsPage } from "./ProductsPage";

describe("ProductsPage: list refresh", () => {
  it("shows the new product without reloading the page", async () => {
    signIn("ADMIN");
    const rows = [{ id: "p1", code: "SIL-001", name: "Silla escolar", unit_of_measure: "Unidad", status: "ACTIVE", is_selectable: true }];
    server.use(
      http.get("/api/products/", () => HttpResponse.json(page(rows))),
      http.post("/api/products/", async ({ request }) => {
        const body = (await request.json()) as { code: string; name: string; unit_of_measure: string };
        const created = { id: "p2", ...body, status: "ACTIVE", is_selectable: true };
        rows.push(created);
        return HttpResponse.json(created, { status: 201 });
      }),
    );
    const { user } = renderPage(<ProductsPage />);
    expect(await screen.findByText("Silla escolar")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Nuevo producto" }));
    const form = screen.getByRole("dialog");
    await user.type(within(form).getByLabelText("Código *"), "MES-002");
    await user.type(within(form).getByLabelText("Descripción o nombre *"), "Mesa bipersonal");
    await user.click(within(form).getByRole("button", { name: "Registrar producto" }));
    expect(await screen.findByText("Mesa bipersonal")).toBeInTheDocument();
  });
});

describe("ProductsPage: a saved product is never hidden by the filters", () => {
  it("with a filter applied, the list shows the new product and says how to see everything", async () => {
    signIn("ADMIN");
    const rows = [{ id: "p1", code: "SIL-001", name: "Silla escolar", unit_of_measure: "Unidad", status: "ACTIVE", is_selectable: true }];
    server.use(
      http.get("/api/products/", ({ request }) => {
        const query = new URL(request.url).searchParams;
        const unit = query.get("unit_of_measure");
        const code = query.get("code");
        return HttpResponse.json(page(rows.filter((r) => (!unit || r.unit_of_measure.toLowerCase().includes(unit.toLowerCase()))
          && (!code || r.code.includes(code)))));
      }),
      http.post("/api/products/", async ({ request }) => {
        const body = (await request.json()) as { code: string; name: string; unit_of_measure: string };
        const created = { id: "p2", ...body, status: "ACTIVE", is_selectable: true };
        rows.push(created);
        return HttpResponse.json(created, { status: 201 });
      }),
    );
    const { user } = renderPage(<><ProductsPage /><Toaster /></>);
    expect(await screen.findByText("Silla escolar")).toBeInTheDocument();
    await user.type(screen.getByRole("combobox", { name: "Unidad de medida" }), "unidad");
    await user.click(screen.getByRole("button", { name: "Buscar" }));

    await user.click(screen.getByRole("button", { name: "Nuevo producto" }));
    const form = screen.getByRole("dialog");
    await user.type(within(form).getByLabelText("Código *"), "MES-002");
    await user.type(within(form).getByLabelText("Descripción o nombre *"), "Mesa bipersonal");
    const unit = within(form).getByRole("combobox", { name: "Unidad de medida *" });
    await user.clear(unit);
    await user.type(unit, "Kg");
    await user.click(within(form).getByRole("button", { name: "Registrar producto" }));

    expect(await screen.findByText("Mesa bipersonal")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Ver todo el catálogo" })).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Código" })).toHaveValue("MES-002");
  });
});
