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
    copies = {}

    def scaled(point):
        return scale_vector_from_center(point, scale_factor, center)

    # An Array selected together with its Base scales as one arrangement.
    # Its placement cannot carry a size change, so instead:
    #   * the Base is scaled as it is SEEN through the array's placement
    #     (its own copy is drawn there), so the centre and the factor's axes
    #     are the global ones even when the array is moved or turned;
    #   * the array's placement is left alone (scaling it too would shift
    #     every copy twice), and its spacing parameters are scaled instead.
    pairs = {}
    for obj in objs:
        base = getattr(obj, "Base", None)
        if utils.get_type(obj) in utils.ARRAY_TYPES and base in objs:
            pairs.setdefault(base.Name, []).append(obj)
    in_plane = {}
    for arrays in pairs.values():
        first = arrays[0].Placement
        if any(not a.Placement.isSame(first, 1e-9) for a in arrays[1:]):
            raise ValueError("scale: one Base under arrays with different placements "
                             "can only be scaled once, so it cannot be right for all of them")
        for a in arrays:
            if getattr(a, "ArrayType", "ortho") == "ortho":
                continue
            # Copies on a circle stay on a circle only if the factor is the
            # same in every direction across the circle's plane, e.g. (2,2,1)
            # for an array round Z; along the axis it may differ.
            even = _even_across(a.Placement.Rotation.multVec(_array_axis(a)), scale_factor)
            if even is None:
                raise ValueError("scale: a polar or circular array cannot be stretched "
                                 "unevenly across its plane; its copies would have to "
                                 "leave their circle")
            in_plane[a.Name] = even
    view = {name: App.Placement(arrays[0].Placement) for name, arrays in pairs.items()}
    paired_arrays = {a.Name for arrays in pairs.values() for a in arrays}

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
        copies[obj.Name] = newobj
        seen_through = view.get(obj.Name, App.Placement())

        if obj.Name in paired_arrays:
            _scale_array_spacing(newobj, scale_factor, scaled, in_plane.get(obj.Name))
        elif utils.get_type(newobj) == "Wire" and obj.Name in view:
            # A Base scaled with its array: move its anchor (its placement) to
            # where the scale sends it and scale its points about that anchor.
            # Same shape, same place as rewriting the points alone, but what
            # the array builds from the anchor -- a circular array's rings --
            # now follows the base. Exact for any factor:
            #   point' = R^-1 . D . (R . point), anchor' = S(anchor).
            pla = newobj.Placement
            frame = seen_through.multiply(pla)
            rot = frame.Rotation
            newobj.Points = [rot.inverted().multVec(_stretch(rot.multVec(App.Vector(p)), scale_factor))
                             for p in newobj.Points]
            pla.Base = seen_through.inverse().multVec(scaled(frame.Base))
            newobj.Placement = pla
        elif utils.get_type(newobj) == "Wire":
            frame = seen_through.multiply(newobj.getGlobalPlacement())
            newobj.Points = [frame.inverse().multVec(scaled(frame.multVec(p)))
                             for p in newobj.Points]
        elif hasattr(newobj, "Placement"):
            pla = newobj.Placement
            pla.Base = seen_through.inverse().multVec(scaled(seen_through.multVec(pla.Base)))
            newobj.Placement = pla

        newobjs.append(newobj)
        if copy:
            for parent in obj.InList:
                if parent.isDerivedFrom("App::DocumentObjectGroup") and parent in objs:
                    newgroups[parent.Name].addObject(newobj)

    # A copied array goes with the copied Base, not the original one.
    if copy:
        for base_name, arrays in pairs.items():
            for a in arrays:
                copies[a.Name].Base = copies[base_name]

    if not copy or params.get_param("selectBaseObjects"):
        gui_utils.select(objs)
    else:
        gui_utils.select(newobjs)

    return newobjs[0] if len(newobjs) == 1 else newobjs


def _stretch(v, factor):
    return App.Vector(v.x * factor.x, v.y * factor.y, v.z * factor.z)


def _array_axis(arr):
    """A polar or circular array's axis in its own frame (as execute() reads it)."""
    ref = getattr(arr, "AxisReference", None)
    if ref is not None and hasattr(ref, "Placement"):
        return ref.Placement.Rotation.multVec(App.Vector(0, 0, 1))
    return App.Vector(arr.Axis)


def _even_across(axis, factor, tol=1e-12):
    """The factor across the plane perpendicular to `axis` if it is the same
    in every direction of that plane, else None."""
    a = App.Vector(axis).normalize()
    helper = App.Vector(1, 0, 0) if abs(a.x) < 0.9 else App.Vector(0, 1, 0)
    u = a.cross(helper).normalize()
    v = a.cross(u).normalize()
    du, dv = _stretch(u, factor), _stretch(v, factor)
    s = du.dot(u)
    if du.isEqual(App.Vector(u).multiply(s), tol) and dv.isEqual(App.Vector(v).multiply(s), tol):
        return s
    return None


def _scale_array_spacing(arr, scale_factor, scaled, across=None):
    """Scale an array's spacing parameters as the scale is seen globally.

    Intervals and the centre are in the array's own frame (its placement is
    applied on top of the derived elements), so each is taken out to the
    global frame, scaled there, and brought back. Radial and tangential
    distances scale by `across`, the factor across the array's plane (an
    uneven stretch across that plane is refused before this is reached).
    """
    pla = arr.Placement
    rot = pla.Rotation

    def vector(v):
        g = rot.multVec(App.Vector(v))
        return rot.inverted().multVec(
            App.Vector(g.x * scale_factor.x, g.y * scale_factor.y, g.z * scale_factor.z))

    def point(p):
        return pla.inverse().multVec(scaled(pla.multVec(App.Vector(p))))

    kind = getattr(arr, "ArrayType", None)
    if kind == "ortho":
        arr.IntervalX = vector(arr.IntervalX)
        arr.IntervalY = vector(arr.IntervalY)
        arr.IntervalZ = vector(arr.IntervalZ)
    elif kind in ("polar", "circular"):
        if not getattr(arr, "AxisReference", None):
            arr.Center = point(arr.Center)
        if kind == "polar":
            arr.IntervalAxis = vector(arr.IntervalAxis)
        else:
            arr.RadialDistance = float(arr.RadialDistance) * across
            arr.TangentialDistance = float(arr.TangentialDistance) * across
