import { useEffect, useRef } from "react";

/**
 * Keyboard shortcuts of the internal screens (Nielsen #7, flexibility and efficiency of use). They
 * only speed things up: every action is still a visible button. They never fire while the user is
 * typing, while a dialog is open or with Ctrl / Alt / Cmd (those belong to the browser).
 *
 *   ?        list of shortcuts            /        go to the search of the screen
 *   N        new record (data-shortcut="new")
 *   [  ]     previous / next page (data-shortcut="prev-page" / "next-page")
 *   G then a letter: go to a section (see GO_TO)
 */
export type GoTo = { key: string; to: string; label: string };

/** Second key after G. Only the sections the user can open are offered. */
export const GO_TO_KEYS: Record<string, string> = {
  "/": "i",
  "/catalogo": "a",
  "/clientes": "c",
  "/cotizaciones": "t",
  "/ordenes-trabajo": "o",
  "/exportacion-odoo": "e",
  "/historial-precios": "h",
  "/respaldos": "r",
  "/bitacora": "b",
  "/cuentas": "u",
};

const SEQUENCE_MS = 1500;

function isTyping(target: EventTarget | null) {
  if (!(target instanceof HTMLElement)) return false;
  return (
    target.isContentEditable ||
    ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName) ||
    target.closest("[role='combobox'], [role='listbox']") !== null
  );
}

function visible(element: Element) {
  return element instanceof HTMLElement && element.offsetParent !== null;
}

/** Clicks the first visible, enabled element marked with data-shortcut="<name>". */
function press(name: string): boolean {
  const target = [...document.querySelectorAll<HTMLButtonElement>(`[data-shortcut="${name}"]`)].find(
    (element) => visible(element) && !element.disabled,
  );
  target?.click();
  return Boolean(target);
}

function focusSearch(): boolean {
  const field =
    document.querySelector<HTMLElement>("[data-shortcut='search']") ??
    document.querySelector<HTMLElement>(".filter-bar input:not([type='date']), .filter-bar select");
  if (!field || !visible(field)) return false;
  field.focus();
  if (field instanceof HTMLInputElement) field.select();
  return true;
}

export function useKeyboardShortcuts({
  goTo,
  navigate,
  openHelp,
}: {
  goTo: GoTo[];
  navigate: (to: string) => void;
  openHelp: () => void;
}) {
  const waitingForSection = useRef(0);
  const latest = useRef({ goTo, navigate, openHelp });
  useEffect(() => {
    latest.current = { goTo, navigate, openHelp };
  });

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.defaultPrevented || event.ctrlKey || event.metaKey || event.altKey) return;
      if (isTyping(event.target) || document.querySelector("dialog[open]")) return;
      const key = event.key.length === 1 ? event.key.toLowerCase() : event.key;
      const { goTo: sections, navigate: go, openHelp: help } = latest.current;

      if (Date.now() - waitingForSection.current < SEQUENCE_MS) {
        waitingForSection.current = 0;
        const section = sections.find((item) => item.key === key);
        if (section) {
          event.preventDefault();
          go(section.to);
        }
        return;
      }

      let handled = true;
      if (key === "?") help();
      else if (key === "/") handled = focusSearch();
      else if (key === "g") waitingForSection.current = Date.now();
      else if (key === "n") handled = press("new");
      else if (key === "[") handled = press("prev-page");
      else if (key === "]") handled = press("next-page");
      else handled = false;
      if (handled) event.preventDefault();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);
}
