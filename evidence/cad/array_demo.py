import os, sys
# Usage: python3 evidence/cad/<this>.py [path-to-a-cad-folder]
# With no argument it runs against this checkout's cad/; pass the cad/ folder of
# a baseline checkout to see the original behaviour.
CAD = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "cad")
for p in (CAD, os.path.join(CAD, "draftkit")): sys.path.insert(0, p)
import FreeCAD as App
from draftmake.make_wire import make_rectangle
from draftmake.make_array import make_ortho_array, make_polar_array
V = App.Vector
def r(v): return tuple(round(c, 2) for c in v)
def show(tag, arr):
    print(f"   {tag:<34} Count={arr.Count}  PlacementList={[r(p.Base) for p in arr.PlacementList]}  "
          f"shape pieces={len(arr.Shape.Children)}")

def fresh():
    doc = App.newDocument("d"); App.ActiveDocument = doc
    box = make_rectangle(10, 5, doc=doc)
    arr = make_ortho_array(box, v_x=V(20,0,0), v_y=V(0,20,0), n_x=3, n_y=1, n_z=1, doc=doc)
    doc.recompute(); return doc, box, arr

print("A. parameters in, placements out")
doc, box, arr = fresh(); show("3 copies, 20 apart", arr)

print("B. move the BASE object -> array is downstream, rebuilds")
box.Placement = App.Placement(V(100,0,0), App.Rotation()); doc.recompute()
show("box moved to x=100", arr)

print("C. move the ARRAY itself -> placement-only shortcut, no rebuild")
doc, box, arr = fresh()
arr.Placement = App.Placement(V(0,50,0), App.Rotation()); doc.recompute()
show("array moved to y=50", arr)

print("D. 'a computed zero is an answer': set NumberX = 0")
doc, box, arr = fresh()
arr.NumberX = 0; doc.recompute(); show("NumberX=0 (should be Count=0, [])", arr)

print("E. move base AND array in the same recompute (what a preview of both does)")
doc, box, arr = fresh()
box.Placement = App.Placement(V(100,0,0), App.Rotation())
arr.Placement = App.Placement(V(0,50,0), App.Rotation())
doc.recompute(); show("expected copies at x=100,120,140", arr)
