"""The preview session.

These cover what the session already does. The feature is not finished --
see TASK_SPECIFICATION.md.
"""

import unittest

from tests import _path  # noqa: F401

import FreeCAD as App

from draftfunctions import preview as preview_module
from draftfunctions.preview import PreviewSession, begin_preview
from draftfunctions.move import move as move_now
from draftmake.make_wire import make_rectangle
from draftmake.make_array import make_ortho_array, make_polar_array, make_circular_array
from draftutils import gui_utils
from draftfunctions.rotate import rotate as rotate_now


class TestPreviewSession(unittest.TestCase):
    def setUp(self):
        self.doc = App.newDocument("test")
        App.ActiveDocument = self.doc
        self.a = make_rectangle(10, 5, doc=self.doc)
        self.b = make_rectangle(4, 4, doc=self.doc)
        self.b.Placement = App.Placement(App.Vector(0, 50, 0), App.Rotation())
        self.doc.recompute()

    def test_a_session_needs_at_least_one_object(self):
        with self.assertRaises(ValueError):
            PreviewSession([])

    def test_a_new_session_is_active_and_shows_nothing_yet(self):
        s = begin_preview([self.a])
        self.assertTrue(s.is_active)
        self.assertTrue(s.transform.isIdentity())
        self.assertTrue(self.a.Placement.Base.isEqual(App.Vector(), 1e-9))

    def test_the_originals_are_remembered(self):
        s = begin_preview([self.a, self.b])
        self.assertTrue(s.original_placement(self.b).Base.isEqual(App.Vector(0, 50, 0), 1e-9))

    def test_a_previewed_move_shows_on_every_object_in_the_set(self):
        s = begin_preview([self.a, self.b])
        s.move(App.Vector(10, 0, 0))
        self.assertTrue(self.a.Placement.Base.isEqual(App.Vector(10, 0, 0), 1e-9))
        self.assertTrue(self.b.Placement.Base.isEqual(App.Vector(10, 50, 0), 1e-9))

    def test_a_previewed_rotation_turns_the_set_about_one_centre(self):
        s = begin_preview([self.a, self.b])
        s.rotate(90, App.Vector(0, 0, 0), App.Vector(0, 0, 1))
        self.assertTrue(self.b.Placement.Base.isEqual(App.Vector(-50, 0, 0), 1e-6))

    def test_cancel_puts_the_previewed_objects_back(self):
        s = begin_preview([self.a, self.b])
        s.move(App.Vector(10, 0, 0))
        s.cancel()
        self.assertTrue(self.a.Placement.Base.isEqual(App.Vector(), 1e-9))
        self.assertTrue(self.b.Placement.Base.isEqual(App.Vector(0, 50, 0), 1e-9))

    def test_cancel_ends_the_session(self):
        s = begin_preview([self.a])
        s.cancel()
        self.assertFalse(s.is_active)

    def test_cancel_is_safe_to_call_twice(self):
        s = begin_preview([self.a])
        s.move(App.Vector(10, 0, 0))
        s.cancel()
        s.cancel()
        self.assertTrue(self.a.Placement.Base.isEqual(App.Vector(), 1e-9))

    def test_commit_ends_the_session(self):
        s = begin_preview([self.a])
        s.move(App.Vector(10, 0, 0))
        s.commit()
        self.assertFalse(s.is_active)

    def test_an_ended_session_refuses_further_transforms(self):
        s = begin_preview([self.a])
        s.commit()
        with self.assertRaises(RuntimeError):
            s.move(App.Vector(1, 0, 0))

    def test_commit_selects_what_it_committed(self):
        s = begin_preview([self.a, self.b])
        s.move(App.Vector(1, 0, 0))
        s.commit()
        self.assertEqual(gui_utils.get_selection(), [self.a, self.b])

    def test_a_session_over_one_object_is_accepted_without_a_list(self):
        s = begin_preview(self.a)
        self.assertEqual(s.objects, [self.a])


V = App.Vector
Z = App.Vector(0, 0, 1)


def snapshot(doc, arr):
    """Every placement in the document plus the array's derived state."""
    return {
        "placements": {o.Name: App.Placement(o.Placement) for o in doc.Objects},
        "count": arr.Count,
        "list": [App.Placement(p) for p in arr.PlacementList],
        "children": len(arr.Shape.Children),
    }


