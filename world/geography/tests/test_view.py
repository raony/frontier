from evennia import create_object
from evennia.utils.test_resources import EvenniaCommandTest, EvenniaTest

from world.geography.commands import CmdLook
from world.geography.lattice import Hex, region_cells, region_center
from world.geography.places import connect, ensure_area
from world.geography.view import cells_toward, view_toward
from world.geography.worldmap import seed_starter_map
from world.geography.tests.daylight import keep_daylight

START = region_center(Hex(0, 0))


class TestCellsToward(EvenniaTest):
    def test_north_and_south_see_one_cell(self):
        self.assertEqual(cells_toward(START, "north"), [START + Hex(0, -1)])
        self.assertEqual(cells_toward(START, "south"), [START + Hex(0, 1)])

    def test_diagonals_see_the_nearest_cell(self):
        self.assertEqual(cells_toward(START, "northeast"), [START + Hex(1, -1)])
        self.assertEqual(cells_toward(START, "southwest"), [START + Hex(-1, 1)])

    def test_east_and_west_fall_between_two_cells(self):
        self.assertEqual(set(cells_toward(START, "east")), {START + Hex(1, -1), START + Hex(1, 0)})
        self.assertEqual(set(cells_toward(START, "west")), {START + Hex(-1, 0), START + Hex(-1, 1)})


class TestViewToward(EvenniaTest):
    def setUp(self):
        super().setUp()
        keep_daylight(self)
        seed_starter_map()
        self.start = ensure_area(START)
        self.person = create_object("world.living.people.Person", key="looker", location=self.start)

    def test_same_land_both_ways_reads_as_one(self):
        self.assertTrue(view_toward(self.start, "east", self.person).startswith("To the east, the grass runs on, open and rolling."))

    def test_lands_farther_off_show_beyond_the_next_mile(self):
        self.assertEqual(
            view_toward(self.start, "north", self.person),
            "To the north, the grass runs on, open and rolling. Farther off, mountains rise.",
        )

    def test_a_region_centre_shows_its_feature(self):
        mountain_centre = region_center(Hex(0, -1))
        below = ensure_area(mountain_centre + Hex(0, 1))
        self.person.set_skill_value("wilderness", 1)
        self.assertIn("you can make out", view_toward(below, "north", self.person))

    def test_different_lands_are_told_apart(self):
        views = [view_toward(ensure_area(cell), "east", self.person) for cell in region_cells(Hex(0, 0))]
        split = [seen for seen in views if seen.startswith("To the east:")]
        self.assertTrue(split)
        self.assertIn("toward the northeast", split[0])
        self.assertIn("toward the southeast", split[0])

    def test_places_you_know_are_named(self):
        north = ensure_area(START + Hex(0, -1))
        connect(self.start, north).at_traverse(self.person, north)
        connect(north, self.start).at_traverse(self.person, self.start)
        self.assertIn(f"({north.key})", view_toward(self.start, "north", self.person))

    def test_forest_hides_the_view(self):
        forest = ensure_area(region_center(Hex(1, -1)))
        self.assertEqual(forest.biome_key, "forest")
        self.assertIn("The trees close in", view_toward(forest, "north", self.person))


class TestLookCommand(EvenniaCommandTest):
    character_typeclass = "world.living.people.Person"

    def setUp(self):
        super().setUp()
        keep_daylight(self)
        seed_starter_map()
        self.start = ensure_area(START)

    def test_look_a_direction_in_the_open(self):
        self.char1.move_to(self.start, quiet=True)
        self.call(CmdLook(), "n", "To the north,")

    def test_look_a_direction_indoors_falls_back(self):
        self.call(CmdLook(), "north", "Could not find 'north'.")

    def test_plain_look_still_works(self):
        self.char1.move_to(self.start, quiet=True)
        self.call(CmdLook(), "", self.start.key)

    def test_look_at_something(self):
        create_object("typeclasses.objects.Object", key="anvil", location=self.char1.location)
        self.char1.vision.light_threshold = 0
        self.assertIn("anvil", self.call(CmdLook(), "at anvil"))
