"""The ten findings of the /code-review of the Assessment B branch, one line each.

Usage: python3 evidence/cad/review_findings_probe.py [path-to-a-cad-folder]
With no argument it runs against this checkout's cad/; pass the cad/ folder of
another checkout (e.g. the reviewed commit cb10067) to see the behaviour there.
"""
import os, sys
CAD = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "cad")
for p in (CAD, os.path.join(CAD, "draftkit")):
    sys.path.insert(0, p)
import math
import FreeCAD as App
from draftmake.make_wire import make_rectangle, make_wire
from draftmake.make_array import make_ortho_array, make_circular_array
from draftfunctions.move import move
from draftfunctions.scale import scale
from draftfunctions.preview import begin_preview
V, P, R = App.Vector, App.Placement, App.Rotation
r = lambda v: tuple(round(c, 2) + 0.0 for c in v)

def doc():
    d = App.newDocument("probe"); App.ActiveDocument = d; return d

def run(n, title, fn):
    try:
        print(f"{n:>2}. {title}: {fn()}")
    except Exception as e:
        print(f"{n:>2}. {title}: {type(e).__name__}: {e}")

def f1():
    d = doc(); w = make_wire([V(0, 0, 0), V(10, 0, 0)], doc=d)
    a = make_ortho_array(w, n_x=1, n_y=1, n_z=1, doc=d)
    a.Placement = P(V(), R(V(0, 0, 1), 90)); d.recompute()
    scale([a, w], V(2, 1, 1), V(0, 0, 0)); d.recompute()
    return f"far end of the turned copy at {r(a.Shape.Points[-1])} (stretch along X only: want (0,10,0))"

def f2():
    d = doc(); b = make_rectangle(10, 5, doc=d); b.Placement = P(V(100, 0, 0), R()); d.recompute()
    a = make_circular_array(b, r_distance=50, tan_distance=25, number=3, doc=d); d.recompute()
    at_origin = sum(1 for p in a.PlacementList if p.Base.Length < 1e-9)
    return f"Count={a.Count}, copies stacked at the origin: {at_origin} (want 0)"

def f3():
    d = doc(); b = make_rectangle(10, 5, doc=d); d.recompute()
    s = begin_preview([b]); s.move(V(5, 0, 0)); d.openTransaction("other"); d.commitTransaction(); s.commit()
    names = list(d.UndoNames); d.undo()
    return f"undo names {names}, after one undo box at {r(b.Placement.Base)} (want ['other','Preview'], (0,0,0))"

def f4():
    d = doc(); b = make_rectangle(10, 5, doc=d); d.recompute()
    s = begin_preview([b]); s.move(V(5, 0, 0))
    d.openTransaction("other"); move(b, V(0, 10, 0)); d.commitTransaction()
    s.cancel()
    return f"after cancel box at {r(b.Placement.Base)} (other code's committed move kept: want (5,10,0))"

def f5():
    d = doc(); w = make_rectangle(10, 5, doc=d)
    a1 = make_ortho_array(w, n_x=2, n_y=1, n_z=1, doc=d); a2 = make_ortho_array(w, n_x=2, n_y=1, n_z=1, doc=d); d.recompute()
    move([a1, w], V(10, 0, 0)); d.recompute()
    first = lambda a: r(a.Placement.multiply(a.PlacementList[0]).Base)
    return f"base at {r(w.Placement.Base)}, unselected a2 starts at {first(a2)}, a1 starts at {first(a1)} (want all (10,0,0))"

def f6():
    d = doc(); w = make_rectangle(10, 5, doc=d)
    a1 = make_ortho_array(w, n_x=2, n_y=1, n_z=1, doc=d); a2 = make_ortho_array(w, n_x=2, n_y=1, n_z=1, doc=d)
    a2.Placement = P(V(100, 0, 0), R()); d.recompute()
    scale([a1, a2, w], V(2, 2, 2), V(50, 0, 0)); d.recompute()
    return f"went ahead: a2 first copy x-range {min(p.x for p in a2.Shape.Children[0].Points if True):.1f}.. (cannot be right for both arrays)"

def f7():
    d = doc(); w = make_rectangle(40, 5, doc=d)
    a = make_ortho_array(w, v_x=V(50, 0, 0), n_x=2, n_y=1, n_z=1, doc=d); d.recompute()
    scale([a, w], V(2, 2, 2), V(0, 0, 0)); d.recompute()
    xs = sorted(round(p.Base.x, 2) for p in a.PlacementList)
    return f"80-wide copies at x={xs} (want 100 apart, no overlap)"

def f8():
    d = doc(); w = make_rectangle(10, 5, doc=d)
    a = make_ortho_array(w, n_x=2, n_y=1, n_z=1, doc=d); d.recompute()
    made = scale([a, w], V(2, 2, 2), V(0, 0, 0), copy=True)
    new_a = [o for o in made if getattr(o, "ArrayType", None)][0]
    return f"copied array's Base is the {'copied' if new_a.Base is not w else 'ORIGINAL'} base"

def f9():
    d = doc(); w = make_rectangle(10, 5, doc=d)
    a = make_circular_array(w, tan_distance=0, number=2, doc=d)
    return f"Count={a.Count}"

def f10():
    d = doc(); b = make_rectangle(10, 5, doc=d); d.recompute()
    s1 = begin_preview([b]); begin_preview([b]).cancel(); s1.commit()
    return "no error?"

for i, (t, f) in enumerate([
        ("scale turned array + base unevenly", f1), ("circular, base away from Center", f2),
        ("commit after other code committed", f3), ("cancel after other code moved it", f4),
        ("move base shared with unselected array", f5), ("scale base under two placed arrays", f6),
        ("scale array + base: spacing", f7), ("scale copy of array + base", f8),
        ("circular, tangential distance 0", f9), ("using a replaced session", f10)], 1):
    run(i, t, f)
