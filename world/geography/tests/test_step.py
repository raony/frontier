from evennia.utils.test_resources import EvenniaCommandTest

from world.actions import Walk
from world.geography.commands import CmdStep
from world.geography.lattice import Hex, region_center, step_name
from world.geography.places import area_at, connect, ensure_area
from world.geography.tests.daylight import keep_daylight
from world.geography.worldmap import seed_starter_map

START = region_center(Hex(0, 0))


class TestStep(EvenniaCommandTest):
    character_typeclass = "typeclasses.characters.Character"

    def setUp(self):
        super().setUp()
        keep_daylight(self)
        seed_starter_map()
        self.start = ensure_area(START)
        self.char1.move_to(self.start, quiet=True)

    def step(self, word, expected):
        return self.call(CmdStep(), word, expected)

    def test_a_step_into_unexplored_land(self):
        self.assertIsNone(area_at(START + Hex(0, -1)))
        self.step("north", "You head off north.")
        action = self.char1.actions.current
        self.assertIsInstance(action, Walk)
        action.finish_step()
        self.assertEqual(self.char1.location, area_at(START + Hex(0, -1)))
        self.assertIsNone(self.char1.actions.current)

    def test_says_how_long_the_step_will_take(self):
        told = self.call(CmdStep(), "north")
        self.assertIn("It will take about", told)

    def test_look_names_where_walked_ways_lead(self):
        self.step("north", "You head off north.")
        self.char1.actions.current.finish_step()
        north = self.char1.location
        exits = north.get_display_exits(self.char1)
        self.assertIn(f"south (to {self.start.key})", exits)
        self.char1.move_to(self.start, quiet=True)
        self.assertIn(f"north (to {north.key})", self.start.get_display_exits(self.char1))
        stranger = self.char2
        stranger.move_to(self.start, quiet=True)
        self.assertNotIn("(to", self.start.get_display_exits(stranger))

    def test_abbreviations_and_slanting_ways(self):
        self.step("ne", "You head off northeast.")
        self.char1.actions.current.finish_step()
        self.assertEqual(self.char1.location.cell, START + Hex(1, -1))

    def test_no_way_due_east_or_west(self):
        told = self.call(CmdStep(), "east")
        self.assertIn("There's no way due east from here; go", told)
        self.assertIn("northeast", told)
        self.assertIn("southeast", told)
        told = self.call(CmdStep(), "w")
        self.assertIn("There's no way due west from here; go", told)
        self.assertIsNone(self.char1.actions.current)

    def test_uses_the_way_if_there_is_one(self):
        north = ensure_area(START + Hex(0, -1))
        way = connect(self.start, north)
        self.step("n", "You head off north.")
        self.assertEqual(self.char1.actions.current.exit_id, way.id)

    def test_anything_else_is_not_a_command(self):
        self.step("dance", 'Command \'dance\' is not available.')

    def test_not_out_in_the_open(self):
        self.char1.move_to(self.room1, quiet=True)
        self.step("north", "You can't go that way.")

    def test_no_walking_into_the_sea(self):
        sea = region_center(Hex(-2, 1))
        for shore_cell in sea.neighbors():
            for land in shore_cell.neighbors():
                word = step_name(land, shore_cell)
                if word in ("east", "west") or ensure_area(land) is None or ensure_area(shore_cell) is not None:
                    continue
                self.char1.move_to(ensure_area(land), quiet=True)
                self.step(word, "You can't go that way.")
                return
        self.fail("no shore found")
