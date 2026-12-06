# SPDX-License-Identifier: LGPL-2.1-or-later
# ***************************************************************************
# *   Copyright (c) 2026 FreeCAD Developers                                  *
# *   This program is free software under the LGPL; see LICENCE.             *
# ***************************************************************************
"""Previewable placement.

Move, Rotate and Scale each apply their transformation the moment they are
called. The interactive tools want to SHOW a transformation first and only
write it into the document when the user accepts it, and they want to do that
for a whole selection at once rather than one object at a time.

A `PreviewSession` holds a transformation over a set of objects. While the
session is open the document shows the transformed state; `commit` makes it
permanent as a single undoable step and `cancel` puts everything back.

How it keeps those promises:

* The session opens ONE document transaction when it starts, so the
  transaction's snapshot is the document exactly as it was before the session.
* A new transform is always applied to the ORIGINAL placements, never to what
  is currently shown, so a new transform replaces the last one.
* `commit` writes nothing: the document already shows the transform, so
  closing the transaction makes exactly that permanent as one undo step, and
  undoing it restores the pre-session snapshot.
* `cancel` aborts the transaction, which restores every property of every
  object (placements and derived state such as an Array's Count) exactly. The
  snapshot holds each object's Proxy by reference, so the change notes the
  proxies keep (`props_changed`) are not rolled back with it; `cancel` drops
  them for the previewed objects and everything downstream, so a later
  recompute cannot mistake the cancelled preview for a pending change.
"""

import FreeCAD as App

from draftutils import gui_utils
from draftutils import utils


# The open session per document. A document has a single transaction, so a
# second session would silently take it over and leave the first unable to
# cancel or undo. Opening a new session therefore cancels the open one first,
# the way picking a new tool ends the last.
_ACTIVE = {}


class PreviewSession:
    """A transformation shown over a set of objects before it is committed."""

    def __init__(self, objects, label="Preview"):
        # One object and a list holding it take the same path, so a group
        # passed on its own is expanded exactly as a group inside a list is.
        if not isinstance(objects, list):
            objects = [objects]
        self.objects = utils.filter_objects(utils.get_group_contents(objects))

        if not self.objects:
            raise ValueError("A preview needs at least one object.")

        self.label = label
        self.document = self.objects[0].Document
        open_session = _ACTIVE.get(id(self.document))
        if (open_session is not None and open_session.document is self.document
                and open_session.is_active):
            open_session.cancel()
        self.transform = App.Placement()
        self._originals = {obj.Name: App.Placement(obj.Placement) for obj in self.objects}
        self.document.openTransaction(self.label)
        self._active = True
        _ACTIVE[id(self.document)] = self

    # -- state -------------------------------------------------------------
    @property
    def is_active(self):
        return self._active

    def original_placement(self, obj):
        """The placement `obj` had when the session opened."""
        return App.Placement(self._originals[obj.Name])

    def placements(self):
        """What the preview is currently showing, per object."""
        return {obj.Name: App.Placement(obj.Placement) for obj in self.objects}

    # -- driving the preview ----------------------------------------------
    def set_transform(self, placement):
        """Show `placement`, applied in global coordinates, over the set."""
        self._check_active()
        self.transform = App.Placement(placement)
        for obj in self.objects:
            # A group's contents move; the group itself does not, as in move().
            if obj.isDerivedFrom("App::DocumentObjectGroup"):
                continue
            obj.Placement = self.transform * self._originals[obj.Name]
        self.document.recompute()
        return self

    def move(self, vector):
        """Show a translation by `vector`."""
        # Checked like move(): a bare number must not become "that far along X".
        utils.type_check([(vector, App.Vector)], "PreviewSession.move")
        return self.set_transform(App.Placement(App.Vector(vector), App.Rotation()))

    def rotate(self, angle, center=App.Vector(0, 0, 0), axis=App.Vector(0, 0, 1)):
        """Show a rotation of `angle` degrees about `axis` through `center`."""
        utils.type_check([(angle, (float, int)), (center, App.Vector),
                          (axis, App.Vector)], "PreviewSession.rotate")
        return self.set_transform(
            App.Placement(App.Vector(0, 0, 0), App.Rotation(axis, angle), App.Vector(center))
        )

    # -- ending the session ------------------------------------------------
    def commit(self):
        """Make what the preview is showing permanent, as one undoable step."""
        self._check_active()
        # Nothing is written here: the document already shows the transform,
        # and writing it again would apply it twice.
        self.document.commitTransaction()
        self._end()
        gui_utils.select(self.objects)
        return self.objects

    def cancel(self):
        """Put the document back exactly as it was when the session opened."""
        if not self._active:
            return self.objects
        self.document.abortTransaction()
        # If other code used the document's transaction while the session was
        # open, the abort above had nothing of ours to roll back. Put the
        # originals back by hand and rebuild, so cancel still restores.
        stale = [obj for obj in self.objects
                 if not obj.isDerivedFrom("App::DocumentObjectGroup")
                 and not obj.Placement.isSame(self._originals[obj.Name], 0.0)]
        for obj in stale:
            obj.Placement = self.original_placement(obj)
        if stale:
            self.document.recompute()
        for obj in self.objects + utils.dependents_of(self.objects):
            proxy = getattr(obj, "Proxy", None)
            if proxy is not None and hasattr(proxy, "props_changed_clear"):
                proxy.props_changed_clear()
        self._end()
        return self.objects

    def _end(self):
        self._active = False
        if _ACTIVE.get(id(self.document)) is self:
            del _ACTIVE[id(self.document)]

    def _check_active(self):
        if not self._active:
            raise RuntimeError("This preview session has already ended.")


def begin_preview(objects, label="Preview"):
    """Open a preview session over `objects`."""
    return PreviewSession(objects, label=label)