class TestPreviewContracts(unittest.TestCase):
    """What the brief says a preview session owes, stated as rules.

    The fixture is deliberately NOT at the origin and NOT unrotated: frames
    only disagree away from the identity placement.
    """

    def setUp(self):
        self.doc = App.newDocument("test")
        App.ActiveDocument = self.doc
        self.a = make_rectangle(10, 5, doc=self.doc)
        self.a.Placement = App.Placement(V(30, 20, 0), App.Rotation(Z, 30))
        self.arr = make_ortho_array(self.a, v_x=V(20, 0, 0), v_y=V(0, 20, 0),
                                    n_x=3, n_y=1, n_z=1, doc=self.doc)
        self.doc.recompute()
        self.before = snapshot(self.doc, self.arr)

    def assertSameAsBefore(self, tol=0.0):
        now = snapshot(self.doc, self.arr)
        for name, pla in self.before["placements"].items():
            self.assertTrue(now["placements"][name].isSame(pla, tol),
                            f"{name}: {now['placements'][name]} != {pla}")
        self.assertEqual(now["count"], self.before["count"])
        self.assertEqual(now["children"], self.before["children"])
        self.assertEqual(len(now["list"]), len(self.before["list"]))
        for got, want in zip(now["list"], self.before["list"]):
            self.assertTrue(got.isSame(want, tol), f"{got} != {want}")

    def test_a_new_transform_replaces_the_last_one(self):
        s = begin_preview([self.a])
        s.move(V(5, 0, 0))
        s.move(V(3, 0, 0))
        self.assertTrue(self.a.Placement.Base.isEqual(V(33, 20, 0), 1e-9))
        s.cancel()

    def test_what_is_committed_is_exactly_what_was_shown(self):
        s = begin_preview([self.a])
        s.rotate(37, V(-40, 15, 0), Z)
        shown = s.placements()
        s.commit()
        for name, pla in s.placements().items():
            self.assertTrue(pla.isSame(shown[name], 0.0), f"{pla} != {shown[name]}")

    def test_cancel_restores_placements_and_derived_state_exactly(self):
        s = begin_preview([self.a])
        s.rotate(37, V(-40, 15, 0), Z)
        s.cancel()
        self.assertSameAsBefore()

    def test_a_cancelled_session_leaves_nothing_on_the_undo_stack(self):
        n = len(self.doc.UndoNames)
        s = begin_preview([self.a])
        s.move(V(5, 0, 0))
        s.cancel()
        self.assertEqual(len(self.doc.UndoNames), n)

    def test_a_committed_session_is_one_undo_step_back_to_before_it_opened(self):
        n = len(self.doc.UndoNames)
        s = begin_preview([self.a])
        s.move(V(5, 0, 0))
        s.move(V(3, 0, 0))
        s.commit()
        self.assertEqual(len(self.doc.UndoNames), n + 1)
        self.assertTrue(self.doc.undo())
        self.assertSameAsBefore()

    def test_a_zero_move_commits_as_one_step_that_changes_nothing(self):
        n = len(self.doc.UndoNames)
        begin_preview([self.a]).move(V(0, 0, 0)).commit()
        self.assertEqual(len(self.doc.UndoNames), n + 1)
        self.assertSameAsBefore(1e-12)

    def test_a_zero_rotation_commits_as_one_step_that_changes_nothing(self):
        n = len(self.doc.UndoNames)
        begin_preview([self.a]).rotate(0, V(50, 50, 0), Z).commit()
        self.assertEqual(len(self.doc.UndoNames), n + 1)
        self.assertSameAsBefore(1e-12)

    def test_committing_with_no_transform_set_is_still_one_undo_step(self):
        n = len(self.doc.UndoNames)
        begin_preview([self.a]).commit()
        self.assertEqual(len(self.doc.UndoNames), n + 1)
        self.assertTrue(self.doc.undo())
        self.assertSameAsBefore()

    def test_opening_a_second_session_cancels_the_first_and_keeps_undo_whole(self):
        # One document has one transaction: a new session replaces an open
        # one (as a new tool replaces the last), cancelling it first, so the
        # first leaves nothing behind and the second still commits and undoes
        # as one step back to the state before ANY preview.
        n = len(self.doc.UndoNames)
        first = begin_preview([self.a])
        first.move(V(10, 0, 0))
        second = begin_preview([self.a])
        self.assertFalse(first.is_active)
        self.assertSameAsBefore()
        second.move(V(0, 7, 0))
        second.commit()
        self.assertEqual(len(self.doc.UndoNames), n + 1)
        self.assertTrue(self.doc.undo())
        self.assertSameAsBefore()

    def test_cancel_still_restores_if_other_code_used_a_transaction_meanwhile(self):
        s = begin_preview([self.a])
        s.rotate(37, V(-40, 15, 0), Z)
        self.doc.openTransaction("something else")
        self.doc.commitTransaction()
        s.cancel()
        self.assertSameAsBefore()

    def assertRefusedAndUnchanged(self, s, call):
        with self.assertRaises(TypeError):
            call()
        self.assertTrue(s.is_active)
        self.assertTrue(self.a.Placement.isSame(self.before["placements"][self.a.Name], 0.0))

    def test_a_move_that_is_not_a_vector_is_refused_not_guessed(self):
        # A bare number must not quietly become "that far along X".
        s = begin_preview([self.a])
        self.assertRefusedAndUnchanged(s, lambda: s.move(5))
        s.cancel()

    def test_a_rotation_with_a_bad_angle_centre_or_axis_is_refused(self):
        s = begin_preview([self.a])
        self.assertRefusedAndUnchanged(s, lambda: s.rotate("90"))
        self.assertRefusedAndUnchanged(s, lambda: s.rotate(90, (0, 0, 0)))
        self.assertRefusedAndUnchanged(s, lambda: s.rotate(90, V(0, 0, 0), "z"))
        s.cancel()

    def test_a_transform_that_is_not_a_placement_is_refused(self):
        s = begin_preview([self.a])
        self.assertRefusedAndUnchanged(s, lambda: s.set_transform(V(1, 0, 0)))
        s.cancel()

    def test_whole_and_fractional_angles_are_both_accepted(self):
        s = begin_preview([self.a])
        s.rotate(90)
        s.rotate(12.5, V(1, 2, 0), Z)
        s.cancel()
        self.assertSameAsBefore()

    def test_commit_is_its_own_undo_step_even_if_other_code_committed_meanwhile(self):
        n = len(self.doc.UndoNames)
        s = begin_preview([self.a])
        s.move(V(5, 0, 0))
        shown = s.placements()[self.a.Name]
        self.doc.openTransaction("other")
        self.doc.commitTransaction()
        s.commit()
        self.assertEqual(self.doc.UndoNames[n:], ["other", "Preview"])
        self.assertTrue(self.a.Placement.isSame(shown, 0.0))
        self.assertTrue(self.doc.undo())
        self.assertSameAsBefore()

    def test_cancel_keeps_a_change_other_code_committed_meanwhile(self):
        s = begin_preview([self.a])
        s.move(V(5, 0, 0))
        self.doc.openTransaction("other")
        move_now(self.a, V(0, 10, 0))
        self.doc.commitTransaction()
        theirs = App.Placement(self.a.Placement)
        s.cancel()
        self.assertTrue(self.a.Placement.isSame(theirs, 0.0))
        self.assertEqual(self.doc.UndoNames[-1], "other")

    def test_a_session_replaced_by_a_new_one_says_so_when_used(self):
        first = begin_preview([self.a])
        begin_preview([self.a]).cancel()
        with self.assertRaisesRegex(RuntimeError, "another preview session"):
            first.commit()

    def test_a_closed_document_does_not_keep_its_session_alive(self):
        begin_preview([self.a])
        App.closeDocument(self.doc.Name)
        other = App.newDocument("other")
        App.ActiveDocument = other
        begin_preview([make_rectangle(1, 1, doc=other)]).cancel()
        self.assertFalse(any(sess.document is self.doc
                             for sess in preview_module._ACTIVE.values()))


