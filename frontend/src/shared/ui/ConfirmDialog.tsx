import { useState, type ReactNode } from "react";

import { ApiError } from "@/shared/api/http";

import { Button } from "./Button";
import { Alert } from "./Feedback";
import { Modal } from "./Modal";
import { showToast } from "./toast";

/** Explicit confirmation before a high-impact action (NFR-03-02, Nielsen #5 error prevention). */
export function ConfirmDialog({
  open,
  title,
  confirmLabel,
  danger = false,
  successMessage,
  onConfirm,
  onClose,
  children,
}: {
  open: boolean;
  title: string;
  confirmLabel: string;
  danger?: boolean;
  /** Shown as a confirmation once the action worked (the dialog closes at that moment). */
  successMessage?: string;
  onConfirm: () => Promise<unknown>;
  onClose: () => void;
  children: ReactNode;
}) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const close = () => {
    setError(null);
    onClose();
  };

  const confirm = async () => {
    setPending(true);
    setError(null);
    try {
      await onConfirm();
      if (successMessage) showToast(successMessage);
      close();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No fue posible completar la acción.");
    } finally {
      setPending(false);
    }
  };

  return (
    <Modal open={open} title={title} onClose={close} size="sm" dismissible={!pending}>
      <div className="space-y-4 text-sm">
        <div className="text-slate-700">{children}</div>
        {error && <Alert tone="danger">{error}</Alert>}
        <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
          <Button variant="secondary" onClick={close} disabled={pending}>
            Cancelar
          </Button>
          <Button variant={danger ? "danger" : "primary"} loading={pending} onClick={confirm}>
            {confirmLabel}
          </Button>
        </div>
      </div>
    </Modal>
  );
}
