import os, sys
# Usage: python3 evidence/cad/<this>.py [path-to-a-cad-folder]
# With no argument it runs against this checkout's cad/; pass the cad/ folder of
# a baseline checkout to see the original behaviour.
CAD = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "cad")
for p in (CAD, os.path.join(CAD, "draftkit")): sys.path.insert(0, p)
import FreeCAD as App
from draftmake.make_wire import make_rectangle
from draftfunctions.scale import scale
from draftfunctions.move import move
V = App.Vector
for name, fn in (("move ", lambda g: move(g, V(1,0,0), copy=True)),
                 ("scale", lambda g: scale(g, V(2,2,2), copy=True))):
    d = App.newDocument("d"); App.ActiveDocument = d
    b = make_rectangle(10, 5, doc=d); g = d.addObject("App::DocumentObjectGroup", "Group"); g.addObject(b)
    n = len(d.Objects); fn(g)
    groups = [o for o in d.Objects if o.TypeId == "App::DocumentObjectGroup"]
    print(name, "copy of a group ->", {gr.Name: [o.Name for o in gr.Group] for gr in groups},
          "| new objects:", [o.Name for o in d.Objects[n:]])
