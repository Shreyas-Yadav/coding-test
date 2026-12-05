// The agent-facing tool surface.
//
// This is the same engine the canvas drives, exposed as a small set of named
// operations with validated arguments and JSON-serializable results, so an
// assistant can do a takeoff without a browser. Two rules:
//
//   - every operation is total: it either does the whole thing or throws a
//     UserError naming what the caller has to change;
//   - what an operation reports is what the canvas would show. If the two can
//     disagree, the operation is wrong.

import { priceShape, describeShape, measuredWallHeight } from "./pricing.js";
import { repriceSheet } from "./recalibrate.js";
import { rollUpConditions, rollUpBySheet, grandTotals } from "./rollup.js";
import { setWallHeight, clearWallHeight, changeConditionHeight, duplicateShape } from "./editing.js";
import { buildTakeoffDocument, parseTakeoffDocument, healDocument } from "./document.js";
import { scaleFromLabel, scaleFromCalibration, scaleFromRatio, describeScale } from "./scale.js";
import { mintId, isRole } from "./model.js";
import { numOrNull } from "./num.js";
import { heightInputToFeet } from "./units.js";

export class UserError extends Error {}

/**
 * A height as the caller typed it, in the project's display units, to
 * internal feet. 0 is a height; absent, blank, negative or non-numeric is a
 * UserError naming what to change. `Number(null)` is 0, so presence is
 * checked before coercion.
 */
function heightArgToFeet(height, units, what) {
  const n = typeof height === "boolean" ? null : numOrNull(height);
  if (n == null || n < 0) {
    throw new UserError(`Provide ${what} as a non-negative number (0 is allowed).`);
  }
  return heightInputToFeet(n, units);
}

/** An in-memory project the tools operate on. */
export class Session {
  constructor(init = {}) {
    this.projectName = init.projectName || "";
    this.units = init.units === "metric" ? "metric" : "imperial";
    this.sheets = init.sheets || [];
    this.conditions = init.conditions || [];
    this.shapes = init.shapes || [];
  }

  sheet(sheetId) {
    const s = this.sheets.find((x) => x.sheet_id === sheetId);
    if (!s) throw new UserError(`No sheet "${sheetId}".`);
    return s;
  }

  condition(conditionId) {
    const c = this.conditions.find((x) => x.id === conditionId);
    if (!c) throw new UserError(`No condition "${conditionId}".`);
    return c;
  }

  shape(shapeId) {
    const s = this.shapes.find((x) => x.id === shapeId);
    if (!s) throw new UserError(`No measurement "${shapeId}".`);
    return s;
  }

  // -- scale ---------------------------------------------------------------

  /**
   * Set a sheet's scale. Exactly one of `label`, `calibrate` or `ratio`.
   * Existing dimensional quantities on that sheet are repriced.
   */
  set_sheet_scale({ sheet_id, label, calibrate, ratio }) {
    const sheet = this.sheet(sheet_id);
    const given = [label, calibrate, ratio].filter((v) => v !== undefined);
    if (given.length !== 1) {
      throw new UserError("Provide exactly one of: label, calibrate, ratio.");
    }
    const resolved =
      label !== undefined ? scaleFromLabel(label)
      : calibrate !== undefined ? scaleFromCalibration(calibrate)
      : scaleFromRatio(ratio);
    if (!resolved) throw new UserError("Could not read that as a drawing scale.");

    const prev = sheet.feet_per_px;
    if (prev === resolved.feet_per_px) {
      return { sheet_id, feet_per_px: prev, changed: false };
    }
    const onSheet = this.shapes.filter((s) => s.sheet_id === sheet_id);
    if (onSheet.some((s) => s.measure_role !== "count" && s.origin?.reviewed === true)) {
      throw new UserError(
        "This sheet carries human-reviewed measurements. Recalibrate it in the canvas.",
      );
    }
    const repriced = repriceSheet(onSheet, sheet.dims, resolved.feet_per_px, this.conditions, prev);
    const byId = new Map(repriced.map((s) => [s.id, s]));
    this.shapes = this.shapes.map((s) => byId.get(s.id) ?? s);

    sheet.feet_per_px = resolved.feet_per_px;
    sheet.scale_source = resolved.source;
    sheet.scale_confirmed = true;
    return {
      sheet_id,
      feet_per_px: resolved.feet_per_px,
      scale_source: resolved.source,
      standard_label: describeScale(resolved.feet_per_px),
      repriced: repriced.length,
      changed: true,
    };
  }

  // -- measurements --------------------------------------------------------

