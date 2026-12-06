"""Move, rotate and scale."""

import math
import unittest

from tests import _path  # noqa: F401

import FreeCAD as App
import DraftVecUtils

from draftfunctions.move import move, move_vertex, move_edge, copy_moved_edge
from draftfunctions.rotate import rotate, rotate_edge, rotate_vector_from_center
from draftfunctions.scale import scale
from draftmake.make_wire import make_rectangle, make_wire
from draftmake.make_array import make_ortho_array, make_polar_array, make_circular_array
from draftfunctions.scale import scale_vector_from_center
from draftutils import utils


class TestVecUtils(unittest.TestCase):
    def test_rotate(self):
        out = DraftVecUtils.rotate(App.Vector(1, 0, 0), math.pi / 2)
        self.assertTrue(out.isEqual(App.Vector(0, 1, 0), 1e-9))

    def test_rotate_by_zero_returns_the_input(self):
        v = App.Vector(1, 2, 3)
        self.assertIs(DraftVecUtils.rotate(v, 0), v)

    def test_isNull_rounds_before_comparing(self):
        self.assertTrue(DraftVecUtils.isNull(App.Vector(0, 0, 1e-9)))
        self.assertFalse(DraftVecUtils.isNull(App.Vector(0, 0, 0.1)))

    def test_angle_is_signed_by_the_normal(self):
        self.assertAlmostEqual(DraftVecUtils.angle(App.Vector(0, 1, 0)), -math.pi / 2)
        self.assertAlmostEqual(
            DraftVecUtils.angle(App.Vector(0, 1, 0), App.Vector(1, 0, 0),
                                App.Vector(0, 0, -1)),
            math.pi / 2)

    def test_scaleTo_leaves_a_null_vector_alone(self):
        self.assertEqual(DraftVecUtils.scaleTo(App.Vector(), 10), App.Vector())


