import { useEffect, useId, useRef, useState, type ReactNode } from "react";

import { Icon } from "./Icon";

type Size = "sm" | "md" | "lg" | "xl";

/** How long the closing transition lasts (index.css, --duration-exit), so the content stays for it. */
const EXIT_MS = 180;

const SIZES: Record<Size, string> = {
  sm: "max-w-md",
  md: "max-w-lg",
  lg: "max-w-2xl",
  xl: "max-w-4xl",
};

/**
 * Accessible modal on the native <dialog> element: it traps the focus, gives it back to the button
 * that opened it, and closes with Esc, the "Cerrar" (X) button or a click outside it (Nielsen #3,
 * user control and freedom). While an action is running, `dismissible={false}` keeps it open so the
 * result is not lost.
 */
export function Modal({
  open,
  title,
  description,
  onClose,
  size = "md",
  dismissible = true,
  children,
}: {
  open: boolean;
  title: string;
  description?: ReactNode;
  onClose: () => void;
  size?: Size;
  dismissible?: boolean;
  children: ReactNode;
}) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const pressedOutside = useRef(false);
  const titleId = useId();
  const descriptionId = useId();
  // The content stays mounted while the dialog fades out, then goes (a form starts clean next time).
  const [rendered, setRendered] = useState(open);
  // A new key on every opening: the content (and its form) is created again, even if the dialog
  // is reopened while the previous closing animation is still running.
  const openings = useRef(0);
  const wasOpen = useRef(false);
  if (open && !wasOpen.current) openings.current += 1;
  wasOpen.current = open;

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open) {
      setRendered(true);
      if (!dialog.open) dialog.showModal();
      return;
    }
    if (dialog.open) dialog.close();
    const timer = window.setTimeout(() => setRendered(false), EXIT_MS);
    return () => window.clearTimeout(timer);
  }, [open]);

  const requestClose = () => {
    if (dismissible) dialogRef.current?.close();
  };

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      aria-describedby={description ? descriptionId : undefined}
      onClose={onClose}
      onCancel={(event) => {
        // Esc: keep it open while an action is running.
        if (!dismissible) event.preventDefault();
      }}
      // A click that starts and ends on the backdrop closes it; one that only ends there
      // (selecting text and dragging out) does not.
      onMouseDown={(event) => {
        pressedOutside.current = event.target === event.currentTarget;
      }}
      onClick={(event) => {
        if (pressedOutside.current && event.target === event.currentTarget) requestClose();
        pressedOutside.current = false;
      }}
      className={`m-auto w-[calc(100%-2rem)] ${SIZES[size]} max-h-[calc(100dvh-2rem)] overflow-hidden rounded-(--radius-card) bg-white p-0 text-slate-900 shadow-2xl ring-1 ring-slate-900/10`}
    >
      {(open || rendered) && (
        <div key={openings.current} className="flex max-h-[calc(100dvh-2rem)] flex-col">
          <header className="flex items-start gap-4 border-b border-slate-200 px-6 py-4">
            <div className="min-w-0 flex-1">
              <h2 id={titleId} className="text-lg leading-snug font-semibold text-slate-900">
                {title}
              </h2>
              {description && (
                <p id={descriptionId} className="mt-1 text-sm leading-normal text-slate-600">
                  {description}
                </p>
              )}
            </div>
            <button
              type="button"
              onClick={requestClose}
              disabled={!dismissible}
              aria-label="Cerrar"
              title="Cerrar (Esc)"
              className="-mt-1 -mr-2 rounded-md p-2 text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-900 disabled:opacity-40"
            >
              <Icon name="close" size={20} />
            </button>
          </header>
          <div className="overflow-y-auto px-6 py-6 leading-normal">{children}</div>
        </div>
      )}
    </dialog>
  );
}
