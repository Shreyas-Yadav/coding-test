import * as E from "/Users/shreyasyadav/personal-tools/coding-test/takeoff/src/index.js";
import { readFileSync } from "node:fs";
const demo = () => JSON.parse(readFileSync("/Users/shreyasyadav/personal-tools/coding-test/takeoff/fixtures/demo-project.json","utf8"));
const sheet = { sheet_id: "A", dims: { w: 1000, h: 1000 }, feet_per_px: 0.1 };
const cond = { id: "cw", finish_tag: "P-2", height_ft: 9 };
const wall = { id: "w", sheet_id: "A", condition_id: "cw", measure_role: "surface_area", verts_norm: [[0,0],[0.3,0]] };
const log = (k, v) => console.log(k.padEnd(58), JSON.stringify(v));

// 1. zero override
const z = E.setWallHeight(wall, 0, sheet, cond);
log("1 setWallHeight(0).computed  (want area 0)", z.computed);
log("  describe", E.describeShape(z, cond));
// 2. clear -> describe vs area
const cl = E.clearWallHeight(E.setWallHeight(wall, 12, sheet, cond), sheet, cond);
log("2 cleared wall record", { h: cl.height_ft, src: cl.height_source, c: cl.computed });
log("  describe (area at 9ft, says ?)", E.describeShape(cl, cond));
// 3. breakdown / csv / list for an override
const o = E.setWallHeight(wall, 4, sheet, cond);
log("3 breakdown zero override (h?)", E.measurementBreakdown([z], "cw", cond)[0]);
console.log("  csv override 4ft:\n" + E.wallScheduleToCsv([o], [cond]));
// 4. changeConditionHeight touches zero override?
const r = E.changeConditionHeight([cond], [z], "cw", 12, [sheet]);
log("4 zero override after cond->12 (want 0)", r.shapes[0].computed);
// 5. copy/dup zero override
log("5 duplicate zero override (want area 0)", E.duplicateShape(z, sheet, [cond])[0].computed);
log("  duplicate 4ft override keeps source?", E.duplicateShape(o, sheet, [cond])[0].height_source);
// 6. save/load
const sess = new E.Session({ sheets: [structuredClone(sheet)], conditions: [structuredClone(cond)], shapes: [z, o] });
const saved = sess.save();
log("6 saved shape keys", Object.keys(saved.shapes[0]));
const { session: re, healed } = E.Session.load(saved);
log("  reloaded zero wall computed (want 0), healed", [re.shapes[0].computed, healed]);
// 7. API set 0
try { sess.set_measurement_height({ shape_id: "w", height: 0 }); log("7 api set 0", "ok"); } catch (e) { log("7 api set height 0", e.message); }
log("  list_measurements height for 4ft override", sess.list_measurements().map(x=>x.height_ft));
// 8. recalibrate fast path
const { session: d } = E.Session.load(demo());
const before = d.shape("shp-floor-a").computed.area_sf;
d.set_sheet_scale({ sheet_id: "A101", label: '1/4" = 1\'-0"' });  // halves fpp
const fresh = E.priceShape(d.shape("shp-floor-a"), d.sheet("A101").dims, d.sheet("A101").feet_per_px, d.condition("c-floor"));
log("8 floor after rescale: stored vs true", [before, d.shape("shp-floor-a").computed.area_sf, fresh.area_sf]);
// 9. scale doors agree?
log("9 scaleFromRatio(50) vs table 1:50", [E.scaleFromRatio(50).feet_per_px, E.STANDARD_SCALES.find(s=>s.label==="1:50").feet_per_px]);
// 10. linear with vertical legs through fast path
const lc = { id: "cl", finish_tag: "X", drop_ft: 8 };
const run = { id: "r", sheet_id: "A", condition_id: "cl", measure_role: "linear", verts_norm: [[0,0],[0.4,0]] };
run.computed = E.priceShape(run, sheet.dims, 0.1, lc);
const [rr] = E.repriceSheet([run], sheet.dims, 0.2, [lc], 0.1);
log("10 run (40 plan + 8 drop) after 2x: stored vs true", [rr.computed, E.priceShape(run, sheet.dims, 0.2, lc)]);