class TestModifiers(unittest.TestCase):
    def setUp(self):
        self.doc = App.newDocument("test")
        App.ActiveDocument = self.doc
        self.rect = make_rectangle(10, 5, doc=self.doc)

    def test_move(self):
        move(self.rect, App.Vector(3, 4, 0))
        self.assertTrue(self.rect.Placement.Base.isEqual(App.Vector(3, 4, 0), 1e-9))

    def test_move_copy_leaves_the_original_alone(self):
        copy = move(self.rect, App.Vector(3, 4, 0), copy=True)
        self.assertIsNot(copy, self.rect)
        self.assertTrue(self.rect.Placement.Base.isEqual(App.Vector(), 1e-9))
        self.assertTrue(copy.Placement.Base.isEqual(App.Vector(3, 4, 0), 1e-9))

    def test_move_refuses_a_vector_that_is_not_one(self):
        with self.assertRaises(TypeError):
            move(self.rect, (3, 4, 0))

    def test_move_of_an_empty_selection_is_a_no_op(self):
        self.assertIsNone(move([], App.Vector(1, 0, 0)))

    def test_rotate_about_the_origin(self):
        move(self.rect, App.Vector(10, 0, 0))
        rotate(self.rect, 90, App.Vector(0, 0, 0), App.Vector(0, 0, 1))
        self.doc.recompute()
        self.assertTrue(self.rect.Placement.Base.isEqual(App.Vector(0, 10, 0), 1e-9))

    def test_rotate_about_the_objects_own_position_only_spins_it(self):
        move(self.rect, App.Vector(10, 0, 0))
        rotate(self.rect, 90, App.Vector(10, 0, 0), App.Vector(0, 0, 1))
        self.doc.recompute()
        self.assertTrue(self.rect.Placement.Base.isEqual(App.Vector(10, 0, 0), 1e-9))
        self.assertAlmostEqual(math.degrees(self.rect.Placement.Rotation.Angle), 90)

    def test_rotate_vector_from_center(self):
        out = rotate_vector_from_center(App.Vector(1, 0, 0), 180,
                                        App.Vector(0, 0, 1), App.Vector(0, 0, 0))
        self.assertTrue(out.isEqual(App.Vector(-1, 0, 0), 1e-9))

    def test_a_closed_wire_has_an_edge_that_wraps_to_the_first_point(self):
        self.assertTrue(utils.is_closed_edge(3, self.rect))
        self.assertFalse(utils.is_closed_edge(2, self.rect))

    def test_moving_the_closing_edge_moves_the_last_and_the_first_point(self):
        before = list(self.rect.Points)
        move_edge(self.rect, 3, App.Vector(0, 0, 7))
        self.doc.recompute()
        after = self.rect.Points
        self.assertEqual(after[3], before[3].add(App.Vector(0, 0, 7)))
        self.assertEqual(after[0], before[0].add(App.Vector(0, 0, 7)))
        self.assertEqual(after[1], before[1])
        self.assertEqual(after[2], before[2])

    def test_moving_an_interior_edge_moves_consecutive_points(self):
        before = list(self.rect.Points)
        move_edge(self.rect, 1, App.Vector(0, 0, 7))
        after = self.rect.Points
        self.assertEqual(after[1], before[1].add(App.Vector(0, 0, 7)))
        self.assertEqual(after[2], before[2].add(App.Vector(0, 0, 7)))
        self.assertEqual(after[0], before[0])

    def test_moving_a_vertex_works_in_the_objects_own_frame(self):
        self.rect.Placement = App.Placement(App.Vector(),
                                            App.Rotation(App.Vector(0, 0, 1), 90))
        move_vertex(self.rect, 0, App.Vector(0, 1, 0))
        # the object is turned 90 degrees, so a global +Y move is a local +X move
        self.assertTrue(self.rect.Points[0].isEqual(App.Vector(1, 0, 0), 1e-9))

    def test_copy_moved_edge_makes_a_line_between_the_moved_ends(self):
        line = copy_moved_edge(self.rect, 3, App.Vector(0, 0, 7))
        self.doc.recompute()
        self.assertAlmostEqual(line.Shape.Length, 5)

    def test_rotate_edge_turns_both_of_its_points(self):
        rotate_edge(self.rect, 0, 90, App.Vector(0, 0, 0), App.Vector(0, 0, 1))
        self.doc.recompute()
        self.assertTrue(self.rect.Points[1].isEqual(App.Vector(0, 10, 0), 1e-9))

    def test_uniform_scale_of_a_wire_scales_its_points(self):
        scale(self.rect, App.Vector(2, 2, 1), App.Vector(0, 0, 0))
        self.doc.recompute()
        self.assertAlmostEqual(self.rect.Area, 200, places=6)

    def test_scaling_a_lone_wire_rewrites_its_points_and_leaves_its_placement(self):
        self.rect.Placement = App.Placement(App.Vector(5, 0, 0), App.Rotation())
        self.doc.recompute()
        scale(self.rect, App.Vector(2, 2, 2), App.Vector(100, 0, 0))
        self.assertTrue(self.rect.Placement.Base.isEqual(App.Vector(5, 0, 0), 1e-9))
        self.assertTrue(self.rect.Points[0].isEqual(App.Vector(-95, 0, 0), 1e-9))

    def test_scale_copy_leaves_the_original_alone(self):
        copy = scale(self.rect, App.Vector(2, 2, 1), App.Vector(0, 0, 0), copy=True)
        self.doc.recompute()
        self.assertAlmostEqual(self.rect.Area, 50, places=6)
        self.assertAlmostEqual(copy.Area, 200, places=6)

    def test_a_group_moves_its_contents(self):
        group = self.doc.addObject("App::DocumentObjectGroup", "Group")
        other = make_rectangle(4, 4, doc=self.doc)
        group.addObject(other)
        move(group, App.Vector(0, 0, 5))
        self.assertTrue(other.Placement.Base.isEqual(App.Vector(0, 0, 5), 1e-9))


    def _group_with(self, obj):
        group = self.doc.addObject("App::DocumentObjectGroup", "Group")
        group.addObject(obj)
        return group

    def test_scale_copy_of_a_group_puts_the_copies_in_the_new_group(self):
        group = self._group_with(self.rect)
        before = list(self.doc.Objects)
        scale(group, App.Vector(2, 2, 1), App.Vector(0, 0, 0), copy=True)
        new_groups = [o for o in self.doc.Objects
                      if o not in before and o.isDerivedFrom("App::DocumentObjectGroup")]
        self.assertEqual(len(new_groups), 1)
        self.assertEqual(len(new_groups[0].Group), 1)
        self.assertNotIn(new_groups[0].Group[0], before)
        self.assertEqual(group.Group, [self.rect])

    def test_scaling_a_group_leaves_the_groups_own_placement_alone(self):
        group = self._group_with(self.rect)
        group.Placement = App.Placement(App.Vector(7, 0, 0), App.Rotation())
        scale(group, App.Vector(2, 2, 2), App.Vector(0, 0, 0))
        self.assertTrue(group.Placement.Base.isEqual(App.Vector(7, 0, 0), 1e-9))

    def test_scale_refuses_a_factor_that_is_not_a_vector(self):
        with self.assertRaises(TypeError):
            scale(self.rect, 2)


    def test_scaling_base_and_array_together_still_resizes_the_copies(self):
        # Unlike a move, a scale cannot be carried by the array's placement
        # (it only scales positions), so a co-selected Base must still be
        # scaled or the copies would silently keep their old size.
        arr = make_ortho_array(self.rect, n_x=3, n_y=1, n_z=1, doc=self.doc)
        self.doc.recompute()
        scale([self.rect, arr], App.Vector(2, 2, 1), App.Vector(0, 0, 0))
        self.doc.recompute()
        self.assertAlmostEqual(self.rect.Area, 200, places=6)
        self.assertAlmostEqual(arr.Shape.Area, 3 * 200, places=6)


    def _element0_xrange(self, arr):
        b = arr.Shape.Children[0]
        pts = [arr.Placement.multVec(b.Placement.multVec(p)) for p in b.localPoints()]
        return (round(min(p.x for p in pts), 6), round(max(p.x for p in pts), 6))

    def test_scaling_base_and_array_about_an_off_origin_centre_moves_the_copies_once(self):
        # The base's own copy (element 0) must land where scaling the base
        # alone puts it: x in [10, 20] scaled x2 about x=100 is [-80, -60].
        self.rect.Placement = App.Placement(App.Vector(10, 0, 0), App.Rotation())
        arr = make_ortho_array(self.rect, n_x=3, n_y=1, n_z=1, doc=self.doc)
        self.doc.recompute()
        scale([self.rect, arr], App.Vector(2, 2, 2), App.Vector(100, 0, 0))
        self.doc.recompute()
        self.assertEqual(self._element0_xrange(arr), (-80, -60))

    def test_scaling_base_and_a_moved_array_reads_the_centre_in_the_arrays_frame(self):
        # Element 0 is shown at x in [60, 70] (array shifted +50); scaled x2
        # about x=100 it belongs at [20, 40].
        self.rect.Placement = App.Placement(App.Vector(10, 0, 0), App.Rotation())
        arr = make_ortho_array(self.rect, n_x=3, n_y=1, n_z=1, doc=self.doc)
        arr.Placement = App.Placement(App.Vector(50, 0, 0), App.Rotation())
        self.doc.recompute()
        scale([self.rect, arr], App.Vector(2, 2, 2), App.Vector(100, 0, 0))
        self.doc.recompute()
        self.assertEqual(self._element0_xrange(arr), (20, 40))



