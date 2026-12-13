/** Display helpers (Spanish / Colombian formats). */

const pesos = new Intl.NumberFormat("es-CO", { maximumFractionDigits: 0 });

/** "9800000" → "$9.800.000" */
export function formatCOP(value: string | number): string {
  return `$${pesos.format(Number(value))}`;
}

/** A price range, or the given placeholder when there is no estimate. */
export function formatRange(
  min: string | null,
  max: string | null,
  empty = "Precio por confirmar",
): string {
  if (min === null || max === null) return empty;
  return min === max ? formatCOP(min) : `${formatCOP(min)} – ${formatCOP(max)}`;
}

export const dateFormat = new Intl.DateTimeFormat("es-CO", {
  dateStyle: "long",
  timeZone: "America/Bogota",
});

/** "2026-12-07" (a date without time) shown as a local date, not shifted by the time zone. */
export function formatDateOnly(isoDate: string): string {
  const [year, month, day] = isoDate.split("-").map(Number);
  return new Intl.DateTimeFormat("es-CO", { dateStyle: "long" }).format(new Date(year, month - 1, day));
}

/**
 * A file size for people: bytes, KB, MB or GB, whichever reads best ("6 KB", not "0,006 MB").
 * Binary units (1 KB = 1024 bytes), the same the backups API uses for `size_mb`.
 */
export function formatFileSize(megabytes: number): string {
  const bytes = megabytes * 1024 * 1024;
  const number = (value: number, digits: number) => value.toLocaleString("es-CO", { maximumFractionDigits: digits });
  if (bytes < 1024) return `${number(bytes, 0)} B`;
  if (bytes < 1024 ** 2) return `${number(bytes / 1024, 0)} KB`;
  if (bytes < 1024 ** 3) return `${number(bytes / 1024 ** 2, 1)} MB`;
  return `${number(bytes / 1024 ** 3, 2)} GB`;
}

/** "2026-12-07" → "7 dic 2026": the short form for tables, where dates are scanned in a column. */
export function formatDateShort(isoDate: string): string {
  const [year, month, day] = isoDate.split("-").map(Number);
  return new Intl.DateTimeFormat("es-CO", { day: "numeric", month: "short", year: "numeric" })
    .format(new Date(year, month - 1, day))
    .replace(/\./g, "")
    .replace(/ de /g, " ");
}
