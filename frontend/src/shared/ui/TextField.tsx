import { forwardRef, useId, useState, type InputHTMLAttributes } from "react";

import { FieldError } from "./Feedback";
import { Icon } from "./Icon";

type Props = InputHTMLAttributes<HTMLInputElement> & {
  label: string;
  error?: string;
  hint?: string;
};

/**
 * Labelled input that shows how to fix a validation error (NFR-03-02). The error and the hint are
 * linked to the input (aria-describedby), so screen readers read them with the field. A password
 * field gets the usual eye button on its right to show or hide what was typed.
 */
export const TextField = forwardRef<HTMLInputElement, Props>(function TextField(
  { label, error, hint, id, className = "", type, ...props },
  ref,
) {
  const fallbackId = useId();
  const inputId = id ?? props.name ?? fallbackId;
  const errorId = `${inputId}-error`;
  const hintId = `${inputId}-hint`;
  const [revealed, setRevealed] = useState(false);
  const isPassword = type === "password";
  // The error replaces the hint: it already says how to fix the value.
  const describedBy = error ? errorId : hint ? hintId : undefined;
  return (
    <div className={className}>
      <label htmlFor={inputId} className="mb-1.5 block text-sm font-medium text-slate-700">
        {label}
      </label>
      <div className="relative">
        <input
          ref={ref}
          id={inputId}
          type={isPassword && revealed ? "text" : type}
          aria-invalid={Boolean(error)}
          aria-describedby={describedBy}
          className={`field ${isPassword ? "pr-11" : ""}`}
          {...props}
        />
        {isPassword && (
          <button
            type="button"
            onClick={() => setRevealed((shown) => !shown)}
            aria-label={revealed ? "Ocultar contraseña" : "Mostrar contraseña"}
            aria-pressed={revealed}
            aria-controls={inputId}
            title={revealed ? "Ocultar contraseña" : "Mostrar contraseña"}
            className="absolute inset-y-0 right-0 flex w-11 items-center justify-center rounded-r-(--radius-control) text-slate-500 transition-colors duration-(--duration-fast) hover:text-slate-900"
          >
            <Icon name={revealed ? "eye-off" : "eye"} size={18} />
          </button>
        )}
      </div>
      {error ? (
        <FieldError id={errorId}>{error}</FieldError>
      ) : hint ? (
        <p id={hintId} className="mt-1 text-xs text-slate-600">
          {hint}
        </p>
      ) : null}
    </div>
  );
});