class TestScalingAnArrayWithItsBase(unittest.TestCase):
    """Scaling an array together with its Base scales the whole arrangement:
    every corner of every copy lands where the scale sends it -- sizes,
    spacing and position -- whatever the array's own placement."""

    F = App.Vector(2, 1, 1)
    C = App.Vector(15, -5, 0)

    def setUp(self):
        self.doc = App.newDocument("test")
        App.ActiveDocument = self.doc
        self.box = make_rectangle(10, 5, doc=self.doc)
        self.box.Placement = App.Placement(App.Vector(30, 20, 0),
                                           App.Rotation(App.Vector(0, 0, 1), 30))
        self.doc.recompute()

    def ortho(self):
        a = make_ortho_array(self.box, v_x=App.Vector(20, 0, 0), v_y=App.Vector(0, 15, 0),
                             n_x=3, n_y=2, n_z=1, doc=self.doc)
        a.Placement = App.Placement(App.Vector(5, 7, 0), App.Rotation(App.Vector(0, 0, 1), 90))
        self.doc.recompute()
        return a

    def assertScaledArrangement(self, arr, before, factor, centre):
        after = arr.Shape.Points
        self.assertEqual(len(after), len(before))
        for got, old in zip(after, before):
            want = scale_vector_from_center(old, factor, centre)
            self.assertTrue(got.isEqual(want, 1e-6), f"{got} != {want}")

    def test_an_uneven_stretch_of_a_turned_ortho_array_follows_the_global_axes(self):
        arr = self.ortho()
        before = arr.Shape.Points
        scale([arr, self.box], self.F, self.C)
        self.doc.recompute()
        self.assertScaledArrangement(arr, before, self.F, self.C)

    def test_the_spacing_of_a_polar_array_scales_with_its_copies(self):
        arr = make_polar_array(self.box, number=5, angle=360, center=App.Vector(-10, 5, 0),
                               interval_axis=App.Vector(0, 0, 3), doc=self.doc)
        self.doc.recompute()
        before = arr.Shape.Points
        scale([arr, self.box], App.Vector(2, 2, 2), self.C)
        self.doc.recompute()
        self.assertScaledArrangement(arr, before, App.Vector(2, 2, 2), self.C)

    def test_the_rings_of_a_circular_array_scale_with_its_copies(self):
        arr = make_circular_array(self.box, r_distance=40, tan_distance=30, number=3,
                                  center=App.Vector(30, 20, 0), doc=self.doc)
        self.doc.recompute()
        before = arr.Shape.Points
        scale([arr, self.box], App.Vector(2, 2, 2), self.C)
        self.doc.recompute()
        self.assertScaledArrangement(arr, before, App.Vector(2, 2, 2), self.C)

    def test_a_flat_drawing_factor_scales_a_circular_array_with_its_base(self):
        # (2, 2, 1) is even across the plane the rings lie in, so it is a
        # valid scale of a circular array round the Z axis, not an uneven one.
        arr = make_circular_array(self.box, r_distance=40, tan_distance=30, number=3,
                                  center=App.Vector(30, 20, 0), doc=self.doc)
        self.doc.recompute()
        before = arr.Shape.Points
        scale([arr, self.box], App.Vector(2, 2, 1), self.C)
        self.doc.recompute()
        self.assertScaledArrangement(arr, before, App.Vector(2, 2, 1), self.C)

    def test_a_flat_drawing_factor_scales_a_polar_array_with_its_base(self):
        arr = make_polar_array(self.box, number=5, angle=360, center=App.Vector(-10, 5, 0),
                               interval_axis=App.Vector(0, 0, 3), doc=self.doc)
        self.doc.recompute()
        before = arr.Shape.Points
        scale([arr, self.box], App.Vector(3, 3, 0.5), self.C)
        self.doc.recompute()
        self.assertScaledArrangement(arr, before, App.Vector(3, 3, 0.5), self.C)

    def test_an_uneven_stretch_of_a_polar_array_is_refused_and_changes_nothing(self):
        # copies on a circle cannot become copies on an ellipse
        arr = make_polar_array(self.box, number=4, angle=360, doc=self.doc)
        self.doc.recompute()
        before = arr.Shape.Points
        with self.assertRaises(ValueError):
            scale([arr, self.box], self.F, self.C)
        self.doc.recompute()
        self.assertScaledArrangement(arr, before, App.Vector(1, 1, 1), self.C)

    def test_one_base_under_two_differently_placed_arrays_is_refused(self):
        # the Base can be scaled only once, so it cannot be right for both
        a1 = make_ortho_array(self.box, n_x=2, n_y=1, n_z=1, doc=self.doc)
        a2 = make_ortho_array(self.box, n_x=2, n_y=1, n_z=1, doc=self.doc)
        a2.Placement = App.Placement(App.Vector(100, 0, 0), App.Rotation())
        self.doc.recompute()
        b1, b2 = a1.Shape.Points, a2.Shape.Points
        with self.assertRaises(ValueError):
            scale([a1, a2, self.box], App.Vector(2, 2, 2), App.Vector(50, 0, 0))
        self.doc.recompute()
        self.assertScaledArrangement(a1, b1, App.Vector(1, 1, 1), self.C)
        self.assertScaledArrangement(a2, b2, App.Vector(1, 1, 1), self.C)

    def test_a_scaled_copy_of_an_array_and_its_base_uses_the_copied_base(self):
        arr = self.ortho()
        before = arr.Shape.Points
        made = scale([arr, self.box], self.F, self.C, copy=True)
        self.doc.recompute()
        new_arr = [o for o in made if utils.get_type(o) == "Array"][0]
        new_box = [o for o in made if utils.get_type(o) == "Wire"][0]
        self.assertIs(new_arr.Base, new_box)
        self.assertScaledArrangement(new_arr, before, self.F, self.C)
        self.assertScaledArrangement(arr, before, App.Vector(1, 1, 1), self.C)


if __name__ == "__main__":
    unittest.main()
