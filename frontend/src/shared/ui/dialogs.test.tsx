import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";

import { ApiError } from "@/shared/api/http";

import { Button } from "./Button";
import { ConfirmDialog } from "./ConfirmDialog";
import { ReasonDialog } from "./ReasonDialog";
import { TextField } from "./TextField";

function Reason({ onConfirm }: { onConfirm: (reason: string) => Promise<unknown> }) {
  const [open, setOpen] = useState(true);
  return (
    <>
      <p>{open ? "abierto" : "cerrado"}</p>
      <ReasonDialog open={open} title="Rechazar cotización" label="Motivo del rechazo" hint="Se enviará al solicitante."
        confirmLabel="Rechazar" danger warning="Esta acción no se puede deshacer." onConfirm={onConfirm} onClose={() => setOpen(false)} />
    </>
  );
}

describe("ReasonDialog", () => {
  it("requires a reason, sends it trimmed and closes", async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn().mockResolvedValue(undefined);
    render(<Reason onConfirm={onConfirm} />);
    expect(screen.getByText("Esta acción no se puede deshacer.")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Rechazar" }));
    expect(screen.getByRole("alert")).toHaveTextContent("El motivo es obligatorio.");
    expect(onConfirm).not.toHaveBeenCalled();

    await user.type(screen.getByLabelText("Motivo del rechazo"), "  Precio fuera del presupuesto  ");
    await user.click(screen.getByRole("button", { name: "Rechazar" }));
    expect(onConfirm).toHaveBeenCalledWith("Precio fuera del presupuesto");
    await waitFor(() => expect(screen.getByText("cerrado")).toBeInTheDocument());
  });

  it("shows the server's field messages and stays open", async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn().mockRejectedValue(
      new ApiError(400, { detail: "Revise los datos.", errors: { reason: ["El motivo es muy corto."] } }),
    );
    render(<Reason onConfirm={onConfirm} />);
    await user.type(screen.getByLabelText("Motivo del rechazo"), "x");
    await user.click(screen.getByRole("button", { name: "Rechazar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("El motivo es muy corto.");
    expect(screen.getByText("abierto")).toBeInTheDocument();
  });

  it("uses the server's general message when there are no field errors", async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn().mockRejectedValue(new ApiError(409, { detail: "La cotización ya fue aprobada.", errors: {} }));
    render(<Reason onConfirm={onConfirm} />);
    await user.type(screen.getByLabelText("Motivo del rechazo"), "Motivo");
    await user.click(screen.getByRole("button", { name: "Rechazar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("La cotización ya fue aprobada.");
  });

  it("explains a connection failure, and Cancelar closes without sending", async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn().mockRejectedValue(new TypeError("Failed to fetch"));
    render(<Reason onConfirm={onConfirm} />);
    await user.type(screen.getByLabelText("Motivo del rechazo"), "Motivo");
    await user.click(screen.getByRole("button", { name: "Rechazar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("No fue posible conectar con el servidor.");
    await user.click(screen.getByRole("button", { name: "Cancelar" }));
    expect(screen.getByText("cerrado")).toBeInTheDocument();
  });
});

function Confirm({ onConfirm }: { onConfirm: () => Promise<unknown> }) {
  const [open, setOpen] = useState(true);
  return (
    <>
      <p>{open ? "abierto" : "cerrado"}</p>
      <ConfirmDialog open={open} title="Desactivar usuario" confirmLabel="Desactivar" danger onConfirm={onConfirm} onClose={() => setOpen(false)}>
        ¿Desea desactivar la cuenta?
      </ConfirmDialog>
    </>
  );
}

describe("ConfirmDialog", () => {
  it("asks before a high-impact action and closes when it succeeds", async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn().mockResolvedValue(undefined);
    render(<Confirm onConfirm={onConfirm} />);
    expect(screen.getByRole("dialog")).toHaveTextContent("¿Desea desactivar la cuenta?");
    await user.click(screen.getByRole("button", { name: "Desactivar" }));
    expect(onConfirm).toHaveBeenCalledOnce();
    await waitFor(() => expect(screen.getByText("cerrado")).toBeInTheDocument());
  });

  it("shows why it failed (server or connection)", async () => {
    const user = userEvent.setup();
    const onConfirm = vi
      .fn()
      .mockRejectedValueOnce(new ApiError(409, { detail: "No puede desactivarse a sí mismo.", errors: {} }))
      .mockRejectedValueOnce(new Error("boom"));
    render(<Confirm onConfirm={onConfirm} />);
    await user.click(screen.getByRole("button", { name: "Desactivar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("No puede desactivarse a sí mismo.");
    await user.click(screen.getByRole("button", { name: "Desactivar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("No fue posible completar la acción.");
    await user.click(screen.getByRole("button", { name: "Cancelar" }));
    expect(screen.getByText("cerrado")).toBeInTheDocument();
  });
});

describe("TextField and Button", () => {
  it("links the label to the input and shows the error instead of the hint", () => {
    const { rerender } = render(<TextField label="Correo" name="email" hint="Correo institucional" />);
    expect(screen.getByLabelText("Correo")).toHaveAttribute("aria-invalid", "false");
    expect(screen.getByText("Correo institucional")).toBeInTheDocument();
    rerender(<TextField label="Correo" name="email" hint="Correo institucional" error="Ingrese un correo válido." />);
    expect(screen.getByLabelText("Correo")).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByText("Ingrese un correo válido.")).toBeInTheDocument();
    expect(screen.queryByText("Correo institucional")).not.toBeInTheDocument();
  });

  it("a password field shows and hides what was typed with the eye button", async () => {
    const user = userEvent.setup();
    render(<TextField label="Contraseña" name="password" type="password" />);
    const input = screen.getByLabelText("Contraseña");
    expect(input).toHaveAttribute("type", "password");
    await user.click(screen.getByRole("button", { name: "Mostrar contraseña" }));
    expect(input).toHaveAttribute("type", "text");
    expect(screen.getByRole("button", { name: "Ocultar contraseña" })).toHaveAttribute("aria-pressed", "true");
    await user.click(screen.getByRole("button", { name: "Ocultar contraseña" }));
    expect(input).toHaveAttribute("type", "password");
  });

  it("buttons never submit a form by accident", () => {
    render(<Button variant="link">Ver</Button>);
    expect(screen.getByRole("button", { name: "Ver" })).toHaveAttribute("type", "button");
  });
});
