// The ONE role-aware measurement pricer. Anything that needs the numbers a
// shape contributes -- the canvas readout, the report roll-up, the load-time
// heal, the agent API -- comes through here, so no two surfaces can disagree
// about what a shape measures.
//
// `dims` is the sheet's logical image size (the frame `verts_norm` normalizes
// against). `feetPerPx` is that sheet's scale at the SAME baseline. `cond` is
// the shape's condition record, which carries the defaults a shape may not
// state for itself.

import { ringMetrics, runLength, ringWithVoidsMetrics, toPixels } from "./geometry.js";
import { numOrNull } from "./num.js";

/**
 * The vertical legs a linear run carries: rise and drop, in feet.
 *
 * The condition's `rise_ft` / `drop_ft` are the DEFAULTS for its runs and
 * re-flow them live. A run that carries its own value overrides that field
 * outright, even to 0 -- a run with no drop is a stated fact, not a missing
 * one. Each field resolves on its own, so a run can keep the condition's rise
 * and override only its drop. Negative or non-numeric values read as 0.
 */
export function linearVerticalFt(shape, cond) {
  // a DERIVED run (a base minted from a room's perimeter, a transition where
  // two finishes meet) is a floor-level line by construction -- it never
  // takes a leg, whatever its condition's defaults say
  if (shape?.origin?.derived) return { rise: 0, drop: 0 };
  const pick = (own, dflt) => {
    const v = own != null && own !== "" ? Number(own) : Number(dflt);
    return Number.isFinite(v) && v > 0 ? v : 0;
  };
  return {
    rise: pick(shape?.rise_ft, cond?.rise_ft),
    drop: pick(shape?.drop_ft, cond?.drop_ft),
  };
}

/**
 * Where a wall's height comes from: "override" (the wall states its own) or
 * "condition" (it follows its condition, live).
 *
 * An explicit `height_source` is authoritative. A record written by an older
 * build carries no `height_source`; that build priced a wall at
 * `height_ft || condition`, so a POSITIVE `height_ft` already won over the
 * condition and 0 / absent already fell back to it. Reading the old record
 * the same way keeps both its cached numbers and its behaviour.
 *
 * An "override" with no usable `height_ft` states nothing, so it follows the
 * condition rather than inventing a height.
 */
export function wallHeightSource(shape) {
  const own = numOrNull(shape?.height_ft);
  if (shape?.height_source === "override") return own != null && own >= 0 ? "override" : "condition";
  if (shape?.height_source === "condition") return "condition";
  return own != null && own > 0 ? "override" : "condition";
}

/**
 * The height a wall is priced at NOW, and where it comes from. The one
 * resolver: the pricer and every report go through it, so no two surfaces can
 * disagree about which height applies. A stated 0 is a stated height.
 *
 * @returns {{ height_ft: number, source: "override" | "condition" }}
 */
export function resolveWallHeight(shape, cond) {
  const source = wallHeightSource(shape);
  if (source === "override") return { height_ft: numOrNull(shape.height_ft), source };
  const c = numOrNull(cond?.height_ft);
  return { height_ft: c != null && c > 0 ? c : 0, source };
}

/** The height, in feet, that a wall (surface_area) measurement is priced at. */
export function wallHeightFt(shape, cond) {
  return resolveWallHeight(shape, cond).height_ft;
}

/**
 * The height a wall's STORED quantities were priced at -- what a report must
 * quote beside the stored area.
 *
 * Normally that is `resolveWallHeight`: every edit that changes a wall's
 * height re-prices it. A file can still carry an area priced at another
 * height (an older build, or a condition height edited outside the engine);
 * the area must not move on load, so the report quotes the height that area
 * implies instead of a height it was not computed from. The tolerance covers
 * the two-decimal rounding of both stored figures.
 *
 * @returns {{ height_ft: number, source: "override" | "condition", stale?: true }}
 */
export function measuredWallHeight(shape, cond) {
  const r = resolveWallHeight(shape, cond);
  const c = shape?.computed || {};
  const area = numOrNull(c.area_sf);
  const lf = numOrNull(c.perimeter_lf);
  if (area == null || lf == null || lf <= 0) return r;
  if (Math.abs(area - lf * r.height_ft) <= 0.01 * (1 + r.height_ft)) return r;
  return { height_ft: +(area / lf).toFixed(2), source: r.source, stale: true };
}

/** True when a sheet scale can price a dimension. */
const hasScale = (feetPerPx) => {
  const u = Number(feetPerPx);
  return feetPerPx != null && Number.isFinite(u) && u > 0;
};

/**
 * Price one shape against one sheet's scale.
 *
 * @returns {{ area_sf?: number, perimeter_lf?: number, count?: number,
 *             plan_lf?: number, vertical_lf?: number }}
 */
