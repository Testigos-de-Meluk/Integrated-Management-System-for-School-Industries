import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { Button } from "@/shared/ui/Button";

import { useKeyboardShortcuts } from "./shortcuts";

// jsdom has no layout: every element counts as visible for these tests.
Object.defineProperty(HTMLElement.prototype, "offsetParent", { get: () => document.body, configurable: true });

function Screen({ onNew, navigate, openHelp }: { onNew: () => void; navigate: (to: string) => void; openHelp: () => void }) {
  useKeyboardShortcuts({ goTo: [{ key: "c", to: "/clientes", label: "Clientes" }], navigate, openHelp });
  return (
    <>
      <form className="filter-bar">
        <label>
          Nombre
          <input />
        </label>
      </form>
      <Button shortcut="new" onClick={onNew}>Nuevo producto</Button>
    </>
  );
}

function setup() {
  const handlers = { onNew: vi.fn(), navigate: vi.fn(), openHelp: vi.fn() };
  render(<Screen {...handlers} />);
  return { ...handlers, user: userEvent.setup() };
}

describe("keyboard shortcuts", () => {
  it("N presses the button marked as new, and the button shows its key", async () => {
    const { user, onNew } = setup();
    await user.keyboard("n");
    expect(onNew).toHaveBeenCalledOnce();
    expect(screen.getByRole("button", { name: "Nuevo producto" })).toHaveAttribute("aria-keyshortcuts", "N");
  });

  it("/ goes to the search, and typing there never fires a shortcut", async () => {
    const { user, onNew } = setup();
    await user.keyboard("/");
    expect(screen.getByLabelText("Nombre")).toHaveFocus();
    await user.keyboard("n");
    expect(screen.getByLabelText("Nombre")).toHaveValue("n");
    expect(onNew).not.toHaveBeenCalled();
  });

  it("G then a letter opens a section, and ? opens the help", async () => {
    const { user, navigate, openHelp } = setup();
    await user.keyboard("gc");
    expect(navigate).toHaveBeenCalledWith("/clientes");
    await user.keyboard("?");
    expect(openHelp).toHaveBeenCalledOnce();
  });

  it("does nothing with Ctrl or while a dialog is open", async () => {
    const { user, onNew } = setup();
    await user.keyboard("{Control>}n{/Control}");
    const dialog = document.createElement("dialog");
    dialog.setAttribute("open", "");
    document.body.append(dialog);
    await user.keyboard("n");
    dialog.remove();
    expect(onNew).not.toHaveBeenCalled();
  });
});
