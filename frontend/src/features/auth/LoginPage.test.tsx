import { screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { endSession, getAccessToken, getSessionState } from "@/shared/auth/session";
import { renderPage, testUser } from "@/test/render";
import { server } from "@/test/server";

import { LoginPage } from "./LoginPage";

const sessionPayload = { access_token: "signed-in", access_expires_at: "", user: testUser("ADMIN") };
const inFiveMinutes = () => new Date(Date.now() + 5 * 60_000).toISOString();

function login(step: "VERIFY_CODE" | "ENROLL_AUTHENTICATOR") {
  return http.post("/api/auth/login/", async ({ request }) => {
    const body = (await request.json()) as { email: string; password: string };
    return body.password === "Segura#2026"
      ? HttpResponse.json({ step, pre_auth_token: "pre-auth", expires_at: inFiveMinutes() })
      : HttpResponse.json({ detail: "Correo o contraseña incorrectos.", errors: {} }, { status: 401 });
  });
}

async function typeCredentials(user: ReturnType<typeof renderPage>["user"], password = "Segura#2026") {
  await user.type(screen.getByLabelText("Correo electrónico"), "ana.prueba@example.com");
  await user.type(screen.getByLabelText("Contraseña"), password);
  await user.click(screen.getByRole("button", { name: "Continuar" }));
}

describe("LoginPage (FR-01-01 … FR-01-03)", () => {
  it("asks for both fields before calling the server", async () => {
    const { user } = renderPage(<LoginPage />, { route: "/login", path: "/login" });
    await user.click(screen.getByRole("button", { name: "Continuar" }));
    expect(screen.getByText("Ingrese su correo electrónico.")).toBeInTheDocument();
    expect(screen.getByText("Ingrese su contraseña.")).toBeInTheDocument();
  });

  it("shows the server's message for wrong credentials", async () => {
    server.use(login("VERIFY_CODE"));
    const { user } = renderPage(<LoginPage />, { route: "/login", path: "/login" });
    await typeCredentials(user, "incorrecta");
    expect(await screen.findByText("Correo o contraseña incorrectos.")).toBeInTheDocument();
  });

  it("password + 6-digit code opens the session and goes to the page that was asked for", async () => {
    server.use(
      login("VERIFY_CODE"),
      http.post("/api/auth/verify/", async ({ request }) => {
        const body = (await request.json()) as { code: string };
        return body.code === "123456"
          ? HttpResponse.json(sessionPayload)
          : HttpResponse.json({ detail: "Código incorrecto", errors: {} }, { status: 401 });
      }),
    );
    const { user } = renderPage(<LoginPage />, { route: "/login", path: "/login" });
    await typeCredentials(user);

    const code = await screen.findByLabelText("Código de verificación");
    await user.type(code, "12ab3");
    expect(code).toHaveValue("123"); // only digits
    await user.click(screen.getByRole("button", { name: "Verificar y entrar" }));
    expect(screen.getByText("El código debe contener 6 dígitos.")).toBeInTheDocument();

    await user.type(code, "999");
    await user.click(screen.getByRole("button", { name: "Verificar y entrar" }));
    expect(
      await screen.findByText("Código incorrecto. Espere el siguiente código de su aplicación e intente de nuevo."),
    ).toBeInTheDocument();
    expect(code).toHaveValue("");

    await user.type(code, "123456");
    await user.click(screen.getByRole("button", { name: "Verificar y entrar" }));
    expect(await screen.findByTestId("location")).toHaveTextContent("/");
    expect(getAccessToken()).toBe("signed-in");
  });

  it("a locked account goes back to the first step with the reason", async () => {
    server.use(
      login("VERIFY_CODE"),
      http.post("/api/auth/verify/", () =>
        HttpResponse.json(
          { detail: "Cuenta bloqueada temporalmente por 15 minutos.", errors: {}, code: "ACCOUNT_LOCKED" },
          { status: 423 },
        ),
      ),
    );
    const { user } = renderPage(<LoginPage />, { route: "/login", path: "/login" });
    await typeCredentials(user);
    await user.type(await screen.findByLabelText("Código de verificación"), "123456");
    await user.click(screen.getByRole("button", { name: "Verificar y entrar" }));
    expect(await screen.findByText("Cuenta bloqueada temporalmente por 15 minutos.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Continuar" })).toBeInTheDocument();
  });

  it("first login links the authenticator with the QR code and opens the session", async () => {
    server.use(
      login("ENROLL_AUTHENTICATOR"),
      http.post("/api/auth/enrollment/", () =>
        HttpResponse.json({
          qr_code: "data:image/png;base64,AAAA",
          secret: "ABCDEFGHIJKLMNOP",
          account_name: "ana.prueba@example.com",
          expires_at: inFiveMinutes(),
        }),
      ),
      http.post("/api/auth/enrollment/confirm/", () => HttpResponse.json(sessionPayload)),
    );
    const { user } = renderPage(<LoginPage />, { route: "/login", path: "/login" });
    await typeCredentials(user);
    expect(await screen.findByAltText("Código QR para vincular la aplicación autenticadora")).toBeInTheDocument();
    expect(screen.getByText("ABCD EFGH IJKL MNOP")).toBeInTheDocument();
    await user.type(screen.getByLabelText("Código de verificación"), "654321");
    await user.click(screen.getByRole("button", { name: "Vincular autenticador" }));
    expect(await screen.findByTestId("location")).toHaveTextContent("/");
    expect(getSessionState().status).toBe("authenticated");
  });

  it("an expired QR code asks to generate a new one", async () => {
    let enrollments = 0;
    server.use(
      login("ENROLL_AUTHENTICATOR"),
      http.post("/api/auth/enrollment/", () => {
        enrollments += 1;
        return HttpResponse.json({
          qr_code: "data:image/png;base64,AAAA",
          secret: "ABCDEFGHIJKLMNOP",
          account_name: "ana.prueba@example.com",
          expires_at: enrollments === 1 ? new Date(Date.now() - 1000).toISOString() : inFiveMinutes(),
        });
      }),
    );
    const { user } = renderPage(<LoginPage />, { route: "/login", path: "/login" });
    await typeCredentials(user);
    expect(await screen.findByText("Código vencido")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Generar un nuevo código" }));
    expect(await screen.findByLabelText("Código de verificación")).toBeInTheDocument();
    expect(enrollments).toBe(2);
  });

  it("shows why the previous session ended", () => {
    endSession("Su sesión ha caducado por inactividad.");
    renderPage(<LoginPage />, { route: "/login", path: "/login" });
    expect(screen.getByText("Su sesión ha caducado por inactividad.")).toBeInTheDocument();
  });
});
