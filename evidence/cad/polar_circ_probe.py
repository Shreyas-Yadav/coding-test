import os, sys, math
# Usage: python3 evidence/cad/<this>.py [path-to-a-cad-folder]
# With no argument it runs against this checkout's cad/; pass the cad/ folder of
# a baseline checkout to see the original behaviour.
CAD = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "cad")
for p in (CAD, os.path.join(CAD, "draftkit")): sys.path.insert(0, p)
import FreeCAD as App
from draftobjects.array import polar_placements, circ_placements
from draftmake.make_wire import make_rectangle
from draftmake.make_array import make_ortho_array, make_polar_array, make_circular_array
V, R, P = App.Vector, App.Rotation, App.Placement
r2 = lambda x: round(x, 3)

print("1. circular array, base OFF origin and turned: distance of each element from centre")
for label, base in (("base at origin       ", P()),
                    ("base at (1200,0,0)   ", P(V(1200,0,0), R())),
                    ("base at (1200,0,0)+30", P(V(1200,0,0), R(V(0,0,1), 30)))):
    pls = circ_placements(base, 900, 800, V(0,0,1), V(0,0,0), 3, 1)
    ring1 = [r2(p.Base.Length) for p in pls[1:8]]
    print("  ", label, "ring-1 distances:", sorted(set(ring1)))

print("2. polar NumberPolar=1, angle 180")
try: print("   ->", len(polar_placements(P(), V(), 180, 1, V(0,0,1), None)))
except Exception as e: print("   ->", type(e).__name__, e)

print("3. zero cases")
print("   polar  NumberPolar=0  ->", len(polar_placements(P(), V(), 360, 0, V(0,0,1), None)), "elements")
print("   circ   NumberCircles=0 ->", len(circ_placements(P(), 50, 25, V(0,0,1), V(), 0, 1)), "elements")
d = App.newDocument("d"); App.ActiveDocument = d
b = make_rectangle(10,5,doc=d); a = make_ortho_array(b, v_x=V(20,0,0), v_y=V(0,20,0), n_x=3,n_y=1,n_z=1, doc=d); d.recompute()
a.Base = None; d.recompute(); print("   ortho with Base removed -> Count", a.Count)

print("4. double move if the shortcut is simply removed: force rebuild of array after move([box, arr])")
from draftfunctions.move import move
d = App.newDocument("d"); App.ActiveDocument = d
b = make_rectangle(10,5,doc=d); a = make_ortho_array(b, v_x=V(20,0,0), v_y=V(0,20,0), n_x=3,n_y=1,n_z=1, doc=d); d.recompute()
move([b, a], V(100,0,0)); a.Proxy.props_changed_clear(); a.touch(); d.recompute()
print("   copies' world x:", [r2(a.Placement.multVec(p.Base).x) for p in a.PlacementList], " (user asked for +100: 100,120,140)")
