import { useSyncExternalStore } from "react";

import { Icon, type IconName } from "./Icon";
import { dismissToast, getToasts, subscribeToasts, type ToastTone } from "./toast";

const STYLES: Record<ToastTone, { icon: IconName; color: string }> = {
  success: { icon: "check-circle", color: "text-success-600" },
  info: { icon: "info", color: "text-info-600" },
  warning: { icon: "alert-triangle", color: "text-warning-600" },
};

/** Where the confirmations of shared/ui/toast.ts appear (bottom right, announced politely). */
export function Toaster() {
  const toasts = useSyncExternalStore(subscribeToasts, getToasts, getToasts);
  return (
    <div
      aria-live="polite"
      role="region"
      aria-label="Avisos"
      className="pointer-events-none fixed right-4 bottom-4 z-50 flex w-[min(24rem,calc(100%-2rem))] flex-col gap-2"
    >
      {toasts.map((toast) => (
        <div
          key={toast.id}
          className={`pointer-events-auto flex items-start gap-3 rounded-(--radius-card) bg-slate-900 px-4 py-3 text-sm text-white shadow-xl ring-1 ring-white/10 ${toast.leaving ? "animate-toast-out" : "animate-toast-in"}`}
        >
          <Icon name={STYLES[toast.tone].icon} size={18} className={`mt-px ${STYLES[toast.tone].color}`} />
          <p className="flex-1">{toast.message}</p>
          <button
            type="button"
            onClick={() => dismissToast(toast.id)}
            aria-label="Cerrar aviso"
            className="-m-1 rounded p-1 text-slate-300 hover:bg-white/10 hover:text-white"
          >
            <Icon name="close" size={16} />
          </button>
        </div>
      ))}
    </div>
  );
}
