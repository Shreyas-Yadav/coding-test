// The per-wall height contract (TASK_SPECIFICATION, Assessment A).
//
// A wall is in exactly one of three states, and every surface must keep them
// apart:
//   - follows its condition        (no height of its own)
//   - states its own height h > 0
//   - states its own height of 0   (zero wall area, length still counts)
//
// These tests state what the feature is FOR. Each one names, in its title,
// the rule it pins down.

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import {
  priceShape, describeShape, setWallHeight, clearWallHeight, changeConditionHeight,
  copyShape, pasteShapes, duplicateShape, reassignCondition, repriceSheet,
  measurementBreakdown, wallScheduleToCsv, buildTakeoffDocument, parseTakeoffDocument,
  healDocument, toJson, fromJson, rollUpConditions, Session, UserError,
} from "../src/index.js";

const here = dirname(fileURLToPath(import.meta.url));
const demo = () => JSON.parse(readFileSync(join(here, "../fixtures/demo-project.json"), "utf8"));

// 1000 px sheet at 0.1 ft/px: a trace from x=0.1 to x=0.4 is 300 px = 30 ft.
const sheetA = { sheet_id: "A101", dims: { w: 1000, h: 1000 }, feet_per_px: 0.1 };
const sheetB = { sheet_id: "A102", dims: { w: 1000, h: 1000 }, feet_per_px: 0.2 };
const cWall = { id: "c-wall", finish_tag: "P-2", height_ft: 9 };
const cTall = { id: "c-tall", finish_tag: "P-9", height_ft: 14 };
const conditions = [cWall, cTall];

const wall = (over = {}) => {
  const s = {
    id: "w", sheet_id: "A101", condition_id: "c-wall", measure_role: "surface_area",
    verts_norm: [[0.1, 0.1], [0.4, 0.1]], ...over,
  };
  return { ...s, computed: priceShape(s, sheetA.dims, sheetA.feet_per_px, cWall) };
};

const close = (a, b, msg) => assert.ok(Math.abs(a - b) < 0.011, `${msg}: ${a} vs ${b}`);

// ---------------------------------------------------------------------------
// pricing
// ---------------------------------------------------------------------------

test("a stated height of zero is zero wall area, and the length still counts", () => {
  const z = setWallHeight(wall(), 0, sheetA, cWall);
  assert.equal(z.computed.area_sf, 0);
  assert.equal(z.computed.perimeter_lf, 30);
});

test("a wall with no height of its own follows its condition's height live", () => {
  const res = changeConditionHeight(conditions, [wall()], "c-wall", 12, [sheetA]);
  assert.equal(res.shapes[0].computed.area_sf, 360);
});

test("changing the condition's height does not touch a wall that states its own", () => {
  const own = setWallHeight(wall({ id: "own" }), 4, sheetA, cWall);
  const zero = setWallHeight(wall({ id: "zero" }), 0, sheetA, cWall);
  const res = changeConditionHeight(conditions, [own, zero], "c-wall", 12, [sheetA]);
  assert.equal(res.shapes[0].computed.area_sf, 120);
  assert.equal(res.shapes[1].computed.area_sf, 0, "a stated zero must not fall back");
});

test("clearing a wall's height puts it back on its condition, live", () => {
  const cleared = clearWallHeight(setWallHeight(wall(), 4, sheetA, cWall), sheetA, cWall);
  assert.equal(cleared.computed.area_sf, 270);
  const res = changeConditionHeight(conditions, [cleared], "c-wall", 10, [sheetA]);
  assert.equal(res.shapes[0].computed.area_sf, 300);
});

test("clearing a zero-height wall is not the same as leaving it at zero", () => {
  const zero = setWallHeight(wall(), 0, sheetA, cWall);
  const cleared = clearWallHeight(zero, sheetA, cWall);
  assert.equal(zero.computed.area_sf, 0);
  assert.equal(cleared.computed.area_sf, 270);
});

// ---------------------------------------------------------------------------
// save / load
// ---------------------------------------------------------------------------

const sessionWith = (shapes) => new Session({
  projectName: "t",
  sheets: [structuredClone(sheetA), structuredClone(sheetB)],
  conditions: structuredClone(conditions),
  shapes,
});

