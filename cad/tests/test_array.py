"""The parametric Draft Array."""

import math
import unittest

from tests import _path  # noqa: F401

import FreeCAD as App

from draftmake.make_wire import make_rectangle
from draftmake.make_array import (
    make_ortho_array, make_polar_array, make_circular_array,
)
from draftobjects.array import rect_placements, polar_placements
from draftfunctions.move import move
from draftfunctions.rotate import rotate


def positions(obj):
    return [(round(p.Base.x, 6), round(p.Base.y, 6), round(p.Base.z, 6))
            for p in obj.PlacementList]


class TestOrthoArray(unittest.TestCase):
    def setUp(self):
        self.doc = App.newDocument("test")
        App.ActiveDocument = self.doc
        self.rect = make_rectangle(10, 5, doc=self.doc)

    def test_count_is_the_product_of_the_three_numbers(self):
        a = make_ortho_array(self.rect, n_x=3, n_y=2, n_z=2, doc=self.doc)
        self.assertEqual(a.Count, 12)
        self.assertEqual(len(a.PlacementList), 12)

    def test_the_base_object_is_one_of_the_elements(self):
        a = make_ortho_array(self.rect, n_x=2, n_y=1, n_z=1, doc=self.doc)
        self.assertIn((0.0, 0.0, 0.0), positions(a))

    def test_elements_sit_on_the_interval_grid(self):
        a = make_ortho_array(self.rect, v_x=App.Vector(20, 0, 0),
                             v_y=App.Vector(0, 30, 0), n_x=2, n_y=2, n_z=1,
                             doc=self.doc)
        self.assertEqual(sorted(positions(a)),
                         sorted([(0, 0, 0), (0, 30, 0), (20, 0, 0), (20, 30, 0)]))

    def test_changing_a_parameter_reprices_the_array(self):
        a = make_ortho_array(self.rect, n_x=2, n_y=1, n_z=1, doc=self.doc)
        a.NumberX = 4
        self.doc.recompute()
        self.assertEqual(a.Count, 4)
        self.assertEqual(len(a.Shape.Children), 4)

    def test_the_shape_carries_one_copy_per_placement(self):
        a = make_ortho_array(self.rect, n_x=3, n_y=1, n_z=1, doc=self.doc)
        self.assertEqual(len(a.Shape.Children), a.Count)

    def test_moving_the_base_moves_every_element(self):
        a = make_ortho_array(self.rect, n_x=2, n_y=1, n_z=1, doc=self.doc)
        self.rect.Placement = App.Placement(App.Vector(0, 0, 9), App.Rotation())
        self.doc.recompute()
        for p in a.PlacementList:
            self.assertAlmostEqual(p.Base.z, 9)

    def test_rect_placements_is_pure(self):
        pls = rect_placements(App.Placement(), App.Vector(10, 0, 0),
                              App.Vector(0, 10, 0), App.Vector(0, 0, 10), 2, 2, 1)
        self.assertEqual(len(pls), 4)


class TestPolarArray(unittest.TestCase):
    def setUp(self):
        self.doc = App.newDocument("test")
        App.ActiveDocument = self.doc
        self.rect = make_rectangle(10, 5, doc=self.doc)
        self.rect.Placement = App.Placement(App.Vector(100, 0, 0), App.Rotation())
        self.doc.recompute()

    def test_a_full_circle_of_four_puts_one_element_every_ninety_degrees(self):
        a = make_polar_array(self.rect, number=4, angle=360, doc=self.doc)
        self.assertEqual(a.Count, 4)
        got = sorted((round(p.Base.x, 6), round(p.Base.y, 6)) for p in a.PlacementList)
        want = sorted([(100, 0), (0, 100), (-100, 0), (-0, -100)])
        for (gx, gy), (wx, wy) in zip(got, want):
            self.assertAlmostEqual(gx, wx, places=6)
            self.assertAlmostEqual(gy, wy, places=6)

    def test_every_element_keeps_its_distance_from_the_centre(self):
        a = make_polar_array(self.rect, number=7, angle=360, doc=self.doc)
        for p in a.PlacementList:
            self.assertAlmostEqual(p.Base.Length, 100, places=6)

    def test_a_partial_sweep_puts_the_last_element_on_the_far_end(self):
        a = make_polar_array(self.rect, number=3, angle=90, doc=self.doc)
        self.assertEqual(a.Count, 3)
        angles = sorted(round(math.degrees(p.Rotation.Angle), 6) for p in a.PlacementList)
        self.assertEqual(angles, [0.0, 45.0, 90.0])

    def test_the_elements_are_turned_as_well_as_moved(self):
        a = make_polar_array(self.rect, number=4, angle=360, doc=self.doc)
        turned = [round(math.degrees(p.Rotation.Angle), 6) for p in a.PlacementList]
        self.assertIn(90.0, turned)

    def test_an_interval_along_the_axis_lifts_each_successive_element(self):
        a = make_polar_array(self.rect, number=4, angle=360,
                             interval_axis=App.Vector(0, 0, 10), doc=self.doc)
        self.assertEqual(sorted(round(p.Base.z, 6) for p in a.PlacementList),
                         [0.0, 10.0, 20.0, 30.0])

    def test_a_centre_away_from_the_origin_is_respected(self):
        a = make_polar_array(self.rect, number=2, angle=360,
                             center=App.Vector(50, 0, 0), doc=self.doc)
        self.assertTrue(a.PlacementList[1].Base.isEqual(App.Vector(0, 0, 0), 1e-6))

    def test_polar_placements_is_pure(self):
        pls = polar_placements(App.Placement(App.Vector(10, 0, 0), App.Rotation()),
                               App.Vector(0, 0, 0), 360, 4,
                               App.Vector(0, 0, 1), App.Vector(0, 0, 0))
        self.assertEqual(len(pls), 4)