class TestPreviewSelection(unittest.TestCase):
    """One object behaves exactly like a set of one, including a group."""

    def setUp(self):
        self.doc = App.newDocument("test")
        App.ActiveDocument = self.doc
        self.a = make_rectangle(10, 5, doc=self.doc)
        self.b = make_rectangle(4, 4, doc=self.doc)
        self.b.Placement = App.Placement(V(0, 50, 0), App.Rotation())
        self.g = self.doc.addObject("App::DocumentObjectGroup", "Group")
        self.g.addObject(self.a)
        self.g.addObject(self.b)
        self.g.Placement = App.Placement(V(7, 0, 0), App.Rotation())
        self.doc.recompute()

    def test_a_group_alone_and_a_group_in_a_list_preview_the_same_objects(self):
        alone = begin_preview(self.g)
        alone_objs = list(alone.objects)
        alone.cancel()
        listed = begin_preview([self.g])
        self.assertEqual(alone_objs, listed.objects)
        listed.cancel()

    def test_a_group_alone_and_in_a_list_end_in_the_same_placements(self):
        results = []
        for sel in (self.g, [self.g]):
            s = begin_preview(sel).move(V(10, 0, 0))
            results.append({n: App.Placement(p) for n, p in s.placements().items()})
            s.cancel()
        self.assertEqual(results[0].keys(), results[1].keys())
        for name in results[0]:
            self.assertTrue(results[0][name].isSame(results[1][name], 0.0))

    def test_previewing_a_group_moves_its_contents_not_the_group_itself(self):
        begin_preview(self.g).move(V(10, 0, 0)).commit()
        self.assertTrue(self.a.Placement.Base.isEqual(V(10, 0, 0), 1e-9))
        self.assertTrue(self.b.Placement.Base.isEqual(V(10, 50, 0), 1e-9))
        self.assertTrue(self.g.Placement.Base.isEqual(V(7, 0, 0), 1e-9))

    def test_an_object_listed_twice_is_transformed_once(self):
        begin_preview([self.a, self.a]).move(V(5, 0, 0)).commit()
        self.assertTrue(self.a.Placement.Base.isEqual(V(5, 0, 0), 1e-9))


