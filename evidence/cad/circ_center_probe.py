import os, sys
# Usage: python3 evidence/cad/<this>.py [path-to-a-cad-folder]
# With no argument it runs against this checkout's cad/; pass the cad/ folder of
# a baseline checkout to see the original behaviour.
CAD = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "cad")
for p in (CAD, os.path.join(CAD, "draftkit")): sys.path.insert(0, p)
import FreeCAD as App
from draftobjects.array import circ_placements
V, R, P = App.Vector, App.Rotation, App.Placement
for base, c in ((P(V(1200,0,0), R(V(0,0,1),30)), V(0,0,0)), (P(), V(100,0,0)), (P(V(1200,0,0), R()), V(1200,0,0))):
    pls = circ_placements(base, 900, 800, V(0,0,1), c, 2, 1)
    print("base", tuple(base.Base), "center", tuple(c),
          "| ring-1 dist from BASE:", sorted({round((p.Base - base.Base).Length, 2) for p in pls[1:]}),
          "| from CENTER:", sorted({round((p.Base - c).Length, 2) for p in pls[1:]})[:4])
