"""Walking slowly, steadily or pressing on."""

from evennia.utils.test_resources import EvenniaCommandTest

from world.actions import Walk
from world.geography.lattice import Hex
from world.geography.pace import CmdPace
from world.geography.places import connect, ensure_area
from world.geography.worldmap import seed_starter_map


class TestPace(EvenniaCommandTest):
    character_typeclass = "typeclasses.characters.Character"

    def setUp(self):
        super().setUp()
        seed_starter_map()
        self.here = ensure_area(Hex(0, 0))
        self.way = connect(self.here, ensure_area(Hex(0, -1)))
        self.char1.stop_metabolism()
        self.char1.move_to(self.here, quiet=True)

    def walk(self, pace):
        """Seconds, strain and exertion of a mile at `pace`."""
        self.call(CmdPace(), pace)
        action = self.char1.actions.start(Walk, exit_id=self.way.id)
        return self.way.travel_seconds(self.char1), self.char1.movement_cost(2.0), action.exertion

    def test_the_faster_the_more_it_takes_out_of_you(self):
        slow, steady, forced = (self.walk(pace) for pace in ("slow", "steady", "forced"))
        self.assertGreater(slow[0], steady[0])
        self.assertGreater(steady[0], forced[0])
        for index in (1, 2):
            self.assertLess(slow[index], steady[index])
            self.assertLess(steady[index], forced[index])

    def test_slowly_you_notice_more_and_show_less(self):
        self.assertEqual(self.char1.game_seeking, 1.0)
        self.walk("slow")
        self.assertGreater(self.char1.game_seeking, 1.0)
        self.assertLess(self.char1.concealment, 1.0)

    def test_telling_and_choosing(self):
        self.call(CmdPace(), "", "You walk at a steady pace.")
        self.call(CmdPace(), "gallop", "Your pace can be slow, steady or forced.")
        self.call(CmdPace(), "f", "You press on hard")