class TestCircularArray(unittest.TestCase):
    def setUp(self):
        self.doc = App.newDocument("test")
        App.ActiveDocument = self.doc
        self.rect = make_rectangle(10, 5, doc=self.doc)

    def test_the_base_is_the_first_element(self):
        a = make_circular_array(self.rect, r_distance=50, tan_distance=25,
                                number=2, doc=self.doc)
        self.assertTrue(a.PlacementList[0].Base.isEqual(App.Vector(), 1e-9))

    def test_each_ring_sits_at_its_radius(self):
        a = make_circular_array(self.rect, r_distance=50, tan_distance=100,
                                number=3, doc=self.doc)
        radii = sorted({round(p.Base.Length, 3) for p in a.PlacementList})
        self.assertEqual(radii, [0.0, 50.0, 100.0])

    def test_symmetry_rounds_the_ring_population_down(self):
        plain = make_circular_array(self.rect, r_distance=50, tan_distance=25,
                                    number=2, symmetry=1, doc=self.doc)
        four = make_circular_array(self.rect, r_distance=50, tan_distance=25,
                                   number=2, symmetry=4, doc=self.doc)
        self.assertEqual((four.Count - 1) % 4, 0)
        self.assertLessEqual(four.Count, plain.Count)

    def test_rings_are_centred_on_center_when_the_base_sits_there(self):
        # Center is a point in the world (as for a polar array), not an offset
        # from the base: frames only disagree away from the origin, so the base
        # is moved and turned first.
        self.rect.Placement = App.Placement(App.Vector(1200, 0, 0),
                                            App.Rotation(App.Vector(0, 0, 1), 30))
        self.doc.recompute()
        a = make_circular_array(self.rect, r_distance=900, tan_distance=800,
                                number=2, center=App.Vector(1200, 0, 0), doc=self.doc)
        self.doc.recompute()
        self.assertGreater(a.Count, 2)
        for p in a.PlacementList[1:]:
            self.assertAlmostEqual((p.Base - App.Vector(1200, 0, 0)).Length, 900, places=6)

    def test_the_axis_is_read_in_global_coordinates_too(self):
        # A base tipped onto its side must still be copied round the GLOBAL Z
        # axis: every element stays in the base's z = 0 plane.
        self.rect.Placement = App.Placement(App.Vector(1200, 0, 0),
                                            App.Rotation(App.Vector(1, 0, 0), 90))
        self.doc.recompute()
        a = make_circular_array(self.rect, r_distance=900, tan_distance=800,
                                number=2, center=App.Vector(1200, 0, 0), doc=self.doc)
        self.doc.recompute()
        for p in a.PlacementList:
            self.assertAlmostEqual(p.Base.z, 0.0, places=6)
            self.assertAlmostEqual((p.Base - App.Vector(1200, 0, 0)).Length,
                                   0.0 if p is a.PlacementList[0] else 900, places=6)

    def test_every_ring_is_a_true_circle_round_center_wherever_the_base_is(self):
        # Base away from Center (which is left at the origin): ring n must
        # still be a circle of radius n * RadialDistance round Center, hold
        # as many copies as fit at TangentialDistance, and never stack copies.
        self.rect.Placement = App.Placement(App.Vector(100, 0, 7), App.Rotation())
        self.doc.recompute()
        a = make_circular_array(self.rect, r_distance=50, tan_distance=25,
                                number=3, doc=self.doc)
        self.doc.recompute()
        rings = [p.Base for p in a.PlacementList[1:]]
        radii = sorted({round(math.hypot(b.x, b.y), 6) for b in rings})
        self.assertEqual(radii, [50.0, 100.0])
        self.assertEqual(sum(1 for b in rings if round(math.hypot(b.x, b.y), 6) == 50), 12)
        self.assertEqual(sum(1 for b in rings if round(math.hypot(b.x, b.y), 6) == 100), 25)
        self.assertEqual(a.Count, 1 + 12 + 25)
        keys = {(round(b.x, 6), round(b.y, 6)) for b in rings}
        self.assertEqual(len(keys), len(rings), "copies stacked on one point")
        for b in rings:
            self.assertAlmostEqual(b.z, 7.0, places=9)

    def test_a_zero_tangential_distance_adds_no_rings_instead_of_crashing(self):
        a = make_circular_array(self.rect, r_distance=50, tan_distance=25,
                                number=3, doc=self.doc)
        self.doc.recompute()
        a.TangentialDistance = 0
        self.doc.recompute()
        self.assertEqual(a.Count, 1)
        self.assertEqual(len(a.Shape.Children), 1)

    def test_a_ring_too_tight_to_hold_a_copy_is_skipped(self):
        a = make_circular_array(self.rect, r_distance=50, tan_distance=100000,
                                number=3, doc=self.doc)
        self.assertEqual(a.Count, 1)


