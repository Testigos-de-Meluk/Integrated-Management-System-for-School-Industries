import { act, renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { testUser } from "@/test/render";

import {
  clearNotice,
  endSession,
  getAccessToken,
  getSessionState,
  hasPermission,
  startSession,
  useSession,
  waitForSessionCheck,
} from "./session";

describe("session state", () => {
  it("keeps the access token only in memory and notifies the screens", () => {
    const { result } = renderHook(() => useSession());
    act(() => startSession("token-1", testUser("OPERATOR")));
    expect(getAccessToken()).toBe("token-1");
    expect(result.current).toMatchObject({ status: "authenticated", notice: null });
    expect(result.current.user?.role).toBe("OPERATOR");
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);

    act(() => endSession("Su sesión fue cerrada porque inició sesión en otro equipo."));
    expect(getAccessToken()).toBeNull();
    expect(result.current).toMatchObject({
      status: "anonymous",
      user: null,
      notice: "Su sesión fue cerrada porque inició sesión en otro equipo.",
    });
  });

  it("clears the login notice, and records when a rate-limited check is retried", () => {
    endSession("Aviso");
    clearNotice();
    expect(getSessionState().notice).toBeNull();
    const before = getSessionState();
    clearNotice(); // nothing to clear: same state object
    expect(getSessionState()).toBe(before);
    waitForSessionCheck(1_800_000_000_000);
    expect(getSessionState().retryAt).toBe(1_800_000_000_000);
  });

  it("hasPermission only follows the user's permission list", () => {
    expect(hasPermission(null, "CATALOG_VIEW")).toBe(false);
    expect(hasPermission(testUser("OPERATOR"), "WORK_ORDER_MANAGE")).toBe(true);
    expect(hasPermission(testUser("OPERATOR"), "QUOTATION_MANAGE")).toBe(false);
    expect(hasPermission(testUser("OPERATOR"), "REPORT_VIEW")).toBe(false);
    expect(hasPermission(testUser("ADMIN"), "REPORT_VIEW")).toBe(true);
  });
});
