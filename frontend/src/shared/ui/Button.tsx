import type { ButtonHTMLAttributes } from "react";

import { Icon, Spinner, type IconName } from "./Icon";

type Variant = "primary" | "secondary" | "danger" | "ghost" | "link";
/** Keyboard shortcuts handled in app/shortcuts.ts. */
type Shortcut = "new" | "prev-page" | "next-page";
const SHORTCUT_KEYS: Record<Shortcut, string> = { new: "N", "prev-page": "[", "next-page": "]" };
type Size = "sm" | "md";

const VARIANTS: Record<Variant, string> = {
  primary:
    "bg-brand-700 text-white shadow-xs hover:bg-brand-800 active:bg-brand-900 disabled:bg-slate-300 disabled:text-slate-600 disabled:shadow-none",
  secondary:
    "border border-slate-300 bg-white text-slate-800 shadow-xs hover:border-slate-400 hover:bg-slate-50 active:bg-slate-100 disabled:bg-slate-50 disabled:text-slate-500",
  // Destructive: its own red, outlined, so it never looks like the main action.
  danger:
    "border border-danger-300 bg-white text-danger-700 shadow-xs hover:border-danger-600 hover:bg-danger-50 active:bg-danger-100 disabled:border-slate-200 disabled:text-slate-500",
  ghost: "text-slate-700 hover:bg-slate-100 active:bg-slate-200 disabled:text-slate-500",
  link: "h-auto! px-0! py-0! text-accent-700 underline-offset-2 hover:underline disabled:text-slate-500 disabled:no-underline",
};

const SIZES: Record<Size, string> = {
  sm: "h-8 px-3 text-xs",
  md: "h-10 px-4 text-sm",
};

/**
 * Buttons with one meaning per color (see index.css). The icon goes with the words, never instead
 * of them (Nielsen #6, recognition rather than recall): the same action has the same icon in every
 * screen. `iconEnd` is for actions that move forward ("Continuar", "Siguiente"). `loading` keeps
 * the label, puts a spinner in place of the icon and blocks a second click (Nielsen #1).
 */
export function Button({
  variant = "primary",
  size = "md",
  loading = false,
  icon,
  iconEnd,
  shortcut,
  className = "",
  title,
  type = "button",
  disabled,
  children,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: Variant;
  size?: Size;
  loading?: boolean;
  icon?: IconName;
  iconEnd?: IconName;
  shortcut?: Shortcut;
}) {
  const key = shortcut ? SHORTCUT_KEYS[shortcut] : undefined;
  const iconSize = size === "sm" ? 14 : 16;
  return (
    <button
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      data-shortcut={shortcut}
      aria-keyshortcuts={key}
      title={title ?? (key ? `Atajo: ${key}` : undefined)}
      className={`inline-flex shrink-0 items-center justify-center gap-2 rounded-(--radius-control) font-medium whitespace-nowrap transition-[background-color,border-color,color,box-shadow,transform] duration-(--duration-fast) ease-(--ease-out) select-none enabled:active:scale-[0.97] disabled:cursor-not-allowed ${SIZES[size]} ${VARIANTS[variant]} ${className}`}
      {...props}
    >
      {loading ? <Spinner size={iconSize} /> : icon && <Icon name={icon} size={iconSize} />}
      {children}
      {iconEnd && !loading && <Icon name={iconEnd} size={iconSize} />}
    </button>
  );
}