test("'no height of its own' and 'a height of zero' stay different after save and reopen", () => {
  const zero = setWallHeight(wall({ id: "zero" }), 0, sheetA, cWall);
  const cleared = clearWallHeight(
    setWallHeight(wall({ id: "cleared" }), 5, sheetA, cWall), sheetA, cWall);
  const { session } = Session.load(JSON.parse(toJson(sessionWith([zero, cleared]).save())));
  assert.equal(session.shape("zero").computed.area_sf, 0);
  assert.equal(session.shape("cleared").computed.area_sf, 270);
  // and they still BEHAVE differently after reopening
  session.set_condition_height({ condition_id: "c-wall", height: 10 });
  assert.equal(session.shape("zero").computed.area_sf, 0);
  assert.equal(session.shape("cleared").computed.area_sf, 300);
});

test("a saved zero-height wall is not re-priced when the project is opened", () => {
  const zero = setWallHeight(wall({ id: "zero" }), 0, sheetA, cWall);
  const { session, healed } = Session.load(sessionWith([zero]).save());
  assert.equal(healed, 0);
  assert.equal(session.shape("zero").computed.area_sf, 0);
});

test("save then load gives the same numbers for every wall state", () => {
  const shapes = [
    wall({ id: "follows" }),
    setWallHeight(wall({ id: "own" }), 4.5, sheetA, cWall),
    setWallHeight(wall({ id: "zero" }), 0, sheetA, cWall),
    clearWallHeight(setWallHeight(wall({ id: "cleared" }), 4, sheetA, cWall), sheetA, cWall),
  ];
  const s = sessionWith(shapes);
  const before = s.report();
  const { session: again } = Session.load(JSON.parse(toJson(s.save())));
  assert.deepEqual(again.report(), before);
  for (const id of ["follows", "own", "zero", "cleared"]) {
    assert.deepEqual(again.shape(id).computed, s.shape(id).computed, id);
  }
});

// ---------------------------------------------------------------------------
// projects saved by an older build
// ---------------------------------------------------------------------------
// The build before this feature priced a wall at `height_ft || condition`.
// An older record carries no `height_source`. Whatever it is read as, the
// quantities it carried must not move on load.

const legacyDoc = (wallOver, condHeight = 9) => {
  const raw = demo();
  raw.conditions.find((c) => c.id === "c-wall").height_ft = condHeight;
  Object.assign(raw.shapes.find((s) => s.id === "shp-wall-a"), wallOver);
  return raw;
};

test("an older project loads with exactly the numbers it was saved with", () => {
  const raw = demo();
  const before = rollUpConditions(raw.conditions, raw.shapes);
  const { session } = Session.load(raw);
  assert.deepEqual(session.report().conditions, before);
});

test("an older wall that carried its own positive height keeps it when the condition changes", () => {
  // old build: 40.8 LF x 12 ft = 489.6, height_ft 12, no height_source
  const raw = legacyDoc({ height_ft: 12, computed: { area_sf: 489.6, perimeter_lf: 40.8 } });
  const { session } = Session.load(raw);
  assert.equal(session.shape("shp-wall-a").computed.area_sf, 489.6);
  session.set_condition_height({ condition_id: "c-wall", height: 10 });
  assert.equal(session.shape("shp-wall-a").computed.area_sf, 489.6);
  assert.equal(session.shape("shp-wall-b").computed.area_sf, 308, "a following wall re-flows");
});

test("an older wall carrying height 0 was priced at its condition, and still follows it", () => {
  const raw = legacyDoc({ height_ft: 0 }); // cached at 40.8 x 9 = 367.2
  const { session, healed } = Session.load(raw);
  assert.equal(healed, 0);
  assert.equal(session.shape("shp-wall-a").computed.area_sf, 367.2);
  session.set_condition_height({ condition_id: "c-wall", height: 10 });
  assert.equal(session.shape("shp-wall-a").computed.area_sf, 408);
});

test("an older file whose stored wall area disagrees with its condition loads unchanged and reports consistently", () => {
  // cached at 9 ft, condition later saved at 10 ft without a re-price
  const { session } = Session.load(legacyDoc({}, 10));
  const w = session.shape("shp-wall-a");
  assert.equal(w.computed.area_sf, 367.2);
  const row = session.list_measurements({ sheet_id: "A101" }).find((r) => r.id === "shp-wall-a");
  close(row.height_ft * row.computed.perimeter_lf, row.computed.area_sf, "list height x length = area");
  const m = /\(([\d.]+) LF x ([\d.]+) ft\)/.exec(row.describe);
  close(Number(m[1]) * Number(m[2]), w.computed.area_sf, "describe height x length = area");
});

test("an older wall stored at 0 SF loads at the number the older build showed for it", () => {
  // The older build re-priced every 0 SF wall on load, so an operator never
  // saw that 0: they saw the wall at its condition's height. A record from
  // that build must open showing the same.
  for (const computed of [{ area_sf: 0, perimeter_lf: 40.8 }, { area_sf: 0, perimeter_lf: 0 }]) {
    const { session } = Session.load(legacyDoc({ computed }));
    assert.equal(session.shape("shp-wall-a").computed.area_sf, 367.2, JSON.stringify(computed));
  }
});

