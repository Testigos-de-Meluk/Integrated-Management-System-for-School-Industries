import { api, type Paginated } from "./http";

export const MAX_SUGGESTIONS = 8;

/**
 * Suggestions for a text filter, taken from the same list endpoint that the filter queries: the
 * values of one field (or several) in the first results that match what was typed. Nothing new
 * on the server; the user's permissions apply as for the list itself.
 */
export function listSuggestions<T>(
  path: string,
  param: string,
  pick: (row: T) => string | string[],
  extra: Record<string, string> = {},
) {
  return async (text: string): Promise<string[]> => {
    const page = await api.get<Paginated<T>>(path, { ...extra, [param]: text, page: 1, page_size: 20 });
    const wanted = text.trim().toLocaleLowerCase("es");
    const seen = new Set<string>();
    const values: string[] = [];
    for (const row of page.results) {
      for (const value of ([] as string[]).concat(pick(row))) {
        const clean = value?.trim();
        const key = clean?.toLocaleLowerCase("es");
        // Only values that contain what was typed (a row can match through another field).
        if (!clean || !key || seen.has(key) || !key.includes(wanted)) continue;
        seen.add(key);
        values.push(clean);
      }
      if (values.length >= MAX_SUGGESTIONS) break;
    }
    return values.slice(0, MAX_SUGGESTIONS);
  };
}
