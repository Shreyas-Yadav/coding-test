// Leaf numeric helpers -- import nothing, so anything may import from here
// without creating a cycle.

export const round2 = (n) => Math.round((n + Number.EPSILON) * 100) / 100;

/** Guarded display formatter: a missing/non-numeric value renders "0". */
export const num = (v, d = 1) =>
  (Number(v) || 0).toLocaleString("en-US", { maximumFractionDigits: d });

/** True for a value that is a real, finite number (0 included). */
export const isFiniteNum = (v) => typeof v === "number" && Number.isFinite(v);

/**
 * Coerce a stored field to a number, or `null` when the field is ABSENT or
 * not a number. Only a finite number, or a string that spells one, counts:
 * `null`, `undefined`, a blank string, a boolean, an array or an object is
 * `null`. (`Number(" ")`, `Number([])` and `Number(false)` are all 0 -- a
 * blank must never quietly become a measured zero.)
 */
export function numOrNull(v) {
  if (typeof v === "number") return Number.isFinite(v) ? v : null;
  if (typeof v !== "string" || v.trim() === "") return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}
