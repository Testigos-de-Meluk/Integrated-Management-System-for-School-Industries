import { useQuery } from "@tanstack/react-query";
import { useEffect, useId, useState, type KeyboardEvent, type ReactNode } from "react";

const DEBOUNCE_MS = 250;

/** Bolds the part of the value that matches what was typed. */
export function Highlighted({ value, text }: { value: string; text: string }) {
  const wanted = text.trim().toLocaleLowerCase("es");
  const at = wanted ? value.toLocaleLowerCase("es").indexOf(wanted) : -1;
  if (at < 0) return <>{value}</>;
  return (
    <>
      {value.slice(0, at)}
      <strong className="font-semibold text-slate-900">{value.slice(at, at + wanted.length)}</strong>
      {value.slice(at + wanted.length)}
    </>
  );
}

/**
 * Chooses a record (a customer, a product) while typing, like the filters' suggestions (ARIA
 * combobox): the matches appear from the first character; arrows move, Enter picks (or takes the
 * only match), Esc closes. The list is in the page flow, not floating, so a dialog, a card or a
 * scrolling table never cuts it. Disabled records are listed but cannot be chosen.
 */
export function SearchPicker<T>({
  label,
  showLabel = false,
  placeholder,
  source,
  search,
  keyOf,
  renderOption,
  isDisabled = () => false,
  emptyText,
  onPick,
  className = "",
}: {
  label: string;
  showLabel?: boolean;
  placeholder: string;
  /** Stable name of what is searched (query cache key), e.g. "customers". */
  source: string;
  search: (text: string) => Promise<T[]>;
  keyOf: (item: T) => string;
  renderOption: (item: T, text: string) => ReactNode;
  isDisabled?: (item: T) => boolean;
  emptyText: string;
  onPick: (item: T) => void;
  className?: string;
}) {
  const inputId = useId();
  const listId = useId();
  const [text, setText] = useState("");
  const [debounced, setDebounced] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);

  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(text.trim()), DEBOUNCE_MS);
    return () => window.clearTimeout(timer);
  }, [text]);

  const { data, isFetching } = useQuery({
    queryKey: ["search-picker", source, debounced],
    queryFn: () => search(debounced),
    enabled: debounced.length >= 1,
    staleTime: 30_000,
  });
  const options = debounced ? (data ?? []) : [];
  const expanded = open && options.length > 0;
  const nothingFound = open && !!debounced && !!data && !isFetching && options.length === 0;

  const pick = (item: T) => {
    if (isDisabled(item)) return;
    onPick(item);
    setText("");
    setDebounced("");
    setActive(-1);
  };

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setOpen(true);
      if (expanded) setActive((index) => (index + 1) % options.length);
    } else if (event.key === "ArrowUp" && expanded) {
      event.preventDefault();
      setActive((index) => (index <= 0 ? options.length - 1 : index - 1));
    } else if (event.key === "Enter" && expanded) {
      event.preventDefault(); // never submits the surrounding form
      const chosen = active >= 0 ? options[active] : options.length === 1 ? options[0] : undefined;
      if (chosen !== undefined) pick(chosen);
    } else if (event.key === "Escape" && expanded) {
      event.preventDefault();
      setOpen(false);
    }
  };

  return (
    <div className={className}>
      <label htmlFor={inputId} className={showLabel ? "mb-1 block text-sm font-medium text-slate-700" : "sr-only"}>
        {label}
      </label>
      <input
        id={inputId}
        role="combobox"
        aria-autocomplete="list"
        aria-expanded={expanded}
        aria-controls={listId}
        aria-activedescendant={expanded && active >= 0 ? `${listId}-${active}` : undefined}
        aria-busy={isFetching || undefined}
        placeholder={placeholder}
        className="field"
        value={text}
        autoComplete="off"
        onChange={(event) => {
          setText(event.target.value);
          setOpen(true);
          setActive(-1);
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onKeyDown={onKeyDown}
      />
      <ul
        id={listId}
        role="listbox"
        aria-label="Resultados de la búsqueda"
        hidden={!expanded}
        className="mt-1 max-h-64 animate-enter overflow-y-auto rounded-(--radius-control) border border-slate-200 bg-white py-1 shadow-sm"
      >
        {options.map((item, index) => {
          const disabled = isDisabled(item);
          return (
            <li
              key={keyOf(item)}
              id={`${listId}-${index}`}
              role="option"
              aria-selected={index === active}
              aria-disabled={disabled || undefined}
              // mousedown, not click: the input must not lose the focus first
              onMouseDown={(event) => {
                event.preventDefault();
                pick(item);
              }}
              onMouseEnter={() => setActive(index)}
              className={`px-3 py-2 text-sm ${disabled ? "cursor-not-allowed text-slate-500" : "cursor-pointer text-slate-800"} ${
                index === active && !disabled ? "bg-accent-50" : ""
              }`}
            >
              {renderOption(item, debounced)}
            </li>
          );
        })}
      </ul>
      {nothingFound && <p className="mt-1 text-xs text-slate-600">{emptyText}</p>}
    </div>
  );
}
