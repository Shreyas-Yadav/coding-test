// Recalibration: what happens to a sheet's stored quantities when its scale
// changes.
//
// Geometry does NOT move. `verts_norm` is normalized to the sheet frame and
// is the source of truth; changing the scale changes only what those
// vertices are worth. Counts are untouched -- a count is not a dimension.

import { priceShape } from "./pricing.js";

/**
 * Reprice one sheet's shapes for a new scale, as a unit.
 *
 * @param shapes        every shape on the sheet
 * @param dims          the sheet's logical image size
 * @param feetPerPx     the NEW scale
 * @param conditions    all conditions (for the defaults a shape inherits)
 * @param prevFeetPerPx the scale being replaced, when it is known
 */
export function repriceSheet(shapes, dims, feetPerPx, conditions, prevFeetPerPx = null) {
  const byId = new Map(shapes.map((s) => [s.id, s]));
  const conds = new Map((conditions || []).map((c) => [c.id, c]));

  // Every quantity is re-priced from the geometry. There used to be a "fast
  // path" that multiplied the cached numbers by new/old scale; it was wrong
  // three ways: an area goes with the SQUARE of the scale, a run's vertical
  // legs are real feet that do not scale with the drawing, and re-scaling
  // already-rounded figures drifts (there-and-back did not return the
  // original numbers). `prevFeetPerPx` is kept in the signature for callers
  // and is no longer needed.
  void prevFeetPerPx;

  return shapes.map((shape) => {
    if (shape.measure_role === "count") return shape;

    const cond = conds.get(shape.condition_id);
    const next = { ...shape, computed: priceShape(shape, dims, feetPerPx, cond) };

    // A deduct that was reconciled into a parent carries the parent's frozen
    // pre-cut snapshot, so deleting the deduct can put the parent back. That
    // snapshot holds quantities too, priced at the OLD scale: re-price it from
    // its own geometry, or un-cutting after a rescale restores stale numbers.
    const prevSnap = shape.origin?.parent_prev;
    const parent = prevSnap && byId.get(shape.cuts_shape_id);
    if (prevSnap && parent) {
      const uncut = {
        ...parent,
        verts_norm: prevSnap.verts_norm,
        verts_norm_voids: prevSnap.verts_norm_voids,
      };
      next.origin = {
        ...shape.origin,
        parent_prev: {
          ...prevSnap,
          computed: priceShape(uncut, dims, feetPerPx, conds.get(parent.condition_id)),
        },
      };
    }
    return next;
  });
}

/**
 * The shapes on a sheet that a recalibration would change. Used to warn
 * before a destructive recalibrate and to decide whether the change is worth
 * a journal entry at all.
 */
export function shapesAffectedByRecalibration(shapes, sheetId) {
  return (shapes || []).filter(
    (s) => s.sheet_id === sheetId && s.measure_role !== "count",
  );
}
