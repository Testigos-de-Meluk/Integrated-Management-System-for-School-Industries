import { useId, useState } from "react";

import { ApiError } from "@/shared/api/http";

import { Button } from "./Button";
import { Alert, FieldError } from "./Feedback";
import { Modal } from "./Modal";
import { showToast } from "./toast";

const MAX_LENGTH = 1000;

/** Asks for a mandatory reason (reject a quotation, annul a work order…). */
export function ReasonDialog({
  open, title, label, hint, confirmLabel, danger = false, warning, successMessage, onConfirm, onClose,
}: {
  open: boolean;
  title: string;
  label: string;
  hint: string;
  confirmLabel: string;
  danger?: boolean;
  /** Shown above the reason, e.g. "anúlela también en Odoo". */
  warning?: string;
  /** Shown as a confirmation once the action worked. */
  successMessage?: string;
  onConfirm: (reason: string) => Promise<unknown>;
  onClose: () => void;
}) {
  const [reason, setReason] = useState("");
  const [fieldError, setFieldError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const hintId = useId();
  const errorId = useId();

  const close = () => {
    setReason("");
    setFieldError(null);
    setError(null);
    onClose();
  };

  const confirm = async () => {
    if (!reason.trim()) {
      setFieldError("El motivo es obligatorio.");
      return;
    }
    setPending(true);
    setFieldError(null);
    setError(null);
    try {
      await onConfirm(reason.trim());
      if (successMessage) showToast(successMessage);
      close();
    } catch (err) {
      if (err instanceof ApiError) {
        const fieldMessages = Object.values(err.fieldErrors).flat();
        setError(fieldMessages.length ? fieldMessages.join(" ") : err.message);
      } else {
        setError("No fue posible conectar con el servidor. Intente de nuevo.");
      }
    } finally {
      setPending(false);
    }
  };

  return (
    <Modal open={open} title={title} onClose={close} dismissible={!pending}>
      <div className="space-y-3 text-sm">
        {warning && <Alert tone="warning" role="none">{warning}</Alert>}
        <div>
          <label htmlFor="reason" className="mb-1 block font-medium text-slate-700">
            {label}
          </label>
          <textarea
            id="reason"
            rows={4}
            maxLength={MAX_LENGTH}
            required
            aria-invalid={Boolean(fieldError)}
            aria-describedby={fieldError ? `${errorId} ${hintId}` : hintId}
            className="field resize-y"
            value={reason}
            onChange={(e) => {
              setReason(e.target.value);
              if (fieldError && e.target.value.trim()) setFieldError(null);
            }}
          />
          {fieldError && <FieldError id={errorId} announce>{fieldError}</FieldError>}
          <div className="mt-1 flex justify-between gap-3 text-xs text-slate-600">
            <p id={hintId}>{hint}</p>
            <p aria-hidden="true" className="shrink-0 tabular-nums">
              {reason.length}/{MAX_LENGTH}
            </p>
          </div>
        </div>
        {error && <Alert tone="danger">{error}</Alert>}
        <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
          <Button variant="secondary" onClick={close} disabled={pending}>Cancelar</Button>
          <Button variant={danger ? "danger" : "primary"} loading={pending} onClick={confirm}>
            {confirmLabel}
          </Button>
        </div>
      </div>
    </Modal>
  );
}