  commit_measurement({ sheet_id, condition_id, measure_role, verts_norm, label, height_ft }) {
    const sheet = this.sheet(sheet_id);
    const cond = this.condition(condition_id);
    if (!Array.isArray(verts_norm) || verts_norm.length < 1) {
      throw new UserError("verts_norm must carry at least one vertex.");
    }
    if (!isRole(measure_role)) {
      throw new UserError(`Unknown measure_role "${measure_role}".`);
    }
    const isWall = measure_role === "surface_area";
    if (height_ft !== undefined && height_ft !== null && !isWall) {
      throw new UserError("Only a wall (surface_area) measurement carries a height.");
    }
    // `height_ft` is in FEET, as its name says (set_measurement_height takes
    // display units). Omitted or null means "follow the condition".
    let own = null;
    if (isWall && height_ft !== undefined && height_ft !== null) {
      own = typeof height_ft === "boolean" ? null : numOrNull(height_ft);
      if (own == null || own < 0) {
        throw new UserError("height_ft must be a non-negative number of feet (0 is allowed).");
      }
    }
    const shape = {
      id: mintId("shp"),
      sheet_id,
      condition_id,
      measure_role,
      verts_norm,
      ...(label ? { label } : {}),
      ...(isWall
        ? (own != null ? { height_ft: own, height_source: "override" } : { height_source: "condition" })
        : {}),
      origin: { method: "agent_v1", actor: "agent", reviewed: false },
    };
    shape.computed = priceShape(shape, sheet.dims, sheet.feet_per_px, cond);
    this.shapes.push(shape);
    return { id: shape.id, computed: shape.computed };
  }

  /**
   * Set one wall's own height, in the project's display units.
   */
  set_measurement_height({ shape_id, height }) {
    const shape = this.shape(shape_id);
    const sheet = this.sheet(shape.sheet_id);
    const cond = this.condition(shape.condition_id);
    if (shape.measure_role !== "surface_area") {
      throw new UserError(`Measurement "${shape_id}" is not a wall; only a wall carries a height.`);
    }
    const feet = heightArgToFeet(height, this.units, "a wall height");
    const next = setWallHeight(shape, feet, sheet, cond);
    this.shapes = this.shapes.map((s) => (s.id === shape_id ? next : s));
    return { id: shape_id, computed: next.computed };
  }

  /** Put a wall back on its condition's height. */
  clear_measurement_height({ shape_id }) {
    const shape = this.shape(shape_id);
    const sheet = this.sheet(shape.sheet_id);
    const cond = this.condition(shape.condition_id);
    if (shape.measure_role !== "surface_area") {
      throw new UserError(`Measurement "${shape_id}" is not a wall; only a wall carries a height.`);
    }
    const next = clearWallHeight(shape, sheet, cond);
    this.shapes = this.shapes.map((s) => (s.id === shape_id ? next : s));
    return { id: shape_id, computed: next.computed };
  }

  set_condition_height({ condition_id, height }) {
    this.condition(condition_id);
    const feet = heightArgToFeet(height, this.units, "a condition height");
    const res = changeConditionHeight(this.conditions, this.shapes, condition_id, feet, this.sheets);
    this.conditions = res.conditions;
    this.shapes = res.shapes;
    return { condition_id, height_ft: feet };
  }

  duplicate_measurement({ shape_id }) {
    const shape = this.shape(shape_id);
    const sheet = this.sheet(shape.sheet_id);
    const made = duplicateShape(shape, sheet, this.conditions);
    this.shapes.push(...made);
    return { ids: made.map((s) => s.id) };
  }

  /** Everything the canvas would show about the measurements on a sheet. */
  list_measurements({ sheet_id } = {}) {
    const condById = new Map(this.conditions.map((c) => [c.id, c]));
    return this.shapes
      .filter((s) => (sheet_id ? s.sheet_id === sheet_id : true))
      .map((s) => {
        const cond = condById.get(s.condition_id);
        return {
          id: s.id,
          sheet_id: s.sheet_id,
          finish_tag: cond?.finish_tag,
          measure_role: s.measure_role,
          label: s.label,
          computed: s.computed,
          // the height the wall's stored area was priced at, and whether it
          // is the wall's own or its condition's
          ...(s.measure_role === "surface_area"
            ? (({ height_ft, source }) => ({ height_ft, height_source: source }))(
                measuredWallHeight(s, cond))
            : {}),
          describe: describeShape(s, cond),
        };
      });
  }

  // -- reporting -----------------------------------------------------------

  report() {
    const rows = rollUpConditions(this.conditions, this.shapes);
    return {
      project_name: this.projectName,
      units: this.units,
      conditions: rows,
      by_sheet: rollUpBySheet(this.conditions, this.shapes),
      totals: grandTotals(rows),
    };
  }

  // -- persistence ---------------------------------------------------------

  save() {
    return buildTakeoffDocument({
      projectName: this.projectName,
      units: this.units === "metric" ? "metric" : undefined,
      sheets: this.sheets,
      conditions: this.conditions,
      shapes: this.shapes,
    });
  }

  static load(raw) {
    const { doc, notes } = parseTakeoffDocument(raw);
    const { shapes, healed } = healDocument(doc);
    const session = new Session({
      projectName: doc.project_name,
      units: doc.units,
      sheets: doc.sheets,
      conditions: doc.conditions,
      shapes,
    });
    return { session, notes, healed };
  }
}
