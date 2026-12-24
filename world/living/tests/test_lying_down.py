"""Resting and sleeping for a set time."""

from unittest.mock import patch

from evennia.utils.test_resources import EvenniaCommandTest

from world.living.commands.rest import CmdRest
from world.living.commands.sleep import CmdSleep


class TestLyingDownForAWhile(EvenniaCommandTest):
    character_typeclass = "typeclasses.characters.Character"

    def setUp(self):
        super().setUp()
        self.char1.stop_metabolism()
        clock = patch("world.gameclock.now_seconds", return_value=0.0)
        self.now = clock.start()
        self.addCleanup(clock.stop)

    def tick_at(self, hours):
        self.now.return_value = hours * 3600
        self.char1.metabolism_tick(0.01)

    def test_rest_for_a_while_then_get_up(self):
        self.call(CmdRest(), "2h", "You lie down to rest.|You mean to rest for about 2 hours (20 min real time).")
        self.tick_at(1.5)
        self.assertTrue(self.char1.is_resting)
        self.tick_at(2)
        self.assertFalse(self.char1.is_resting)

    def test_already_resting_you_can_still_set_a_time(self):
        self.call(CmdRest(), "", "You lie down to rest.")
        self.call(CmdRest(), "", "You are already resting.")
        self.call(CmdRest(), "1h", "You mean to rest for about an hour")

    def test_getting_up_early_forgets_the_time(self):
        self.call(CmdRest(), "1h", "You lie down")
        self.char1.stop_resting()
        self.char1.start_resting()
        self.tick_at(3)
        self.assertTrue(self.char1.is_resting)

    def test_sleep_until_a_time(self):
        self.char1.sleep.value = 20
        self.call(CmdSleep(), "6h", "You mean to sleep for about 6 hours (1 h real time).")
        self.assertTrue(self.char1.is_asleep)
        self.tick_at(6)
        self.assertFalse(self.char1.is_asleep)
        self.assertFalse(self.char1.is_resting)

    def test_nonsense_times(self):
        self.call(CmdRest(), "a bit", "Rest for how long?")
        self.call(CmdSleep(), "forever", "Sleep for how long?")
        self.call(CmdRest(), "3000h", "You can't plan that far ahead")