def world(arr):
    """Where each copy really is: the array's own placement on top of each element's."""
    return [arr.Placement.multiply(p) for p in arr.PlacementList]


class TestArrayFollowsItsInputs(unittest.TestCase):
    """After any recompute the derived state describes the current inputs,
    and a selection moves each copy by the transformation exactly once."""

    def setUp(self):
        self.doc = App.newDocument("test")
        App.ActiveDocument = self.doc
        self.box = make_rectangle(10, 5, doc=self.doc)
        self.arr = make_ortho_array(self.box, v_x=App.Vector(20, 0, 0),
                                    v_y=App.Vector(0, 20, 0), n_x=3, n_y=1, n_z=1,
                                    doc=self.doc)
        self.doc.recompute()

    def world_x(self):
        return sorted(round(p.Base.x, 6) for p in world(self.arr))

    def test_the_array_rebuilds_when_its_base_moved_in_the_same_recompute_as_itself(self):
        self.box.Placement = App.Placement(App.Vector(100, 0, 0), App.Rotation())
        self.arr.Placement = App.Placement(App.Vector(0, 50, 0), App.Rotation())
        self.doc.recompute()
        self.assertEqual(positions(self.arr), [(100, 0, 0), (120, 0, 0), (140, 0, 0)])

    def test_moving_base_and_array_together_moves_the_copies_once(self):
        move([self.box, self.arr], App.Vector(100, 0, 0))
        self.doc.recompute()
        self.assertEqual(self.world_x(), [100, 120, 140])

    def test_rotating_base_and_array_together_turns_the_copies_once(self):
        rotate([self.box, self.arr], 90)
        self.doc.recompute()
        got = sorted((round(p.Base.x, 6) + 0.0, round(p.Base.y, 6)) for p in world(self.arr))
        self.assertEqual(got, [(0.0, 0.0), (0.0, 20.0), (0.0, 40.0)])
        for p in world(self.arr):
            self.assertAlmostEqual(math.degrees(p.Rotation.Angle), 90.0, places=6)

    def test_moving_the_base_alone_still_moves_the_copies(self):
        move(self.box, App.Vector(100, 0, 0))
        self.doc.recompute()
        self.assertEqual(self.world_x(), [100, 120, 140])

    def test_copying_base_and_array_keeps_both(self):
        made = move([self.box, self.arr], App.Vector(1, 0, 0), copy=True)
        self.assertEqual(len(made), 2)

    def test_a_base_shared_with_an_unselected_array_is_still_moved(self):
        # The base can only be left out when EVERY array built on it moves
        # instead; otherwise the selected base, and the other array, stay put.
        other = make_ortho_array(self.box, v_x=App.Vector(0, 30, 0),
                                 v_y=App.Vector(0, 20, 0), n_x=2, n_y=1, n_z=1,
                                 doc=self.doc)
        self.doc.recompute()
        move([self.arr, self.box], App.Vector(10, 0, 0))
        self.doc.recompute()
        self.assertTrue(self.box.Placement.Base.isEqual(App.Vector(10, 0, 0), 1e-9))
        self.assertTrue(world(other)[0].Base.isEqual(App.Vector(10, 0, 0), 1e-9))
        # ...and the selected array, which follows its base, moves once, not twice
        self.assertEqual(self.world_x(), [10, 30, 50])

    def test_a_base_whose_every_array_is_selected_is_left_to_them(self):
        other = make_ortho_array(self.box, v_x=App.Vector(0, 30, 0),
                                 v_y=App.Vector(0, 20, 0), n_x=2, n_y=1, n_z=1,
                                 doc=self.doc)
        self.doc.recompute()
        move([self.arr, other, self.box], App.Vector(10, 0, 0))
        self.doc.recompute()
        self.assertEqual(self.world_x(), [10, 30, 50])
        self.assertTrue(world(other)[0].Base.isEqual(App.Vector(10, 0, 0), 1e-9))

    def test_an_array_of_an_array_moves_once_when_their_shared_base_must_move(self):
        # a2 is built on a1, a1 on the box, and an unselected a3 also uses the
        # box: the box has to move, a1 follows it, and a2 follows a1 -- so a2
        # must not ALSO move itself.
        a2 = make_ortho_array(self.arr, v_x=App.Vector(0, 100, 0), v_y=App.Vector(0, 20, 0),
                              n_x=2, n_y=1, n_z=1, doc=self.doc)
        a3 = make_ortho_array(self.box, n_x=2, n_y=1, n_z=1, doc=self.doc)
        self.doc.recompute()
        before = sorted(round(p.x, 6) for p in a2.Shape.Points)
        move([self.box, self.arr, a2], App.Vector(10, 0, 0))
        self.doc.recompute()
        after = sorted(round(p.x, 6) for p in a2.Shape.Points)
        self.assertEqual(after, [x + 10 for x in before])