test("an unknown height_source on load does not drop the wall or move its numbers", () => {
  const raw = legacyDoc({ height_source: "Override" });
  const { doc, notes } = parseTakeoffDocument(raw);
  const w = doc.shapes.find((s) => s.id === "shp-wall-a");
  assert.ok(w, "the measurement survives");
  assert.equal(w.computed.area_sf, 367.2);
  assert.ok(notes.length >= 1, "and the operator is told");
});

// ---------------------------------------------------------------------------
// copy, duplicate, paste, reassign, recalibrate
// ---------------------------------------------------------------------------

test("a stated height, including zero, travels with a duplicate", () => {
  const own = setWallHeight(wall(), 4, sheetA, cWall);
  const zero = setWallHeight(wall(), 0, sheetA, cWall);
  assert.equal(duplicateShape(own, sheetA, conditions)[0].computed.area_sf, 120);
  assert.equal(duplicateShape(zero, sheetA, conditions)[0].computed.area_sf, 0);
});

test("a duplicated wall stays in its state: an override does not follow the condition, a follower does", () => {
  const [ownCopy] = duplicateShape(setWallHeight(wall(), 4, sheetA, cWall), sheetA, conditions);
  const [followCopy] = duplicateShape(wall(), sheetA, conditions);
  const res = changeConditionHeight(conditions, [ownCopy, followCopy], "c-wall", 12, [sheetA]);
  assert.equal(res.shapes[0].computed.area_sf, 120);
  assert.equal(res.shapes[1].computed.area_sf, 360);
});

test("pasting onto a sheet at another scale re-measures the length but keeps the stated height", () => {
  const own = setWallHeight(wall(), 4, sheetA, cWall);
  const zero = setWallHeight(wall(), 0, sheetA, cWall);
  const [a, b] = pasteShapes([copyShape(own), copyShape(zero)], sheetB, conditions);
  assert.equal(a.computed.perimeter_lf, 60);
  assert.equal(a.computed.area_sf, 240);
  assert.equal(b.computed.perimeter_lf, 60);
  assert.equal(b.computed.area_sf, 0);
});

test("a duplicate near the sheet edge keeps its length", () => {
  const edge = wall({ verts_norm: [[0.5, 0.5], [0.99, 0.5]] });
  const [copy] = duplicateShape(edge, sheetA, conditions);
  assert.equal(copy.computed.perimeter_lf, edge.computed.perimeter_lf);
});

test("moving a wall to another condition keeps a stated height and re-points a following one", () => {
  const own = reassignCondition(setWallHeight(wall(), 0, sheetA, cWall), "c-tall", sheetA, conditions);
  const follows = reassignCondition(wall(), "c-tall", sheetA, conditions);
  assert.equal(own.computed.area_sf, 0);
  assert.equal(follows.computed.area_sf, 30 * 14);
});

test("recalibrating re-measures the length and leaves a stated height alone", () => {
  const own = setWallHeight(wall({ id: "own" }), 4, sheetA, cWall);
  const zero = setWallHeight(wall({ id: "zero" }), 0, sheetA, cWall);
  const [a, b] = repriceSheet([own, zero], sheetA.dims, 0.2, conditions, 0.1);
  assert.equal(a.computed.perimeter_lf, 60);
  assert.equal(a.computed.area_sf, 240);
  assert.equal(b.computed.perimeter_lf, 60);
  assert.equal(b.computed.area_sf, 0);
});

// ---------------------------------------------------------------------------
// every report quotes the height the wall was measured at, and its source
// ---------------------------------------------------------------------------

const states = () => ({
  follows: wall({ id: "follows" }),
  own: setWallHeight(wall({ id: "own" }), 4, sheetA, cWall),
  zero: setWallHeight(wall({ id: "zero" }), 0, sheetA, cWall),
  cleared: clearWallHeight(setWallHeight(wall({ id: "cleared" }), 4, sheetA, cWall), sheetA, cWall),
});
const expectH = { follows: [9, "condition"], own: [4, "override"], zero: [0, "override"], cleared: [9, "condition"] };

test("the readout quotes the height the area was computed at", () => {
  for (const [k, s] of Object.entries(states())) {
    assert.match(describeShape(s, cWall), new RegExp(`x ${expectH[k][0].toFixed(2)} ft`), k);
  }
});

