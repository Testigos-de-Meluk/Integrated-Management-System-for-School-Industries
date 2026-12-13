import { useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";

export type MenuItem =
  | { label: string; onSelect: () => void; danger?: boolean; disabled?: boolean; hint?: string }
  | "separator";

/**
 * Row menu (⋮) for secondary or risky actions, so they are not one click away from the safe ones
 * (Nielsen #5, error prevention). WAI-ARIA menu button pattern: the button says it opens a menu,
 * arrows move between items, Escape or Tab close it and focus goes back to the button. The list is
 * placed with `position: fixed` in a portal on <body>: a scrolling table never cuts it, and the page
 * animation (a transform on the page container) cannot move it away from its button.
 */
export function Menu({ label, items }: { label: string; items: MenuItem[] }) {
  const [open, setOpen] = useState(false);
  const [place, setPlace] = useState<{ top?: number; bottom?: number; right: number } | null>(null);
  const button = useRef<HTMLButtonElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const menuId = useId();

  const close = (focusButton = true) => {
    setOpen(false);
    setPlace(null);
    if (focusButton) button.current?.focus();
  };

  // Where the list goes: under its button, or above it near the bottom of the window.
  const placeList = () => {
    if (!button.current) return;
    const rect = button.current.getBoundingClientRect();
    // clientWidth leaves the scrollbar out, so the right edges of the list and the button match.
    const right = document.documentElement.clientWidth - rect.right;
    const room = window.innerHeight - rect.bottom;
    setPlace(room < 160 ? { bottom: window.innerHeight - rect.top + 4, right } : { top: rect.bottom + 4, right });
  };

  useLayoutEffect(() => {
    if (open) placeList();
  }, [open]);

  // The list exists once its place is known: then focus goes to its first usable item.
  useEffect(() => {
    if (open && place) list.current?.querySelector<HTMLButtonElement>('[role="menuitem"]:not([disabled])')?.focus();
  }, [open, place]);

  useEffect(() => {
    if (!open) return;
    const outside = (event: MouseEvent) => {
      if (!list.current?.contains(event.target as Node) && !button.current?.contains(event.target as Node)) close(false);
    };
    // Scrolling or resizing moves the list with its button instead of closing it (a person may
    // scroll to reach the last item).
    document.addEventListener("mousedown", outside);
    window.addEventListener("scroll", placeList, true);
    window.addEventListener("resize", placeList);
    return () => {
      document.removeEventListener("mousedown", outside);
      window.removeEventListener("scroll", placeList, true);
      window.removeEventListener("resize", placeList);
    };
  }, [open]);

  const onKeyDown = (event: React.KeyboardEvent) => {
    const enabled = [...(list.current?.querySelectorAll<HTMLButtonElement>('[role="menuitem"]:not([disabled])') ?? [])];
    const index = enabled.indexOf(document.activeElement as HTMLButtonElement);
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const step = event.key === "ArrowDown" ? 1 : -1;
      enabled[(index + step + enabled.length) % enabled.length]?.focus();
    } else if (event.key === "Home" || event.key === "End") {
      event.preventDefault();
      enabled[event.key === "Home" ? 0 : enabled.length - 1]?.focus();
    } else if (event.key === "Escape") {
      event.preventDefault();
      close();
    } else if (event.key === "Tab") {
      close(false);
    }
  };

  return (
    <>
      <button
        ref={button}
        type="button"
        aria-label={label}
        title={label}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        onClick={() => setOpen(!open)}
        className="inline-flex h-8 w-8 items-center justify-center rounded-(--radius-control) text-slate-700 transition-colors duration-(--duration-fast) hover:bg-slate-100 aria-expanded:bg-slate-100"
      >
        <svg aria-hidden="true" viewBox="0 0 16 16" className="h-4 w-4" fill="currentColor">
          <circle cx="8" cy="3" r="1.5" />
          <circle cx="8" cy="8" r="1.5" />
          <circle cx="8" cy="13" r="1.5" />
        </svg>
      </button>
      {open &&
        place &&
        createPortal(
        <div
          ref={list}
          id={menuId}
          role="menu"
          aria-label={label}
          onKeyDown={onKeyDown}
          style={{ top: place.top, bottom: place.bottom, right: place.right }}
          className="fixed z-40 min-w-56 rounded-(--radius-control) border border-slate-200 bg-white py-1 text-sm shadow-lg animate-fade-in"
        >
          {items.map((item, index) =>
            item === "separator" ? (
              <div key={`separator-${index}`} role="separator" className="my-1 border-t border-slate-200" />
            ) : (
              <MenuButton key={item.label} item={item} onDone={() => close()} />
            ),
          )}
        </div>,
          document.body,
        )}
    </>
  );
}

function MenuButton({ item, onDone }: { item: Exclude<MenuItem, "separator">; onDone: () => void }): ReactNode {
  return (
    <button
      type="button"
      role="menuitem"
      disabled={item.disabled}
      title={item.hint}
      onClick={() => {
        onDone();
        item.onSelect();
      }}
      className={`block w-full px-3 py-2 text-left transition-colors duration-(--duration-fast) hover:bg-slate-100 focus:outline-none focus-visible:bg-slate-100 disabled:cursor-not-allowed disabled:text-slate-500 ${
        item.danger ? "text-danger-700" : "text-slate-800"
      }`}
    >
      {item.label}
      {item.disabled && item.hint && <span className="block text-xs text-slate-500">{item.hint}</span>}
    </button>
  );
}
