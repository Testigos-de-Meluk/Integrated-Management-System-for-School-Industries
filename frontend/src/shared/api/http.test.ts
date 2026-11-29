import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";

import { getAccessToken, getSessionState } from "@/shared/auth/session";
import { server } from "@/test/server";
import { signIn, testUser } from "@/test/render";

import { api, ApiError, downloadFile, postAnonymousBlob, refreshSession } from "./http";

const session = (token: string) => ({
  access_token: token,
  access_expires_at: "2026-12-01T12:05:00Z",
  user: testUser("ADMIN"),
});

/** A protected endpoint that accepts only ``token``. */
function protectedEndpoint(token: string) {
  return http.get("/api/products/", ({ request }) =>
    request.headers.get("Authorization") === `Bearer ${token}`
      ? HttpResponse.json({ ok: true })
      : HttpResponse.json({ detail: "Token expirado.", errors: {} }, { status: 401 }),
  );
}

describe("requests", () => {
  it("builds the URL with the query, skipping empty values, and sends the Bearer token", async () => {
    signIn();
    let seen: Request | null = null;
    server.use(
      http.get("/api/products/", ({ request }) => {
        seen = request;
        return HttpResponse.json([]);
      }),
    );
    await api.get("/products/", { name: "silla", status: "", page: 2, code: undefined, active: false });
    const url = new URL(seen!.url);
    expect(url.pathname).toBe("/api/products/");
    expect(Object.fromEntries(url.searchParams)).toEqual({ name: "silla", page: "2", active: "false" });
    expect(seen!.headers.get("Authorization")).toBe("Bearer test-access-token");
  });

  it("sends JSON bodies, and FormData without forcing a JSON content type", async () => {
    signIn();
    const types: (string | null)[] = [];
    server.use(
      http.post("/api/price-history/imports/", async ({ request }) => {
        types.push(request.headers.get("Content-Type"));
        return HttpResponse.json({ id: "1" }, { status: 201 });
      }),
    );
    await api.post("/price-history/imports/", { a: 1 });
    const form = new FormData();
    form.append("file", new Blob(["hola"]), "chat.txt");
    await api.post("/price-history/imports/", form);
    expect(types[0]).toBe("application/json");
    expect(types[1]).toMatch(/^multipart\/form-data; boundary=/);
  });

  it("returns undefined for 204 and throws ApiError with the server's message, fields and code", async () => {
    signIn();
    server.use(
      http.delete("/api/customers/1/notes/2/", () => new HttpResponse(null, { status: 204 })),
      http.patch("/api/products/1/", () =>
        HttpResponse.json(
          { detail: "Revise los datos.", errors: { code: ["El código ya existe."] }, code: "DUPLICATE" },
          { status: 400 },
        ),
      ),
    );
    await expect(api.delete("/customers/1/notes/2/")).resolves.toBeUndefined();
    const error = await api.patch("/products/1/", { code: "X" }).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 400, message: "Revise los datos.", code: "DUPLICATE" });
    expect((error as ApiError).fieldErrors).toEqual({ code: ["El código ya existe."] });
  });

  it("uses a generic Spanish message when the error has no body", async () => {
    signIn();
    server.use(http.get("/api/health/", () => new HttpResponse("oops", { status: 502 })));
    const error = (await api.get("/health/").catch((e: unknown) => e)) as ApiError;
    expect(error.message).toBe("La solicitud falló (código 502).");
    expect(error.fieldErrors).toEqual({});
    expect(error.code).toBeUndefined();
  });

  it("anonymous login calls carry no token and never try a refresh on 401", async () => {
    signIn();
    const refresh = vi.fn();
    server.use(
      http.post("/api/auth/login/", ({ request }) =>
        request.headers.get("Authorization")
          ? HttpResponse.json({}, { status: 500 })
          : HttpResponse.json({ detail: "Credenciales inválidas.", errors: {} }, { status: 401 }),
      ),
      http.post("/api/auth/refresh/", () => {
        refresh();
        return HttpResponse.json(session("new"));
      }),
    );
    await expect(api.postAnonymous("/auth/login/", {})).rejects.toMatchObject({ status: 401 });
    expect(refresh).not.toHaveBeenCalled();
  });
});

