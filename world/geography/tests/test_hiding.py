"""Taking cover, being noticed, and what gives you away."""

from unittest.mock import patch

from evennia.utils.test_resources import EvenniaCommandTest

from world.geography import proximity
from world.geography.lattice import Hex, region_center
from world.geography.places import ensure_area
from world.geography.speech import CmdHide, CmdShout
from world.geography.tests.daylight import keep_daylight
from world.geography.worldmap import seed_starter_map

UNSEEN, SEEN = 0.9999, 0.0


class TestHiding(EvenniaCommandTest):
    character_typeclass = "typeclasses.characters.Character"

    def setUp(self):
        super().setUp()
        keep_daylight(self)
        seed_starter_map()
        self.area = ensure_area(region_center(Hex(0, 0)))
        for char in (self.char1, self.char2):
            char.stop_metabolism()
            char.move_to(self.area, quiet=True)

    def hide(self, luck=UNSEEN):
        self.call(CmdHide(), "", "You look for cover.")
        with patch("world.geography.proximity.random.random", return_value=luck):
            self.char1.actions.current.finish_step()

    def test_out_of_sight(self):
        self.assertTrue(proximity.can_see(self.char2, self.char1))
        self.hide()
        self.assertFalse(proximity.can_see(self.char2, self.char1))
        self.assertNotIn("Char(", self.area.get_display_characters(self.char2))
        self.call(CmdHide(), "", "You are hiding already.")

    def test_seen_taking_cover(self):
        self.hide(luck=SEEN)
        self.assertTrue(proximity.can_see(self.char2, self.char1))

    def test_someone_who_looks_hard_finds_you(self):
        self.hide()
        with patch("world.geography.proximity.random.random", return_value=SEEN):
            self.assertIn(self.char1, proximity.look_about(self.char2))
        self.assertTrue(proximity.can_see(self.char2, self.char1))

    def test_skill_helps(self):
        self.char1.hidden = True
        plain = proximity.notice_chance(self.char2, self.char1)
        self.char1.set_skill_value("stealth", 3)
        self.assertLess(proximity.notice_chance(self.char2, self.char1), plain)

    def test_what_gives_you_away(self):
        self.hide()
        self.call(CmdShout(), "hey", "You come out of hiding.")
        self.assertFalse(self.char1.hidden)
        self.char1.hidden = True
        self.char1.move_to(self.room1, quiet=True)
        self.assertFalse(self.char1.hidden)
        self.char1.move_to(self.area, quiet=True)
        self.char1.hidden = True
        self.call(CmdHide(), "stop", "You come out of hiding.")
        self.call(CmdHide(), "stop", "You aren't hiding.")

    def test_nowhere_to_hide_indoors(self):
        self.char1.move_to(self.room1, quiet=True)
        self.call(CmdHide(), "", "There is nowhere to hide here.")