test("the line-by-line breakdown quotes the measured height and where it came from", () => {
  const rows = measurementBreakdown(Object.values(states()), "c-wall", cWall);
  for (const r of rows) {
    assert.equal(r.h, expectH[r.id][0], r.id);
    assert.equal(r.source, expectH[r.id][1], r.id);
    close(r.h * r.lf, r.sf, r.id);
  }
});

test("the CSV wall schedule quotes the measured height and appends where it came from", () => {
  const csv = wallScheduleToCsv(Object.values(states()), conditions).split("\n");
  const header = csv[0].split(",");
  assert.deepEqual(header.slice(0, 6), ["Sheet", "Finish", "Label", "Length LF", "Height ft", "Wall SF"],
    "existing columns keep their names and order");
  assert.equal(header[6], "Height Source");
  const ids = Object.keys(states());
  csv.slice(1).forEach((line, i) => {
    const cells = line.split(",");
    assert.equal(Number(cells[4]), expectH[ids[i]][0], ids[i]);
    assert.equal(cells[6], expectH[ids[i]][1], ids[i]);
  });
});

test("the CSV wall schedule converts the measured height for a metric project", () => {
  const csv = wallScheduleToCsv([states().own], conditions, { units: "metric" }).split("\n");
  close(Number(csv[1].split(",")[4]), 4 * 0.3048, "4 ft in metres");
});

test("the agent's measurement list quotes the measured height and its source", () => {
  const s = sessionWith(Object.values(states()));
  for (const row of s.list_measurements()) {
    assert.equal(row.height_ft, expectH[row.id][0], row.id);
    assert.equal(row.height_source, expectH[row.id][1], row.id);
  }
});

// ---------------------------------------------------------------------------
// the agent tool surface
// ---------------------------------------------------------------------------

test("the agent can set a wall's height to zero", () => {
  const s = sessionWith([wall()]);
  const res = s.set_measurement_height({ shape_id: "w", height: 0 });
  assert.equal(res.computed.area_sf, 0);
  assert.equal(s.shape("w").computed.perimeter_lf, 30);
});

test("the agent's wall height is in the project's display units", () => {
  const s = sessionWith([wall()]);
  s.units = "metric";
  s.set_measurement_height({ shape_id: "w", height: 1.2192 }); // 4 ft
  close(s.shape("w").computed.area_sf, 120, "1.2192 m x 30 ft");
});

test("the agent's height tools refuse what is not a wall height, with a UserError", () => {
  const floor = { id: "f", sheet_id: "A101", condition_id: "c-wall", measure_role: "floor_area",
    verts_norm: [[0, 0], [0.1, 0], [0.1, 0.1]], computed: { area_sf: 50, perimeter_lf: 34.14 } };
  const s = sessionWith([wall(), floor]);
  for (const bad of [undefined, null, "", -1, "tall", NaN]) {
    assert.throws(() => s.set_measurement_height({ shape_id: "w", height: bad }), UserError, String(bad));
  }
  assert.throws(() => s.set_measurement_height({ shape_id: "f", height: 4 }), UserError);
  assert.throws(() => s.clear_measurement_height({ shape_id: "f" }), UserError);
  assert.throws(() => s.set_condition_height({ condition_id: "c-wall", height: undefined }), UserError);
  assert.throws(() => s.set_condition_height({ condition_id: "c-wall", height: -2 }), UserError);
});

test("the agent can commit a wall with a stated height of zero", () => {
  const s = sessionWith([]);
  const res = s.commit_measurement({
    sheet_id: "A101", condition_id: "c-wall", measure_role: "surface_area",
    verts_norm: [[0.1, 0.1], [0.4, 0.1]], height_ft: 0,
  });
  assert.equal(res.computed.area_sf, 0);
  assert.equal(res.computed.perimeter_lf, 30);
  s.set_condition_height({ condition_id: "c-wall", height: 12 });
  assert.equal(s.shape(res.id).computed.area_sf, 0);
});

// ---------------------------------------------------------------------------
// "not measured yet" is not "measured zero"
// ---------------------------------------------------------------------------

test("a measurement on a sheet with no scale has no quantity yet, and is priced once the scale exists", () => {
  const unscaled = { ...sheetA, feet_per_px: null };
  const s = {
    id: "u", sheet_id: "A101", condition_id: "c-wall", measure_role: "surface_area",
    verts_norm: [[0.1, 0.1], [0.4, 0.1]],
  };
  const priced = { ...s, computed: priceShape(s, unscaled.dims, unscaled.feet_per_px, cWall) };
  assert.equal(priced.computed.area_sf, undefined, "not a fabricated 0");
  // the same project, later saved with the sheet scaled
  const doc = parseTakeoffDocument(buildTakeoffDocument({
    sheets: [sheetA], conditions, shapes: [priced],
  })).doc;
  const { shapes, healed } = healDocument(doc);
  assert.equal(healed, 1);
  assert.equal(shapes[0].computed.area_sf, 270);
});

