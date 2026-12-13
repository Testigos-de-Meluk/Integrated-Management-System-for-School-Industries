import type { ButtonHTMLAttributes } from "react";

import { buttonClass, type Size, type Variant } from "./buttonStyles";
import { Icon, Spinner, type IconName } from "./Icon";

/** Keyboard shortcuts handled in app/shortcuts.ts. */
type Shortcut = "new" | "prev-page" | "next-page";
const SHORTCUT_KEYS: Record<Shortcut, string> = { new: "N", "prev-page": "[", "next-page": "]" };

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
      className={`${buttonClass(variant, size)} ${className}`}
      {...props}
    >
      {loading ? <Spinner size={iconSize} /> : icon && <Icon name={icon} size={iconSize} />}
      {children}
      {iconEnd && !loading && <Icon name={iconEnd} size={iconSize} />}
    </button>
  );
}
