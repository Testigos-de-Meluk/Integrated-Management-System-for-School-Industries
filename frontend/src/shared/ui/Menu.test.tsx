import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { Menu } from "./Menu";

function setup() {
  const verify = vi.fn();
  const restore = vi.fn();
  render(
    <Menu
      label="Más acciones de copia.enc"
      items={[
        { label: "Verificar integridad ahora", onSelect: verify },
        "separator",
        { label: "Restaurar…", danger: true, onSelect: restore },
        { label: "Bloqueada", disabled: true, hint: "No disponible ahora", onSelect: vi.fn() },
      ]}
    />,
  );
  return { verify, restore, button: screen.getByRole("button", { name: "Más acciones de copia.enc" }) };
}

describe("Menu (row actions)", () => {
  it("says it opens a menu, focuses the first item and runs the chosen one", async () => {
    const user = userEvent.setup();
    const { button, restore } = setup();
    expect(button).toHaveAttribute("aria-haspopup", "menu");
    expect(button).toHaveAttribute("aria-expanded", "false");

    await user.click(button);
    expect(button).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("menu")).toBeInTheDocument();
    expect(screen.getByRole("menuitem", { name: "Verificar integridad ahora" })).toHaveFocus();
    expect(screen.getByRole("separator")).toBeInTheDocument();
    expect(screen.getByRole("menuitem", { name: /Bloqueada/ })).toBeDisabled();
    expect(screen.getByText("No disponible ahora")).toBeInTheDocument();

    await user.click(screen.getByRole("menuitem", { name: "Restaurar…" }));
    expect(restore).toHaveBeenCalledOnce();
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
  });

  it("moves with the arrows, skips disabled items and closes with Escape on the button", async () => {
    const user = userEvent.setup();
    const { button, verify } = setup();
    await user.click(button);
    await user.keyboard("{ArrowDown}");
    expect(screen.getByRole("menuitem", { name: "Restaurar…" })).toHaveFocus();
    await user.keyboard("{ArrowDown}"); // the disabled item is skipped: back to the first
    expect(screen.getByRole("menuitem", { name: "Verificar integridad ahora" })).toHaveFocus();
    await user.keyboard("{ArrowUp}");
    expect(screen.getByRole("menuitem", { name: "Restaurar…" })).toHaveFocus();
    await user.keyboard("{Home}{Enter}");
    expect(verify).toHaveBeenCalledOnce();

    await user.click(button);
    await user.keyboard("{End}{Escape}");
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
    expect(button).toHaveFocus();
  });

  it("closes when clicking outside", async () => {
    const user = userEvent.setup();
    const { button } = setup();
    await user.click(button);
    await user.click(document.body);
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
  });
});
