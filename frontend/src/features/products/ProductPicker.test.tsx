import { screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";

import { page, renderPage, signIn } from "@/test/render";
import { server } from "@/test/server";

import { ProductPicker } from "./ProductPicker";

const chair = { id: "p1", code: "SIL-501", name: "Silla escolar", unit_of_measure: "Unidad", status: "ACTIVE" };

describe("ProductPicker", () => {
  it("searches ACTIVE products from 2 letters and returns the chosen one", async () => {
    signIn();
    const queries: URLSearchParams[] = [];
    server.use(
      http.get("/api/products/", ({ request }) => {
        const query = new URL(request.url).searchParams;
        queries.push(query);
        return HttpResponse.json(page(query.get("name") === "si" ? [chair] : []));
      }),
    );
    const onPick = vi.fn();
    const { user } = renderPage(<ProductPicker onPick={onPick} />);
    const input = screen.getByLabelText("Agregar producto del catálogo");

    await user.type(input, "s");
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    expect(queries).toHaveLength(0); // regression: it used to list the catalog before any search
    await user.type(input, "i");
    await user.click(await screen.findByRole("button", { name: /Silla escolar/ }));

    expect(onPick).toHaveBeenCalledWith(expect.objectContaining({ id: "p1", code: "SIL-501" }));
    expect(input).toHaveValue("");
    expect(queries.at(-1)?.get("status")).toBe("ACTIVE");
  });

  it("says when no active product matches", async () => {
    signIn();
    server.use(http.get("/api/products/", () => HttpResponse.json(page([]))));
    const { user } = renderPage(<ProductPicker onPick={vi.fn()} compact />);
    await user.type(screen.getByLabelText("Agregar producto del catálogo"), "zz");
    expect(await screen.findByText("No hay productos activos con ese nombre.")).toBeInTheDocument();
  });
});
