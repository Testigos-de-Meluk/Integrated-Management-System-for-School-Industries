import { useCallback, useState, type Dispatch, type SetStateAction } from "react";

/**
 * Filters and page of a list that survive going to a detail and coming back (Nielsen #3 and #7:
 * the user does not have to search again). Kept only in this tab's memory: a reload starts clean,
 * nothing is written to the browser's storage, and everything is forgotten when the session ends,
 * so the next person on a shared PC never sees the previous one's searches.
 */
const remembered = new Map<string, unknown>();

export function forgetRememberedState() {
  remembered.clear();
}

export function useRememberedState<T>(key: string, initial: T | (() => T)): [T, Dispatch<SetStateAction<T>>] {
  const [value, setValue] = useState<T>(() => {
    if (remembered.has(key)) return remembered.get(key) as T;
    return typeof initial === "function" ? (initial as () => T)() : initial;
  });
  const set = useCallback<Dispatch<SetStateAction<T>>>(
    (next) => {
      setValue((previous) => {
        const resolved = typeof next === "function" ? (next as (old: T) => T)(previous) : next;
        remembered.set(key, resolved);
        return resolved;
      });
    },
    [key],
  );
  return [value, set];
}