export function priceShape(shape, dims, feetPerPx, cond) {
  if (shape.measure_role === "count") return { count: 1 };

  // A sheet with no scale has not measured anything yet. Writing 0 here would
  // be a fabricated measurement: it would read as "measured, and zero", and
  // nothing would ever re-price it. Absent quantities are what the load-time
  // heal and the first set-scale look for.
  if (!hasScale(feetPerPx)) return {};

  const pts = toPixels(shape.verts_norm, dims);
  const u = Number(feetPerPx);

  if (shape.measure_role === "surface_area") {
    const h = wallHeightFt(shape, cond);
    const LF = runLength(pts) * u;
    return { area_sf: +(LF * h).toFixed(2), perimeter_lf: +LF.toFixed(2) };
  }

  if (shape.measure_role === "linear") {
    // A run's length is what the material actually travels: the plan (2D)
    // trace PLUS its vertical legs (a home run drops 8 ft to the panel, rises
    // 2 ft to a box). `perimeter_lf` stays the TOTAL so every summer, report
    // and export keeps reading one number; `plan_lf` and `vertical_lf` ride
    // beside it only when a vertical exists, so a flat run's record is
    // byte-for-byte what it always was.
    const plan = runLength(pts) * u;
    const { rise, drop } = linearVerticalFt(shape, cond);
    const vert = rise + drop;
    const LF = plan + vert;
    const tIn = Number(cond?.thickness_in) || 0;
    return {
      perimeter_lf: +LF.toFixed(2),
      area_sf: tIn > 0 ? +((LF * tIn) / 12).toFixed(2) : 0,
      ...(vert > 0 ? { plan_lf: +plan.toFixed(2), vertical_lf: +vert.toFixed(2) } : {}),
    };
  }

  // floor_area / deduct. A shape carrying `verts_norm_voids` (a reconciled
  // Cut Out) nets its void(s) out of area and adds their boundary into
  // perimeter, so a later rescale or drag still prices the ACTUAL clipped
  // geometry rather than silently reverting to the un-voided outer ring.
  const voidsPx = (shape.verts_norm_voids || []).map((ring) => toPixels(ring, dims));
  const met = voidsPx.length ? ringWithVoidsMetrics(pts, voidsPx) : ringMetrics(pts);
  return {
    area_sf: +(met.area * u * u).toFixed(2),
    perimeter_lf: +(met.perim * u).toFixed(2),
  };
}

/**
 * True when the shape is missing the number its role feeds the summers, and
 * carries enough vertices to price honestly (a malformed ring stays unpriced
 * rather than guessed).
 */
export function needsMetrics(shape) {
  const c = shape.computed || {};
  const n = shape.verts_norm?.length || 0;
  switch (shape.measure_role) {
    case "count":
      return c.count == null;
    case "floor_area":
    case "deduct":
      return c.area_sf == null && n >= 3;
    case "surface_area":
      if (n < 2) return false;
      if (c.area_sf == null) return true;
      // A wall stated at zero height measures 0 SF: a value, not a gap, and
      // re-pricing it would quietly substitute the condition's height. But a
      // record with no `height_source` was written by an older build, which
      // re-priced EVERY 0 SF wall on load -- its operator never saw that 0.
      // Keep doing that for those records only, so they open showing the
      // numbers they always showed.
      return shape.height_source === undefined && Number(c.area_sf) === 0;
    case "linear":
      return c.perimeter_lf == null && n >= 2;
    default:
      return false;
  }
}

/**
 * A one-line human description of what a shape measures -- the canvas readout
 * and the agent API's `describe` both render from this, so the two can never
 * quote different numbers.
 */
export function describeShape(shape, cond, fmt = {}) {
  const tag = cond?.finish_tag || "(untagged)";
  const c = shape.computed || {};
  const n2 = fmt.n2 || ((v) => (Number(v) || 0).toFixed(2));
  const area = n2(c.area_sf || 0);
  const lf = n2(c.perimeter_lf || 0);
  // a dimensional shape with no stored quantity has not been measured (no
  // sheet scale yet, or too few vertices to price); quoting "0.00 SF" would
  // present a gap as a value
  if (shape.measure_role !== "count" && c.area_sf == null && c.perimeter_lf == null) {
    return `${tag} - not measured yet`;
  }
  switch (shape.measure_role) {
    case "count":
      return `${tag} - ${c.count || 1} EA`;
    case "deduct":
      return `${tag} - -${area} SF deduct`;
    case "surface_area": {
      // quote the height the stored area was computed at, and say when it is
      // the wall's own rather than its condition's
      const { height_ft: h, source } = measuredWallHeight(shape, cond);
      const own = source === "override" ? " - own height" : "";
      return `${tag} - ${area} SF wall (${lf} LF x ${n2(h)} ft)${own}`;
    }
    case "linear":
      return `${tag} - ${lf} LF${Number(c.area_sf) > 0 ? ` - ${area} SF border` : ""}`;
    default:
      return `${tag} - ${area} SF`;
  }
}
