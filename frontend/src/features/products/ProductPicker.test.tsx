import { screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";

import { page, renderPage, signIn } from "@/test/render";
import { server } from "@/test/server";

import { ProductPicker } from "./ProductPicker";

const chair = { id: "p1", code: "SIL-501", name: "Silla escolar", unit_of_measure: "Unidad", status: "ACTIVE" };

describe("ProductPicker", () => {
  it("suggests ACTIVE products by name or code from the first letter and returns the chosen one", async () => {
    signIn();
    const queries: URLSearchParams[] = [];
    server.use(
      http.get("/api/products/", ({ request }) => {
        const query = new URL(request.url).searchParams;
        queries.push(query);
        const matches = query.get("name") === "s" || query.get("code") === "501";
        return HttpResponse.json(page(matches ? [chair] : []));
      }),
    );
    const onPick = vi.fn();
    const { user } = renderPage(<ProductPicker onPick={onPick} />);
    const input = screen.getByRole("combobox", { name: "Agregar producto del catálogo" });
    expect(queries).toHaveLength(0); // nothing is listed before typing

    await user.type(input, "s");
    await user.click(await screen.findByRole("option", { name: /Silla escolar/ }));
    expect(onPick).toHaveBeenCalledWith(expect.objectContaining({ id: "p1", code: "SIL-501" }));
    expect(input).toHaveValue("");
    expect(queries.every((query) => query.get("status") === "ACTIVE")).toBe(true);

    // By code, with the keyboard: the only match is taken with Enter.
    await user.type(input, "501");
    await screen.findByRole("option", { name: /SIL-501/ });
    await user.keyboard("{Enter}");
    expect(onPick).toHaveBeenCalledTimes(2);
  });

  it("says when no active product matches", async () => {
    signIn();
    server.use(http.get("/api/products/", () => HttpResponse.json(page([]))));
    const { user } = renderPage(<ProductPicker onPick={vi.fn()} compact />);
    await user.type(screen.getByLabelText("Agregar producto del catálogo"), "zz");
    expect(await screen.findByText("No hay productos activos que coincidan.")).toBeInTheDocument();
  });
});
