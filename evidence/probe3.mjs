import * as E from "/Users/shreyasyadav/personal-tools/coding-test/takeoff/src/index.js";
import { readFileSync } from "node:fs";
const demo = () => JSON.parse(readFileSync("/Users/shreyasyadav/personal-tools/coding-test/takeoff/fixtures/demo-project.json","utf8"));
const log = (k, v) => console.log(k.padEnd(52), JSON.stringify(v));

// 14. legacy file: condition now 10, cached area priced at 9 -> reporters
const raw = demo(); raw.conditions.find(c=>c.id==="c-wall").height_ft = 10;
const { session: s } = E.Session.load(raw);
const w = s.shape("shp-wall-a"), c = s.condition("c-wall");
log("14 describe", E.describeShape(w, c));
log("   breakdown", E.measurementBreakdown([w], "c-wall", c)[0]);
log("   list height_ft", s.list_measurements({sheet_id:"A101"}).find(x=>x.id==="shp-wall-a").height_ft);

// 15. zero vs cleared identical on disk
const sheet = { sheet_id: "A", dims: { w: 1000, h: 1000 }, feet_per_px: 0.1 };
const cond = { id: "cw", finish_tag: "P-2", height_ft: 9 };
const base = { sheet_id: "A", condition_id: "cw", measure_role: "surface_area", verts_norm: [[0,0],[0.3,0]] };
const zero = E.setWallHeight({ ...base, id: "x" }, 0, sheet, cond);
const cleared = E.clearWallHeight(E.setWallHeight({ ...base, id: "x" }, 5, sheet, cond), sheet, cond);
const ser = (sh) => E.toJson(E.buildTakeoffDocument({ sheets:[sheet], conditions:[cond], shapes:[sh] }));
log("15 zero and cleared byte-identical on disk?", ser(zero) === ser(cleared));

// 16. unscaled sheet -> fabricated zero, then needsMetrics
const unscaled = { ...sheet, feet_per_px: null };
const f = { ...base, id: "u", measure_role: "floor_area", verts_norm: [[0,0],[0.2,0],[0.2,0.1]] };
log("16 floor priced on unscaled sheet", E.priceShape(f, unscaled.dims, null, cond));
log("   wall priced on unscaled sheet", E.priceShape(base, unscaled.dims, null, cond));
