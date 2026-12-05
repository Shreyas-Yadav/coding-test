// Time repriceSheet (always re-prices from geometry now) on a dense sheet.
import { repriceSheet } from "../takeoff/src/index.js";
const dims = { w: 2448, h: 1584 };
const conds = [{ id: "f" }, { id: "w", height_ft: 9 }];
const shapes = [];
for (let i = 0; i < 10000; i++) {
  const x = (i % 100) / 100, y = Math.floor(i / 100) / 100;
  shapes.push(i % 2
    ? { id: `w${i}`, condition_id: "w", measure_role: "surface_area", verts_norm: [[x, y], [x + 0.005, y]] }
    : { id: `f${i}`, condition_id: "f", measure_role: "floor_area",
        verts_norm: Array.from({ length: 12 }, (_, k) => [x + 0.004 * Math.cos(k / 2), y + 0.004 * Math.sin(k / 2)]) });
}
repriceSheet(shapes, dims, 0.05, conds); // warm up
const t = performance.now();
repriceSheet(shapes, dims, 0.0278, conds, 0.05);
console.log(`10,000 shapes (5k walls, 5k 12-vertex floors): ${(performance.now() - t).toFixed(1)} ms`);