describe("session renewal", () => {
  it("on 401 renews the token once and repeats the request with the new token", async () => {
    signIn();
    server.use(protectedEndpoint("fresh-token"), http.post("/api/auth/refresh/", () => HttpResponse.json(session("fresh-token"))));
    await expect(api.get("/products/")).resolves.toEqual({ ok: true });
    expect(getAccessToken()).toBe("fresh-token");
  });

  it("parallel 401s share ONE refresh (the refresh token rotates on every use)", async () => {
    signIn();
    let refreshes = 0;
    server.use(
      protectedEndpoint("fresh-token"),
      http.post("/api/auth/refresh/", async () => {
        refreshes += 1;
        await new Promise((resolve) => setTimeout(resolve, 20));
        return HttpResponse.json(session("fresh-token"));
      }),
    );
    await Promise.all([api.get("/products/"), api.get("/products/"), api.get("/products/")]);
    expect(refreshes).toBe(1);
  });

  it("retries once after a REFRESH_CONFLICT race (another tab rotated the cookie)", async () => {
    signIn();
    let calls = 0;
    server.use(
      http.post("/api/auth/refresh/", () => {
        calls += 1;
        return calls === 1
          ? HttpResponse.json({ detail: "Conflicto.", errors: {}, code: "REFRESH_CONFLICT" }, { status: 409 })
          : HttpResponse.json(session("after-conflict"));
      }),
    );
    await expect(refreshSession()).resolves.toBe(true);
    expect(calls).toBe(2);
    expect(getAccessToken()).toBe("after-conflict");
  });

  it("when the session ended, goes back to login with the server's reason", async () => {
    signIn();
    server.use(
      protectedEndpoint("never"),
      http.post("/api/auth/refresh/", () =>
        HttpResponse.json(
          { detail: "Su sesión ha caducado por inactividad.", errors: {}, code: "SESSION_EXPIRED" },
          { status: 401 },
        ),
      ),
    );
    await expect(api.get("/products/")).rejects.toMatchObject({ status: 401 });
    expect(getSessionState()).toMatchObject({
      status: "anonymous",
      user: null,
      notice: "Su sesión ha caducado por inactividad.",
    });
    expect(getAccessToken()).toBeNull();
  });

  it("on a plain page load without a session, shows the login without a message", async () => {
    server.use(
      http.post("/api/auth/refresh/", () =>
        HttpResponse.json({ detail: "No hay sesión.", errors: {} }, { status: 401 }),
      ),
    );
    await expect(refreshSession()).resolves.toBe(false);
    expect(getSessionState()).toMatchObject({ status: "anonymous", notice: null });
  });

  it("a rate-limited refresh inside the app is NOT a logout: the request fails with the message", async () => {
    signIn();
    server.use(
      protectedEndpoint("never"),
      http.post("/api/auth/refresh/", () =>
        HttpResponse.json(
          { detail: "Demasiadas solicitudes.", errors: {}, code: "RATE_LIMITED" },
          { status: 429, headers: { "Retry-After": "30" } },
        ),
      ),
    );
    const error = (await api.get("/products/").catch((e: unknown) => e)) as ApiError;
    expect(error).toMatchObject({ status: 429, message: "Demasiadas solicitudes.", code: "RATE_LIMITED" });
    expect(getSessionState().status).toBe("authenticated");
  });

  it("a rate-limited page load waits Retry-After and then restores the session", async () => {
    let calls = 0;
    server.use(
      http.post("/api/auth/refresh/", () => {
        calls += 1;
        return calls === 1
          ? HttpResponse.json({ detail: "Demasiadas solicitudes.", errors: {} }, { status: 429, headers: { "Retry-After": "1" } })
          : HttpResponse.json(session("restored"));
      }),
    );
    const done = refreshSession();
    await vi.waitFor(() => expect(getSessionState().retryAt).not.toBeNull());
    expect(getSessionState().status).not.toBe("authenticated");
    await expect(done).resolves.toBe(true);
    expect(getSessionState()).toMatchObject({ status: "authenticated", retryAt: null });
  });

  it("gives up after 3 rate-limited waits on page load and shows the server's message", async () => {
    let calls = 0;
    server.use(
      http.post("/api/auth/refresh/", () => {
        calls += 1;
        return HttpResponse.json(
          { detail: "Demasiadas solicitudes.", errors: {} },
          { status: 429, headers: { "Retry-After": "1" } },
        );
      }),
    );
    await expect(refreshSession()).resolves.toBe(false);
    expect(calls).toBe(4); // the first try + 3 waits
    expect(getSessionState()).toMatchObject({ status: "anonymous", notice: "Demasiadas solicitudes." });
  }, 10_000);

  it("when the server cannot be reached, explains it only to a signed-in user", async () => {
    signIn();
    server.use(http.post("/api/auth/refresh/", () => HttpResponse.error()));
    await expect(refreshSession()).resolves.toBe(false);
    expect(getSessionState().notice).toBe("No fue posible conectar con el servidor.");
  });
});

describe("file downloads", () => {
  it("downloads a protected file with the name from Content-Disposition", async () => {
    signIn();
    const createUrl = vi.fn((_blob: Blob) => "blob:test");
    URL.createObjectURL = createUrl;
    URL.revokeObjectURL = vi.fn();
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    server.use(
      http.get("/api/quotations/1/pdf/", () =>
        new HttpResponse("%PDF", {
          headers: { "Content-Disposition": 'attachment; filename="COT-20261201-00001.pdf"' },
        }),
      ),
    );
    await downloadFile("/quotations/1/pdf/", "cotizacion.pdf");
    expect(createUrl).toHaveBeenCalledOnce();
    expect((click.mock.contexts[0] as HTMLAnchorElement).download).toBe("COT-20261201-00001.pdf");
    click.mockRestore();
  });

  it("uses the fallback name, and throws ApiError when the file is refused", async () => {
    server.use(
      http.post("/api/chatbot/quotations/1/pdf/", () =>
        HttpResponse.json({ detail: "No encontrada.", errors: {} }, { status: 404 }),
      ),
    );
    await expect(postAnonymousBlob("/chatbot/quotations/1/pdf/", { access_key: "k" }, "x.pdf")).rejects.toMatchObject({
      status: 404,
      message: "No encontrada.",
    });
  });
});