class TestPreviewDownstream(unittest.TestCase):
    """Arrays downstream of a preview are right once the session ends."""

    def setUp(self):
        self.doc = App.newDocument("test")
        App.ActiveDocument = self.doc
        self.box = make_rectangle(10, 5, doc=self.doc)
        self.arr = make_ortho_array(self.box, v_x=V(20, 0, 0), v_y=V(0, 20, 0),
                                    n_x=3, n_y=1, n_z=1, doc=self.doc)
        self.doc.recompute()

    def test_a_cancelled_preview_leaves_nothing_for_a_later_recompute_to_trip_over(self):
        s = begin_preview([self.arr])
        s.move(V(0, 50, 0))
        s.cancel()
        self.box.Placement = App.Placement(V(100, 0, 0), App.Rotation())
        self.doc.recompute()
        self.assertEqual([round(p.Base.x, 6) for p in self.arr.PlacementList],
                         [100, 120, 140])

    def test_previewing_base_and_array_together_moves_the_copies_once(self):
        begin_preview([self.box, self.arr]).move(V(100, 0, 0)).commit()
        xs = sorted(round(self.arr.Placement.multVec(p.Base).x, 6)
                    for p in self.arr.PlacementList)
        self.assertEqual(xs, [100, 120, 140])


def _pts(shape):
    return [p for p in shape.Points]


class TestPreviewDownstreamOfEveryArrayKind(unittest.TestCase):
    """Every kind of array downstream of a previewed base is right after a
    commit, a cancel and an undo -- with the base away from the origin and
    already turned, and checked down to the shape's actual corners."""

    MAKERS = {
        "ortho": lambda b, d: make_ortho_array(b, v_x=V(20, 0, 0), v_y=V(0, 20, 0),
                                               n_x=3, n_y=2, n_z=1, doc=d),
        "polar": lambda b, d: make_polar_array(b, number=5, angle=360,
                                               center=V(-10, 5, 0), doc=d),
        "circular": lambda b, d: make_circular_array(b, r_distance=40, tan_distance=30,
                                                     number=3, center=V(30, 20, 0), doc=d),
    }

    def build(self, kind):
        doc = App.newDocument("test")
        App.ActiveDocument = doc
        base = make_rectangle(10, 5, doc=doc)
        base.Placement = App.Placement(V(30, 20, 0), App.Rotation(Z, 30))
        arr = self.MAKERS[kind](base, doc)
        doc.recompute()
        return doc, base, arr

    def assertArraysMatch(self, got, want, tol):
        self.assertEqual(got.Count, want.Count)
        for g, w in zip(got.PlacementList, want.PlacementList):
            self.assertTrue(g.isSame(w, tol), f"{g} != {w}")
        gp, wp = _pts(got.Shape), _pts(want.Shape)
        self.assertEqual(len(gp), len(wp))
        for g, w in zip(gp, wp):
            self.assertTrue(g.isEqual(w, tol), f"{g} != {w}")

    def test_a_committed_preview_leaves_the_array_as_a_direct_rotate_would(self):
        for kind in self.MAKERS:
            with self.subTest(kind=kind):
                doc, base, arr = self.build(kind)
                begin_preview([base]).rotate(37, V(-40, 15, 0), Z).commit()
                _, ref_base, ref = self.build(kind)
                rotate_now(ref_base, 37, V(-40, 15, 0), Z)
                ref.Document.recompute()
                self.assertArraysMatch(arr, ref, 1e-9)

    def test_cancel_restores_the_arrays_shape_corner_for_corner(self):
        for kind in self.MAKERS:
            with self.subTest(kind=kind):
                doc, base, arr = self.build(kind)
                before = _pts(arr.Shape)
                s = begin_preview([base])
                s.rotate(37, V(-40, 15, 0), Z)
                s.cancel()
                after = _pts(arr.Shape)
                self.assertEqual(len(after), len(before))
                for g, w in zip(after, before):
                    self.assertTrue(g.isEqual(w, 0.0), f"{g} != {w}")

    def test_undoing_a_committed_preview_restores_the_array_exactly(self):
        for kind in self.MAKERS:
            with self.subTest(kind=kind):
                doc, base, arr = self.build(kind)
                _, _, ref = self.build(kind)
                begin_preview([base]).rotate(37, V(-40, 15, 0), Z).commit()
                self.assertTrue(doc.undo())
                self.assertArraysMatch(arr, ref, 0.0)


if __name__ == "__main__":
    unittest.main()
