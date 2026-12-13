import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";

import { listSuggestions } from "@/shared/api/suggestions";
import { signIn } from "@/test/render";
import { server } from "@/test/server";

import { SuggestInput } from "./SuggestInput";

function Filter({ suggest }: { suggest: (text: string) => Promise<string[]> }) {
  const [value, setValue] = useState("");
  return (
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <label>
        Nombre
        <SuggestInput source="test.name" value={value} onValueChange={setValue} suggest={suggest} />
      </label>
      <p>Valor: {value}</p>
    </QueryClientProvider>
  );
}

describe("SuggestInput", () => {
  it("shows the existing values while typing; arrows and Enter pick one, Esc closes", async () => {
    const suggest = vi.fn().mockResolvedValue(["Ana Prueba", "Ana María Ejemplo"]);
    const user = userEvent.setup();
    render(<Filter suggest={suggest} />);
    const input = screen.getByRole("combobox", { name: "Nombre" });

    await user.type(input, "ana");
    expect(await screen.findByRole("option", { name: "Ana Prueba" })).toBeInTheDocument();
    expect(suggest).toHaveBeenLastCalledWith("ana");
    expect(input).toHaveAttribute("aria-expanded", "true");

    await user.keyboard("{ArrowDown}{ArrowDown}");
    expect(screen.getByRole("option", { name: "Ana María Ejemplo" })).toHaveAttribute("aria-selected", "true");
    await user.keyboard("{Enter}");
    expect(screen.getByText("Valor: Ana María Ejemplo")).toBeInTheDocument();
    expect(input).toHaveAttribute("aria-expanded", "false");

    await user.clear(input);
    await user.type(input, "an");
    await screen.findByRole("option", { name: "Ana Prueba" });
    await user.keyboard("{Escape}");
    expect(input).toHaveAttribute("aria-expanded", "false");
  });

  it("a click on a suggestion fills the field", async () => {
    const user = userEvent.setup();
    render(<Filter suggest={vi.fn().mockResolvedValue(["Colegio Ejemplo"])} />);
    await user.type(screen.getByRole("combobox", { name: "Nombre" }), "cole");
    await user.click(await screen.findByRole("option", { name: "Colegio Ejemplo" }));
    expect(screen.getByText("Valor: Colegio Ejemplo")).toBeInTheDocument();
  });

  it("asks the list endpoint and keeps only distinct values that contain the text", async () => {
    signIn("ADMIN");
    let asked: URL | undefined;
    server.use(
      http.get("/api/users/", ({ request }) => {
        asked = new URL(request.url);
        return HttpResponse.json({
          count: 3, page: 1, page_size: 20, total_pages: 1,
          results: [{ full_name: "Ana Prueba" }, { full_name: "ana prueba" }, { full_name: "Luis Operador" }],
        });
      }),
    );
    const values = await listSuggestions<{ full_name: string }>("/users/", "name", (r) => r.full_name)("ana");
    expect(asked?.searchParams.get("name")).toBe("ana");
    expect(values).toEqual(["Ana Prueba"]);
  });
});
