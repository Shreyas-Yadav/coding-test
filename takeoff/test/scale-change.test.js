// What a scale change owes the numbers (pre-existing defects, independent of
// the wall-height feature).
//
// The rule: geometry is the source of truth. After ANY scale change, every
// stored quantity must equal what pricing the unmoved geometry at the new
// scale gives -- whichever path the change came in by.

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import {
  priceShape, repriceSheet, deleteCutout, scaleFromRatio, scaleFromLabel,
  STANDARD_SCALES, Session,
} from "../src/index.js";

const here = dirname(fileURLToPath(import.meta.url));
const demo = () => JSON.parse(readFileSync(join(here, "../fixtures/demo-project.json"), "utf8"));

const truePrice = (session, id) => {
  const s = session.shape(id);
  const sheet = session.sheet(s.sheet_id);
  return priceShape(s, sheet.dims, sheet.feet_per_px, session.condition(s.condition_id));
};

test("rescaling a sheet through the agent leaves every quantity equal to its geometry at the new scale", () => {
  const { session } = Session.load(demo());
  session.set_sheet_scale({ sheet_id: "A101", label: '1/4" = 1\'-0"' }); // half the feet per px
  for (const s of session.shapes.filter((x) => x.sheet_id === "A101")) {
    assert.deepEqual(s.computed, truePrice(session, s.id), s.id);
  }
});

test("halving the feet-per-pixel quarters a floor area", () => {
  const { session } = Session.load(demo());
  const before = session.shape("shp-floor-a").computed.area_sf; // 1256.64
  session.set_sheet_scale({ sheet_id: "A101", label: '1/4" = 1\'-0"' });
  assert.equal(session.shape("shp-floor-a").computed.area_sf, +(before / 4).toFixed(2));
});

test("a run's vertical legs are real feet and do not scale with the drawing", () => {
  const dims = { w: 1000, h: 1000 };
  const cond = { id: "c", finish_tag: "EMT", drop_ft: 8 };
  const run = { id: "r", sheet_id: "S", condition_id: "c", measure_role: "linear",
    verts_norm: [[0, 0], [0.4, 0]] };
  run.computed = priceShape(run, dims, 0.1, cond); // 40 plan + 8 drop
  const [after] = repriceSheet([run], dims, 0.2, [cond], 0.1);
  assert.equal(after.computed.plan_lf, 80);
  assert.equal(after.computed.vertical_lf, 8);
  assert.equal(after.computed.perimeter_lf, 88);
});

test("rescaling there and back through the agent gives the original numbers exactly", () => {
  const { session } = Session.load(demo());
  const before = structuredClone(session.shapes.map((s) => s.computed));
  session.set_sheet_scale({ sheet_id: "A101", calibrate: { feet: 7, pixels: 333 } });
  session.set_sheet_scale({ sheet_id: "A101", label: '1/8" = 1\'-0"' });
  assert.deepEqual(session.shapes.map((s) => s.computed), before);
});

test("deleting a cut-out after a rescale restores its parent at the CURRENT scale", () => {
  const { session } = Session.load(demo());
  session.set_sheet_scale({ sheet_id: "A101", label: '1/4" = 1\'-0"' });
  const { shapes } = deleteCutout(session.shapes, "shp-cut-b");
  const parent = shapes.find((s) => s.id === "shp-floor-b");
  const sheet = session.sheet("A101");
  const uncut = { ...parent, verts_norm_voids: undefined };
  assert.deepEqual(parent.computed,
    priceShape(uncut, sheet.dims, sheet.feet_per_px, session.condition("c-floor")));
});

test("the three ways into a scale agree: imported 1:50 is the 1:50 on the list", () => {
  const listed = STANDARD_SCALES.find((s) => s.label === "1:50").feet_per_px;
  assert.equal(scaleFromRatio(50).feet_per_px, listed);
  assert.equal(scaleFromLabel("SCALE 1:50").feet_per_px, listed);
});