test("the readout does not quote 0 SF for a measurement that has no quantity yet", () => {
  const s = { measure_role: "floor_area", verts_norm: [[0, 0], [0.1, 0], [0.1, 0.1]], computed: {} };
  assert.doesNotMatch(describeShape(s, cWall), /0\.00 SF/);
  assert.match(describeShape(s, cWall), /not measured/);
});

test("a clipboard entry that states a height without a source is read like an older record", () => {
  const entry = { ...copyShape(wall()), height_ft: 4 };
  delete entry.height_source;
  const [made] = pasteShapes([entry], sheetA, conditions);
  assert.equal(made.computed.area_sf, 120);
});

test("JSON text keeps the wall state", () => {
  const zero = setWallHeight(wall({ id: "zero" }), 0, sheetA, cWall);
  const { doc } = fromJson(toJson(buildTakeoffDocument({ sheets: [sheetA], conditions, shapes: [zero] })));
  assert.equal(doc.shapes[0].height_source, "override");
  assert.equal(doc.shapes[0].height_ft, 0);
});

// ---------------------------------------------------------------------------
// review follow-ups
// ---------------------------------------------------------------------------

test("a blank or non-numeric height is refused, never read as zero", () => {
  const s = sessionWith([wall()]);
  for (const bad of [" ", "\t", [], [5], true, {}]) {
    assert.throws(() => s.set_measurement_height({ shape_id: "w", height: bad }), UserError, JSON.stringify(bad));
    assert.throws(() => s.set_condition_height({ condition_id: "c-wall", height: bad }), UserError, JSON.stringify(bad));
    assert.throws(() => s.commit_measurement({
      sheet_id: "A101", condition_id: "c-wall", measure_role: "surface_area",
      verts_norm: [[0.1, 0.1], [0.4, 0.1]], height_ft: bad,
    }), UserError, JSON.stringify(bad));
  }
  assert.equal(s.shape("w").computed.area_sf, 270, "nothing was changed");
  assert.throws(() => setWallHeight(wall(), " ", sheetA, cWall));
});

test("a zero-area wall with a mis-spelled height_source keeps its zero on load", () => {
  const raw = legacyDoc({ height_source: "Override", height_ft: 0,
    computed: { area_sf: 0, perimeter_lf: 40.8 } });
  const { session, healed } = Session.load(raw);
  assert.equal(healed, 0);
  assert.equal(session.shape("shp-wall-a").computed.area_sf, 0);
});

test("a duplicate of a shape too wide to nudge by the full offset still moves, rigidly", () => {
  const wide = wall({ verts_norm: [[0.01, 0.01], [0.99, 0.99]] });
  const [copy] = duplicateShape(wide, sheetA, conditions);
  assert.notDeepEqual(copy.verts_norm, wide.verts_norm, "the copy is visible");
  assert.equal(copy.computed.perimeter_lf, wide.computed.perimeter_lf, "and the same shape");
});

test("the agent's list and the breakdown flag a height inferred from an older stored area", () => {
  const { session } = Session.load(legacyDoc({}, 10)); // cached at 9, condition 10
  const row = session.list_measurements().find((r) => r.id === "shp-wall-a");
  assert.equal(row.height_stale, true);
  const b = measurementBreakdown(session.shapes, "c-wall", session.condition("c-wall"))
    .find((r) => r.id === "shp-wall-a");
  assert.equal(b.stale, true);
  const { session: consistent } = Session.load(demo());
  const fresh = consistent.list_measurements().find((r) => r.id === "shp-wall-a");
  assert.equal(fresh.height_stale, undefined, "a consistent wall carries no flag");
});

test("the 'not measured' readout does not blame the sheet scale", () => {
  const s = { measure_role: "surface_area", verts_norm: [[0, 0]], computed: {} };
  assert.doesNotMatch(describeShape(s, cWall), /no scale/);
});

test("committing a non-wall with a height_ft ignores the height rather than failing", () => {
  const s = sessionWith([]);
  const res = s.commit_measurement({
    sheet_id: "A101", condition_id: "c-wall", measure_role: "linear",
    verts_norm: [[0.1, 0.1], [0.4, 0.1]], height_ft: 0,
  });
  assert.equal(res.computed.perimeter_lf, 30);
  assert.equal(s.shape(res.id).height_ft, undefined);
  assert.equal(s.shape(res.id).height_source, undefined);
});
