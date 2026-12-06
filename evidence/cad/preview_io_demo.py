"""Show the inputs and outputs of PreviewSession on the CURRENT (unfixed) code."""
import os, sys
# Usage: python3 evidence/cad/<this>.py [path-to-a-cad-folder]
# With no argument it runs against this checkout's cad/; pass the cad/ folder of
# a baseline checkout to see the original behaviour.
CAD = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "cad")
for p in (CAD, os.path.join(CAD, "draftkit")):
    sys.path.insert(0, p)

import FreeCAD as App
from draftmake.make_wire import make_rectangle
from draftmake.make_array import make_ortho_array
from draftfunctions.preview import begin_preview

def pos(o): return tuple(round(c, 3) for c in o.Placement.Base)

doc = App.newDocument("demo"); App.ActiveDocument = doc
box = make_rectangle(10, 5, doc=doc)
arr = make_ortho_array(box, v_x=App.Vector(20, 0, 0), v_y=App.Vector(0, 20, 0),
                       n_x=3, n_y=1, n_z=1, doc=doc)
doc.recompute()
print("BEFORE      box at", pos(box), "| array Count", arr.Count,
      "| first copy at", tuple(round(c,3) for c in arr.PlacementList[0].Base))

s = begin_preview([box])                       # INPUT 1: what to preview
s.move(App.Vector(5, 0, 0))                    # INPUT 2: the user drags 5 right
print("drag +5      box at", pos(box))
s.move(App.Vector(3, 0, 0))                    # user changes mind: 3 right
print("drag +3      box at", pos(box), "   <- should be (3,0,0)")
s.commit()                                      # INPUT 3: accept
print("commit       box at", pos(box), "   <- should equal what was shown")
print("undo stack  ", doc.UndoNames)
doc.undo()
print("after undo   box at", pos(box), "   <- should be back to (0,0,0)")
