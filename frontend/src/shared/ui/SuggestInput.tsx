import { useQuery } from "@tanstack/react-query";
import { useEffect, useId, useState, type InputHTMLAttributes, type KeyboardEvent } from "react";

const DEBOUNCE_MS = 250;

/** Bolds the part of the value that matches what was typed. */
function Highlighted({ value, text }: { value: string; text: string }) {
  const at = value.toLocaleLowerCase("es").indexOf(text.trim().toLocaleLowerCase("es"));
  if (!text.trim() || at < 0) return <>{value}</>;
  const end = at + text.trim().length;
  return (
    <>
      {value.slice(0, at)}
      <strong className="font-semibold text-slate-900">{value.slice(at, end)}</strong>
      {value.slice(end)}
    </>
  );
}

/**
 * Text filter with live suggestions (ARIA combobox): while the user types, the values that exist
 * appear below; arrows move, Enter picks, Esc closes. Picking only fills the field: "Buscar"
 * still applies the filters, so nothing changes by surprise. Rendered with phrasing elements so
 * it can live inside the filter's <label>.
 */
export function SuggestInput({
  value = "",
  onValueChange,
  suggest,
  source,
  minLength = 1,
  className = "field",
  onFocus,
  onBlur,
  ...props
}: Omit<InputHTMLAttributes<HTMLInputElement>, "value" | "onChange"> & {
  value?: string;
  onValueChange: (value: string) => void;
  suggest: (text: string) => Promise<string[]>;
  /** Stable name of what is suggested (query cache key), e.g. "users.name". */
  source: string;
  minLength?: number;
}) {
  const listId = useId();
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [debounced, setDebounced] = useState(value.trim());

  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(value.trim()), DEBOUNCE_MS);
    return () => window.clearTimeout(timer);
  }, [value]);

  const enabled = open && debounced.length >= minLength;
  const { data = [], isFetching } = useQuery({
    queryKey: ["suggestions", source, debounced],
    queryFn: () => suggest(debounced),
    enabled,
    staleTime: 30_000,
  });
  // Hide the list when the only suggestion is exactly what is already written.
  const options = data.filter((option) => option !== value);
  const expanded = enabled && options.length > 0;

  const pick = (option: string) => {
    onValueChange(option);
    setOpen(false);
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
    } else if (event.key === "Enter" && expanded && active >= 0) {
      event.preventDefault(); // choose it; a second Enter submits the filters
      pick(options[active]);
    } else if (event.key === "Escape" && expanded) {
      event.preventDefault();
      setOpen(false);
    }
  };

  return (
    <span className="relative block">
      <input
        {...props}
        role="combobox"
        aria-autocomplete="list"
        aria-expanded={expanded}
        aria-controls={listId}
        aria-activedescendant={expanded && active >= 0 ? `${listId}-${active}` : undefined}
        aria-busy={isFetching || undefined}
        autoComplete="off"
        // With minLength 0 the whole list opens on focus: an arrow says so, like a select.
        className={minLength === 0 ? `${className} pr-9` : className}
        value={value}
        onChange={(event) => {
          onValueChange(event.target.value);
          setOpen(true);
          setActive(-1);
        }}
        onFocus={(event) => {
          setOpen(true);
          onFocus?.(event);
        }}
        onBlur={(event) => {
          setOpen(false);
          onBlur?.(event);
        }}
        onKeyDown={onKeyDown}
      />
      {minLength === 0 && (
        <svg aria-hidden="true" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5"
          className="pointer-events-none absolute top-1/2 right-3 h-4 w-4 -translate-y-1/2 text-slate-500">
          <path d="m4 6 4 4 4-4" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      )}
      <span
        id={listId}
        role="listbox"
        aria-label="Sugerencias"
        hidden={!expanded}
        className="absolute inset-x-0 top-full z-30 mt-1 block max-h-64 animate-enter overflow-y-auto rounded-(--radius-control) border border-slate-200 bg-white py-1 shadow-lg"
      >
        {options.map((option, index) => (
          <span
            key={option}
            id={`${listId}-${index}`}
            role="option"
            aria-selected={index === active}
            // mousedown, not click: the input must not lose the focus first
            onMouseDown={(event) => {
              event.preventDefault();
              pick(option);
            }}
            onMouseEnter={() => setActive(index)}
            className={`block cursor-pointer truncate px-3 py-2 text-sm font-normal text-slate-700 ${
              index === active ? "bg-accent-50 text-accent-800" : ""
            }`}
          >
            <Highlighted value={option} text={value} />
          </span>
        ))}
      </span>
    </span>
  );
}
