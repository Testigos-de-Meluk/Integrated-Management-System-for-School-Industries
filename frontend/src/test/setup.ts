import "@testing-library/jest-dom/vitest";

import { cleanup } from "@testing-library/react";
import { afterAll, afterEach, beforeAll } from "vitest";

import { endSession } from "@/shared/auth/session";

import { server } from "./server";

// jsdom has no modal <dialog> yet: minimal stand-in for the native behaviour used by Modal.
if (!HTMLDialogElement.prototype.showModal) {
  HTMLDialogElement.prototype.showModal = function showModal(this: HTMLDialogElement) {
    this.setAttribute("open", "");
  };
  HTMLDialogElement.prototype.close = function close(this: HTMLDialogElement) {
    if (!this.hasAttribute("open")) return;
    this.removeAttribute("open");
    this.dispatchEvent(new Event("close"));
  };
}

// Any request without a handler fails the test: nothing reaches a real server.
beforeAll(() => {
  server.listen({ onUnhandledFrame: "error" });
  // The app calls relative URLs (/api/...), as a browser does; Node's fetch needs absolute ones.
  // Installed after MSW so MSW still sees every request.
  const fetchWithBase = globalThis.fetch;
  globalThis.fetch = (input, init) =>
    fetchWithBase(typeof input === "string" && input.startsWith("/") ? new URL(input, location.origin) : input, init);
});
afterEach(() => {
  cleanup();
  server.resetHandlers();
  endSession();
});
afterAll(() => server.close());
