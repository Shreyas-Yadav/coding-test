import * as E from "/Users/shreyasyadav/personal-tools/coding-test/takeoff/src/index.js";
import { readFileSync } from "node:fs";
const demo = () => JSON.parse(readFileSync("/Users/shreyasyadav/personal-tools/coding-test/takeoff/fixtures/demo-project.json","utf8"));
const log = (k, v) => console.log(k.padEnd(58), JSON.stringify(v));

// 11. a correctly-saved zero wall (area 0) gets "healed" on load
const raw = demo();
const w = raw.shapes.find(s => s.id === "shp-wall-a");
w.height_ft = 0; w.height_source = "override"; w.computed = { area_sf: 0, perimeter_lf: 40.8 };
const { session: s1, healed } = E.Session.load(raw);
log("11 saved zero wall after load (want 0), healed", [s1.shape("shp-wall-a").computed, healed]);

// 12. older-build record: wall priced at 9 when condition said 9, condition since saved as 10 (cache stale) - must not move
const raw2 = demo();
raw2.conditions.find(c=>c.id==="c-wall").height_ft = 10;
const { session: s2 } = E.Session.load(raw2);
log("12 old file, cached 367.2 kept?", s2.shape("shp-wall-a").computed);

// 13. cut-out snapshot after recalibration
const { session: d } = E.Session.load(demo());
d.set_sheet_scale({ sheet_id: "A101", ratio: 96 });
const parentNow = d.shape("shp-floor-b").computed;
const { shapes } = E.deleteCutout(d.shapes, "shp-cut-b");
log("13 parent before/after deleting cutout post-rescale", [parentNow, shapes.find(s=>s.id==="shp-floor-b").computed]);
