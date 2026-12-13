import { act, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { endSession } from "@/shared/auth/session";
import { useRememberedState } from "@/shared/rememberedState";

import { Button } from "./Button";
import { Alert, Badge } from "./Feedback";
import { Modal } from "./Modal";
import { Toaster } from "./Toaster";
import { showToast } from "./toast";

function Dialog({ dismissible = true }: { dismissible?: boolean }) {
  const [open, setOpen] = useState(true);
  return (
    <>
      <p>{open ? "abierto" : "cerrado"}</p>
      <Modal open={open} title="Editar producto" description="Los cambios quedan en la auditoría." dismissible={dismissible}
        onClose={() => setOpen(false)}>
        <p>Contenido</p>
      </Modal>
    </>
  );
}

describe("Modal", () => {
  it("is named by its title and described by its description", () => {
    render(<Dialog />);
    const dialog = screen.getByRole("dialog", { name: "Editar producto" });
    expect(dialog).toHaveAccessibleDescription("Los cambios quedan en la auditoría.");
  });

  it("closes with its Cerrar (X) button", async () => {
    const user = userEvent.setup();
    render(<Dialog />);
    await user.click(screen.getByRole("button", { name: "Cerrar" }));
    expect(screen.getByText("cerrado")).toBeInTheDocument();
  });

  it("closes with a click outside it, not with one inside", () => {
    render(<Dialog />);
    const dialog = screen.getByRole("dialog");
    fireEvent.mouseDown(screen.getByText("Contenido"));
    fireEvent.click(dialog);
    expect(screen.getByText("abierto")).toBeInTheDocument();
    // The backdrop belongs to the <dialog> element itself.
    fireEvent.mouseDown(dialog);
    fireEvent.click(dialog);
    expect(screen.getByText("cerrado")).toBeInTheDocument();
  });

  it("stays open while an action runs", () => {
    render(<Dialog dismissible={false} />);
    const dialog = screen.getByRole("dialog");
    expect(screen.getByRole("button", { name: "Cerrar" })).toBeDisabled();
    fireEvent.mouseDown(dialog);
    fireEvent.click(dialog);
    const esc = new Event("cancel", { cancelable: true });
    dialog.dispatchEvent(esc);
    expect(esc.defaultPrevented).toBe(true);
    expect(screen.getByText("abierto")).toBeInTheDocument();
  });
});

describe("Alert, Badge and Button", () => {
  it("announces errors at once and other messages politely", () => {
    render(
      <>
        <Alert tone="danger">No fue posible guardar.</Alert>
        <Alert tone="success">Guardado.</Alert>
      </>,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("No fue posible guardar.");
    expect(screen.getByRole("status")).toHaveTextContent("Guardado.");
  });

  it("a badge says its status in words (the color only repeats it)", () => {
    render(<Badge tone="warning">Pendiente</Badge>);
    expect(screen.getByText("Pendiente")).toBeVisible();
  });

  it("a loading button keeps its label, is busy and cannot be clicked twice", async () => {
    const onClick = vi.fn();
    render(<Button loading onClick={onClick}>Guardar</Button>);
    const button = screen.getByRole("button", { name: "Guardar" });
    expect(button).toBeDisabled();
    expect(button).toHaveAttribute("aria-busy", "true");
    await userEvent.setup().click(button);
    expect(onClick).not.toHaveBeenCalled();
  });
});

describe("Toaster", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("shows a confirmation, lets the user close it and removes it by itself", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    render(<Toaster />);
    act(() => showToast("Producto registrado."));
    expect(screen.getByText("Producto registrado.")).toBeInTheDocument();
    act(() => showToast("Cliente registrado."));
    fireEvent.click(screen.getAllByRole("button", { name: "Cerrar aviso" })[0]);
    act(() => {
      vi.advanceTimersByTime(180); // its exit animation
    });
    expect(screen.queryByText("Producto registrado.")).not.toBeInTheDocument();
    act(() => {
      vi.advanceTimersByTime(5000 + 180);
    });
    expect(screen.queryByText("Cliente registrado.")).not.toBeInTheDocument();
  });
});

describe("useRememberedState", () => {
  function Filters() {
    const [text, setText] = useRememberedState("test.text", "");
    return <input aria-label="Buscar" value={text} onChange={(event) => setText(event.target.value)} />;
  }

  it("keeps a list's filter after leaving the screen, and forgets it when the session ends", async () => {
    const user = userEvent.setup();
    const first = render(<Filters />);
    await user.type(screen.getByLabelText("Buscar"), "Colegio");
    first.unmount(); // the user opens a detail…
    const second = render(<Filters />);
    expect(screen.getByLabelText("Buscar")).toHaveValue("Colegio"); // …and comes back
    second.unmount();
    endSession(); // logout or inactivity: the next person starts clean
    render(<Filters />);
    expect(screen.getByLabelText("Buscar")).toHaveValue("");
  });
});
