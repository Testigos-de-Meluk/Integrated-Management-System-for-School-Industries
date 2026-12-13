/**
 * Short confirmations after an action ("Producto guardado"), so the user knows it worked even when
 * the dialog that started it has closed (Nielsen #1, visibility of system status). Shown by
 * <Toaster />; errors stay in the screen or dialog where they happened, next to what must be fixed.
 */
export type ToastTone = "success" | "info" | "warning";
export type Toast = { id: number; tone: ToastTone; message: string; leaving?: boolean };

const DURATION_MS = 5000;
/** The exit animation of Toaster (index.css, --animate-toast-out). */
const EXIT_MS = 180;
let toasts: Toast[] = [];
let nextId = 1;
const listeners = new Set<() => void>();

function emit() {
  for (const listener of listeners) listener();
}

/** Starts the exit animation, then removes the toast. */
export function dismissToast(id: number) {
  if (!toasts.some((toast) => toast.id === id && !toast.leaving)) return;
  toasts = toasts.map((toast) => (toast.id === id ? { ...toast, leaving: true } : toast));
  emit();
  setTimeout(() => {
    toasts = toasts.filter((toast) => toast.id !== id);
    emit();
  }, EXIT_MS);
}

export function showToast(message: string, tone: ToastTone = "success") {
  const id = nextId++;
  toasts = [...toasts.slice(-2), { id, tone, message }];
  emit();
  setTimeout(() => dismissToast(id), DURATION_MS);
}

export function subscribeToasts(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function getToasts() {
  return toasts;
}
