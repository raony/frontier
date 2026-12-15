from django.test import SimpleTestCase

from world.geography.lattice import (
    Hex,
    angle_between,
    bearing,
    cell_position,
    compass_word,
    next_cell_along,
    region_cells,
    region_center,
    region_of,
    step_name,
)


class TestLattice(SimpleTestCase):
    def test_neighbouring_cells_are_a_mile_apart(self):
        origin = cell_position(Hex(0, 0))
        for cell in Hex(0, 0).neighbors():
            x, y = cell_position(cell)
            self.assertAlmostEqual(((x - origin[0]) ** 2 + (y - origin[1]) ** 2) ** 0.5, 1.0)

    def test_regions_are_seven_cells_and_tile_the_plane(self):
        seen = {}
        for q in range(-4, 5):
            for r in range(-4, 5):
                region = Hex(q, r)
                cells = region_cells(region)
                self.assertEqual(len(cells), 7)
                for cell in cells:
                    self.assertNotIn(cell, seen)
                    seen[cell] = region
                    self.assertEqual(region_of(cell), region)
        for q in range(-6, 7):
            for r in range(-6, 7):
                self.assertIn(Hex(q, r), seen)

    def test_neighbouring_regions_are_three_cells_apart(self):
        center = region_center(Hex(0, 0))
        for region in Hex(0, 0).neighbors():
            self.assertEqual(region_center(region).distance(center), 3)

    def test_compass(self):
        self.assertEqual(step_name(Hex(0, 0), Hex(0, -1)), "north")
        self.assertEqual(step_name(Hex(0, 0), Hex(0, 1)), "south")
        self.assertEqual(compass_word(100), "east")
        self.assertAlmostEqual(bearing((0, 0), (1, 0)), 90)
        self.assertEqual(angle_between(350, 10), 20)

    def test_walking_east_zigzags_but_keeps_course(self):
        start = current = Hex(0, 0)
        steps = []
        for _ in range(6):
            nxt = next_cell_along(start, current, 90)
            steps.append(step_name(current, nxt))
            current = nxt
        self.assertEqual(set(steps), {"northeast", "southeast"})
        x, y = cell_position(current)
        self.assertGreater(x, 5)
        self.assertLess(abs(y), 0.6)

    def test_walking_north_goes_straight(self):
        current = Hex(0, 0)
        for _ in range(3):
            current = next_cell_along(Hex(0, 0), current, 0)
        self.assertEqual(current, Hex(0, -3))
