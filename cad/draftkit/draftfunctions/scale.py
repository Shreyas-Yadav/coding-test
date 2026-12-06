# SPDX-License-Identifier: LGPL-2.1-or-later
# ***************************************************************************
# *   Copyright (c) 2009, 2010 Yorik van Havre <yorik@uncreated.net>        *
# *   Copyright (c) 2020 FreeCAD Developers                                 *
# *   This program is free software under the LGPL; see LICENCE.            *
# ***************************************************************************
"""Scale Draft objects about a centre."""

import FreeCAD as App

from draftmake import make_copy
from draftutils import gui_utils
from draftutils import params
from draftutils import utils


def scale_vector_from_center(vector, scale, center):
    """Scale a point away from `center` component-wise."""
    rel = vector.sub(center)
    return center.add(App.Vector(rel.x * scale.x, rel.y * scale.y, rel.z * scale.z))


def scale(objects, scale_factor=App.Vector(1, 1, 1), center=App.Vector(0, 0, 0),
          copy=False):
    """scale(objects, [scale_factor], [center], [copy])

    Scale the points of a Draft Wire, and the placement of anything else, away
    from `center`.

    A non-uniform factor cannot be expressed as a placement, so only objects
    that carry their own points can be scaled non-uniformly; everything else
    has its position scaled and its size left alone.
    """
    utils.type_check([(scale_factor, App.Vector), (center, App.Vector),
                      (copy, bool)], "scale")
    if not isinstance(objects, list):
        objects = [objects]
    if not objects:
        return None

    objs = utils.filter_objects(utils.get_group_contents(objects), copy, scale=True)
    newobjs = []
    newgroups = {}

    # An array selected together with its Base: the Base is scaled (that is
    # the only way the copies change size) and the array's placement is left
    # alone, otherwise every copy would be shifted twice. The Base's own copy
    # is shown through the array's placement, so the centre is read in the
    # array's frame.
    base_centre = {}
    co_selected_arrays = set()
    if not copy:
        for obj in objs:
            base = getattr(obj, "Base", None)
            if utils.get_type(obj) in utils.ARRAY_TYPES and base in objs:
                co_selected_arrays.add(obj.Name)
                base_centre.setdefault(base.Name, obj.Placement.inverse().multVec(center))

    # As in move() and rotate(): a copied group is a NEW, empty group that the
    # copies of its contents go into, never a clone that still lists the
    # originals.
    if copy:
        for obj in objs:
            if obj.isDerivedFrom("App::DocumentObjectGroup") and obj.Name not in newgroups:
                newgroups[obj.Name] = obj.Document.addObject(
                    obj.TypeId, utils.get_real_name(obj.Name)
                )

    for obj in objs:
        if obj.isDerivedFrom("App::DocumentObjectGroup"):
            # a group's contents are scaled; the group itself is not
            newobj = newgroups[obj.Name] if copy else obj
            newobjs.append(newobj)
            continue

        newobj = make_copy.make_copy(obj) if copy else obj
        centre = base_centre.get(obj.Name, center)

        if obj.Name in co_selected_arrays:
            pass  # carried by its Base, see above
        elif utils.get_type(newobj) == "Wire":
            glp = newobj.getGlobalPlacement()
            points = [
                glp.inverse().multVec(
                    scale_vector_from_center(glp.multVec(p), scale_factor, centre)
                )
                for p in newobj.Points
            ]
            newobj.Points = points
        elif hasattr(newobj, "Placement"):
            pla = newobj.Placement
            pla.Base = scale_vector_from_center(pla.Base, scale_factor, centre)
            newobj.Placement = pla

        newobjs.append(newobj)
        if copy:
            for parent in obj.InList:
                if parent.isDerivedFrom("App::DocumentObjectGroup") and parent in objs:
                    newgroups[parent.Name].addObject(newobj)

    if not copy or params.get_param("selectBaseObjects"):
        gui_utils.select(objs)
    else:
        gui_utils.select(newobjs)

    return newobjs[0] if len(newobjs) == 1 else newobjs
