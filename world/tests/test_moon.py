"""The moon's phase, height and light."""

from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaCommandTest, EvenniaTestCase

from world import ingame_time, moon
from world.gameclock import GameDateTime
from world.geography.commands import CmdLook
from world.geography.lattice import Hex, region_center
from world.geography.places import ensure_area
from world.geography.worldmap import seed_starter_map


def at(day, hour, minute=0):
    return GameDateTime(1, 1, day, hour, minute, 0)


class TestMoon(EvenniaTestCase):
    def test_phases_through_the_month(self):
        self.assertEqual(moon.describe_moon(at(1, 12)), "a new moon")
        self.assertEqual(moon.describe_moon(at(5, 12)), "a thin crescent moon")
        self.assertEqual(moon.describe_moon(at(8, 12)), "a half moon")
        self.assertEqual(moon.describe_moon(at(16, 0)), "a full moon")
        self.assertEqual(moon.describe_moon(at(30, 23)), "a new moon")

    def test_a_full_moon_is_up_all_night_and_lights_it(self):
        self.assertGreaterEqual(moon.moonlight_level(at(16, 22)), 20)
        self.assertGreaterEqual(moon.moonlight_level(at(17, 3)), 20)
        self.assertEqual(moon.moonlight_level(at(16, 12)), 0)

    def test_the_rest_of_the_month_is_dark(self):
        self.assertLess(moon.moonlight_level(at(1, 23)), 20)
        self.assertLess(moon.moonlight_level(at(8, 21)), 20)

    def test_a_waning_moon_rises_late(self):
        self.assertFalse(moon.moon_is_seen(at(21, 20)))
        self.assertTrue(moon.moon_is_seen(at(22, 1)))


class TestTheMoonIsTold(EvenniaTestCase):
    def test_nightfall_under_a_full_moon(self):
        self.assertIn("a full moon lights", ingame_time.nightfall_text(ingame_time.NIGHTFALL, at(16, 19, 40)))
        self.assertEqual(ingame_time.nightfall_text(ingame_time.NIGHTFALL, at(2, 19, 40)), "Night falls.")

    def test_a_late_moon_lights_the_night(self):
        told = [
            ingame_time.moonlight_change(at(19, hour, minute).to_seconds(), at(19, hour, minute + 10).to_seconds())
            for hour in range(20, 24)
            for minute in range(0, 50, 10)
        ]
        self.assertEqual([text for text in told if text], ["The moon climbs, and the open land comes out of the dark."])

    def test_nothing_is_told_by_day(self):
        self.assertIsNone(ingame_time.moonlight_change(at(12, 13).to_seconds(), at(12, 16).to_seconds()))


class TestSeeingByMoonlight(EvenniaCommandTest):
    character_typeclass = "typeclasses.characters.Character"

    def setUp(self):
        super().setUp()
        seed_starter_map()
        self.plains = ensure_area(region_center(Hex(0, 0)))
        self.forest = ensure_area(region_center(Hex(1, -1)))

    def at_night(self, day):
        clock = patch("world.gameclock.now", return_value=at(day, 23))
        clock.start()
        self.addCleanup(clock.stop)

    def test_full_moon_shows_the_open_land_but_not_the_forest(self):
        self.at_night(16)
        self.char1.move_to(self.plains, quiet=True, move_type="teleport")
        self.assertTrue(self.char1.vision.can_see)
        self.call(CmdLook(), "north", "To the north,")
        self.char1.move_to(self.forest, quiet=True, move_type="teleport")
        self.assertFalse(self.char1.vision.can_see)

    def test_a_torch_does_not_show_the_next_mile(self):
        self.at_night(1)
        self.char1.move_to(self.plains, quiet=True, move_type="teleport")
        torch = create_object("typeclasses.light.Torch", key="torch", location=self.char1)
        torch.light.light()
        self.assertTrue(self.char1.vision.can_see)
        self.call(CmdLook(), "north", "It's too dark to see that far.")
