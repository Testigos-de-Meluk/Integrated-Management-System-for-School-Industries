import type { ReactNode } from "react";

import { Icon, Spinner, type IconName } from "./Icon";

export type Tone = "neutral" | "strong" | "brand" | "accent" | "info" | "success" | "warning" | "danger";

const ALERT_STYLES: Record<Exclude<Tone, "brand" | "accent" | "strong">, { box: string; icon: IconName; iconColor: string }> = {
  neutral: { box: "border-slate-200 bg-slate-50 text-slate-800", icon: "info", iconColor: "text-slate-500" },
  info: { box: "border-info-200 bg-info-50 text-info-900", icon: "info", iconColor: "text-info-700" },
  success: {
    box: "border-success-200 bg-success-50 text-success-900",
    icon: "check-circle",
    iconColor: "text-success-700",
  },
  warning: {
    box: "border-warning-200 bg-warning-50 text-warning-900",
    icon: "alert-triangle",
    iconColor: "text-warning-700",
  },
  danger: {
    box: "border-danger-200 bg-danger-50 text-danger-900",
    icon: "alert-circle",
    iconColor: "text-danger-700",
  },
};

/**
 * A message box: errors say what happened and how to fix it (Nielsen #9). The icon and the color
 * repeat what the text says, they never replace it (WCAG 1.4.1). Errors are announced at once
 * (role="alert"), the rest politely (role="status").
 */
export function Alert({
  tone = "danger",
  title,
  children,
  action,
  className = "",
  role,
}: {
  tone?: Exclude<Tone, "brand" | "accent" | "strong">;
  title?: string;
  children?: ReactNode;
  action?: ReactNode;
  className?: string;
  role?: "alert" | "status" | "none";
}) {
  const style = ALERT_STYLES[tone];
  const ariaRole = role ?? (tone === "danger" ? "alert" : "status");
  return (
    <div
      role={ariaRole === "none" ? undefined : ariaRole}
      className={`flex items-start gap-3 rounded-lg border p-3 text-sm leading-normal animate-enter ${style.box} ${className}`}
    >
      <Icon name={style.icon} size={18} className={`mt-px ${style.iconColor}`} />
      <div className="min-w-0 flex-1 space-y-1">
        {title && <p className="font-semibold">{title}</p>}
        {children && <div className="[&_a]:font-medium [&_a]:underline">{children}</div>}
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
}

/** Short inline error under a field or a block (with the icon, not the color alone). */
export function FieldError({
  id,
  announce = false,
  children,
}: {
  id?: string;
  /** Read out at once (for an error that appears after pressing a button). */
  announce?: boolean;
  children: ReactNode;
}) {
  return (
    <p id={id} role={announce ? "alert" : undefined} className="mt-1 flex items-start gap-1 text-xs text-danger-700">
      <Icon name="alert-circle" size={14} className="mt-px" />
      <span>{children}</span>
    </p>
  );
}

const BADGE_STYLES: Record<Tone, string> = {
  // Finished or without effect (Anulada, Rechazada, Inactivo): light grey with a grey dot, so it
  // reads as "closed" and never like an "in progress" status (slate-700 on slate-100 is 9:1).
  neutral: "bg-slate-100 text-slate-700 ring-slate-300",
  // The highest of a ranked set (Superadministrador): filled, so it differs from the light ones.
  strong: "bg-slate-800 text-white ring-slate-800",
  brand: "bg-brand-50 text-brand-700 ring-brand-600/20",
  accent: "bg-accent-50 text-accent-800 ring-accent-600/20",
  info: "bg-info-100 text-info-800 ring-info-600/40",
  success: "bg-success-50 text-success-800 ring-success-600/20",
  warning: "bg-warning-50 text-warning-800 ring-warning-600/25",
  danger: "bg-danger-50 text-danger-800 ring-danger-600/20",
};

const DOT_STYLES: Record<Tone, string> = {
  neutral: "bg-slate-500",
  strong: "bg-white",
  brand: "bg-brand-600",
  accent: "bg-accent-600",
  info: "bg-info-600",
  success: "bg-success-600",
  warning: "bg-warning-600",
  danger: "bg-danger-600",
};

/** Status label (one tone per meaning, the same in every screen). */
export function Badge({
  tone = "neutral",
  children,
  className = "",
}: {
  tone?: Tone;
  children: ReactNode;
  className?: string;
}) {
  return (
    <span
      className={`inline-flex items-center gap-2 rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap ring-1 ring-inset ${BADGE_STYLES[tone]} ${className}`}
    >
      <span aria-hidden="true" className={`h-2 w-2 rounded-full ${DOT_STYLES[tone]}`} />
      {children}
    </span>
  );
}

/** "Loading…" with a spinner, announced to screen readers. */
export function Loading({ children = "Cargando…", className = "" }: { children?: ReactNode; className?: string }) {
  return (
    <p role="status" className={`inline-flex items-center gap-2 text-sm text-slate-600 ${className}`}>
      <Spinner />
      <span>{children}</span>
    </p>
  );
}
