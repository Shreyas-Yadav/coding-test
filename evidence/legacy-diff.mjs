// Load the same older-build-shaped files through the ORIGINAL engine (commit
// 4bc978a, checked out as a worktree) and the FIXED engine, and compare the
// reports. Usage:
//   git worktree add ../coding-test-baseline 4bc978a
//   node evidence/legacy-diff.mjs            (or pass <baseline-takeoff-dir>)
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
const here = new URL(".", import.meta.url).pathname;
const baseDir = resolve(process.argv[2] || resolve(here, "../../coding-test-baseline/takeoff"));
const Old = await import(resolve(baseDir, "src/index.js"));
const New = await import(resolve(here, "../takeoff/src/index.js"));
const demo = () => JSON.parse(readFileSync(resolve(here, "../takeoff/fixtures/demo-project.json"), "utf8"));
const variant = (name, over, condH) => {
  const raw = demo();
  if (condH != null) raw.conditions.find((c) => c.id === "c-wall").height_ft = condH;
  Object.assign(raw.shapes.find((s) => s.id === "shp-wall-a"), over);
  return [name, raw];
};
const cases = [
  ["demo as shipped", demo()],
  variant("wall height_ft 12, priced at 12", { height_ft: 12, computed: { area_sf: 489.6, perimeter_lf: 40.8 } }),
  variant("wall height_ft 0, priced at condition", { height_ft: 0 }),
  variant("stale cache: priced at 9, condition saved at 10", {}, 10),
  variant("wall cached as 0 SF / 0 LF on a scaled sheet", { computed: { area_sf: 0, perimeter_lf: 0 } }),
  variant("wall cached as 0 SF / 40.8 LF (condition height was 0)", { computed: { area_sf: 0, perimeter_lf: 40.8 } }),
];
for (const [name, raw] of cases) {
  const o = Old.Session.load(structuredClone(raw)).session.report().totals;
  const n = New.Session.load(structuredClone(raw)).session.report().totals;
  const same = JSON.stringify(o) === JSON.stringify(n);
  console.log(`${same ? "SAME" : "DIFF"}  ${name}`);
  if (!same) console.log("      old wall_sf", o.wall_sf, " new wall_sf", n.wall_sf);
}
