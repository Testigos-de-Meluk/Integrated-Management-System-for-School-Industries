import { QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { MemoryRouter, Route, Routes } from "react-router";
import { describe, expect, it, vi } from "vitest";

import { endSession } from "@/shared/auth/session";
import { newQueryClient, renderPage, signIn, testUser } from "@/test/render";
import { server } from "@/test/server";

import { RequireAuth, RequirePermission, SessionBootstrap } from "./guards";

describe("route guards", () => {
  it("RequireAuth sends a visitor without a session to the login screen", () => {
    renderPage(<RequireAuth><p>Área privada</p></RequireAuth>, { route: "/clientes", path: "/clientes" });
    expect(screen.queryByText("Área privada")).not.toBeInTheDocument();
    expect(screen.getByTestId("location")).toHaveTextContent("/login");
  });

  it("RequireAuth shows the page to a signed-in user", () => {
    signIn("OPERATOR");
    renderPage(<RequireAuth><p>Área privada</p></RequireAuth>);
    expect(screen.getByText("Área privada")).toBeInTheDocument();
  });

  it("RequirePermission hides a screen the role cannot open", () => {
    signIn("OPERATOR");
    renderPage(<RequirePermission permission="REPORT_VIEW"><p>Informe</p></RequirePermission>);
    expect(screen.queryByText("Informe")).not.toBeInTheDocument();
    expect(screen.getByText("No tiene permisos para realizar esta acción.")).toBeInTheDocument();
  });

  it("RequirePermission lets the Administrador in", () => {
    signIn("ADMIN");
    renderPage(<RequirePermission permission="REPORT_VIEW"><p>Informe</p></RequirePermission>);
    expect(screen.getByText("Informe")).toBeInTheDocument();
  });
});

describe("SessionBootstrap", () => {
  function renderApp(queryClient = newQueryClient()) {
    return render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>
          <Routes>
            <Route path="*" element={<SessionBootstrap><p>Aplicación</p></SessionBootstrap>} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
  }

  it("restores the session from the refresh cookie on page load", async () => {
    server.use(
      http.post("/api/auth/refresh/", () =>
        HttpResponse.json({ access_token: "t", access_expires_at: "", user: testUser() }),
      ),
    );
    renderApp();
    expect(await screen.findByText("Aplicación")).toBeInTheDocument();
  });

  it("on page load shows 'Cargando…', then a countdown while a rate-limited check waits", async () => {
    server.use(http.post("/api/auth/refresh/", () => new Promise<never>(() => {})));
    // A fresh copy of the modules: the state of a page that has just loaded ("loading").
    vi.resetModules();
    const session = await import("@/shared/auth/session");
    const { SessionBootstrap: FreshBootstrap } = await import("./guards");
    render(
      <QueryClientProvider client={newQueryClient()}>
        <FreshBootstrap><p>Aplicación</p></FreshBootstrap>
      </QueryClientProvider>,
    );
    expect(screen.getByText("Cargando…")).toBeInTheDocument();
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval", "Date"] });
    act(() => session.waitForSessionCheck(Date.now() + 3000));
    expect(screen.getByRole("status")).toHaveTextContent(
      "Demasiadas solicitudes desde esta conexión. Reintentando en 3 segundos…",
    );
    act(() => vi.advanceTimersByTime(2000));
    expect(screen.getByRole("status")).toHaveTextContent("Reintentando en 1 segundo…");
    act(() => vi.advanceTimersByTime(1000));
    expect(screen.getByRole("status")).toHaveTextContent(/Reintentando…$/);
    expect(screen.queryByText("Aplicación")).not.toBeInTheDocument();
    vi.useRealTimers();
  });

  it("forgets every cached query when the session ends", async () => {
    server.use(http.post("/api/auth/refresh/", () => new Promise<never>(() => {})));
    signIn();
    const queryClient = newQueryClient();
    queryClient.setQueryData(["customers"], ["dato de otro usuario"]);
    renderApp(queryClient);
    act(() => endSession("Su sesión ha caducado por inactividad."));
    expect(queryClient.getQueryData(["customers"])).toBeUndefined();
  });
});