class TestZeroElementArrays(unittest.TestCase):
    """A computed zero is an answer: an array that derives no elements says so,
    and its derived properties agree with the shape it shows."""

    def setUp(self):
        self.doc = App.newDocument("test")
        App.ActiveDocument = self.doc
        self.rect = make_rectangle(10, 5, doc=self.doc)
        self.rect.Placement = App.Placement(App.Vector(100, 0, 0), App.Rotation())
        self.doc.recompute()

    def assertElements(self, arr, n):
        self.assertEqual(arr.Count, n)
        self.assertEqual(len(arr.PlacementList), n)
        self.assertEqual(len(arr.Shape.Children), n)

    def test_a_zero_count_in_any_direction_means_no_elements(self):
        a = make_ortho_array(self.rect, n_x=3, n_y=1, n_z=1, doc=self.doc)
        self.doc.recompute()
        a.NumberX = 0
        self.doc.recompute()
        self.assertElements(a, 0)
        a.NumberX = 2
        self.doc.recompute()
        self.assertElements(a, 2)

    def test_an_array_with_no_base_has_no_elements(self):
        a = make_ortho_array(self.rect, n_x=3, n_y=1, n_z=1, doc=self.doc)
        self.doc.recompute()
        a.Base = None
        self.doc.recompute()
        self.assertElements(a, 0)

    def test_a_polar_array_of_zero_has_no_elements(self):
        a = make_polar_array(self.rect, number=4, angle=360, doc=self.doc)
        self.doc.recompute()
        a.NumberPolar = 0
        self.doc.recompute()
        self.assertElements(a, 0)

    def test_a_negative_number_is_treated_as_zero(self):
        a = make_polar_array(self.rect, number=4, angle=360, doc=self.doc)
        self.doc.recompute()
        a.NumberPolar = -2
        self.doc.recompute()
        self.assertElements(a, 0)

    def test_a_polar_array_of_one_over_a_partial_sweep_is_just_the_base(self):
        a = make_polar_array(self.rect, number=1, angle=180, doc=self.doc)
        self.doc.recompute()
        self.assertElements(a, 1)
        self.assertTrue(a.PlacementList[0].isSame(self.rect.Placement, 1e-9))

    def test_a_circular_array_of_zero_circles_has_no_elements(self):
        a = make_circular_array(self.rect, r_distance=50, tan_distance=25,
                                number=3, doc=self.doc)
        self.doc.recompute()
        a.NumberCircles = 0
        self.doc.recompute()
        self.assertElements(a, 0)


if __name__ == "__main__":
    unittest.main()
