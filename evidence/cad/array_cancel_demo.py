import os, sys
# Usage: python3 evidence/cad/<this>.py [path-to-a-cad-folder]
# With no argument it runs against this checkout's cad/; pass the cad/ folder of
# a baseline checkout to see the original behaviour.
CAD = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "cad")
for p in (CAD, os.path.join(CAD, "draftkit")): sys.path.insert(0, p)
import FreeCAD as App
from draftmake.make_wire import make_rectangle
from draftmake.make_array import make_ortho_array
from draftfunctions.preview import begin_preview
V = App.Vector
def r(v): return tuple(round(c, 2) for c in v)
doc = App.newDocument("d"); App.ActiveDocument = doc
box = make_rectangle(10, 5, doc=doc)
arr = make_ortho_array(box, v_x=V(20,0,0), v_y=V(0,20,0), n_x=3, n_y=1, n_z=1, doc=doc)
doc.recompute()
s = begin_preview([arr]); s.move(V(0, 50, 0)); s.cancel()
print("after cancel: array placement", r(arr.Placement.Base), " leftover note on array:", getattr(arr.Proxy, "props_changed", None))
box.Placement = App.Placement(V(100,0,0), App.Rotation()); doc.recompute()
print("later, user moves box to x=100 -> array copies at", [r(p.Base) for p in arr.PlacementList], " (should be 100,120,140)")
