"""Tests for the time commands."""

from unittest.mock import patch

from django.test import override_settings
from evennia.utils import gametime
from evennia.utils.test_resources import EvenniaCommandTest

from commands.gametime import CmdDate, CmdTime, describe_date, estimate_time, ordinal
from commands.time import CmdSetDateTime, CmdSetTime
from world import gameclock
from world.gameclock import GameDateTime

UNITS = {
    "sec": 1,
    "min": 60,
    "hour": 3600,
    "day": 86400,
    "month": 86400 * 30,
    "year": 86400 * 30 * 12,
}
EPOCH = UNITS["year"] + 6 * UNITS["hour"]


@override_settings(TIME_UNITS=UNITS, TIME_FACTOR=6.0, TIME_GAME_EPOCH=EPOCH)
@patch("world.ingame_time.start_time_events")
class TestTimeCommands(EvenniaCommandTest):
    def setUp(self):
        super().setUp()
        self.original_offset = gametime.GAME_TIME_OFFSET
        runtime_patcher = patch("evennia.utils.gametime.runtime", return_value=1000.0)
        runtime_patcher.start()
        self.addCleanup(runtime_patcher.stop)

    def tearDown(self):
        gametime.GAME_TIME_OFFSET = self.original_offset
        super().tearDown()

    def test_setdatetime_shows_current_time(self, start_time_events):
        gameclock.set_now(GameDateTime(2, 3, 4, 5, 6, 7))
        self.call(CmdSetDateTime(), "", "It is Year 2, month 3, day 4, 05:06:07.")

    def test_setdatetime(self, start_time_events):
        self.call(CmdSetDateTime(), "3-12-30 21:15", "It is now Year 3, month 12, day 30, 21:15:00.")
        self.assertEqual(gameclock.now(), GameDateTime(3, 12, 30, 21, 15, 0))

    def test_setdatetime_rejects_invalid_dates(self, start_time_events):
        self.call(CmdSetDateTime(), "3-13-01 21:15", "Month must be between 1 and 12.")
        self.call(CmdSetDateTime(), "3-1-31 21:15", "Day must be between 1 and 30.")
        self.call(CmdSetDateTime(), "tomorrow", "Usage: @setdatetime")

    def test_settime_keeps_date(self, start_time_events):
        gameclock.set_now(GameDateTime(2, 3, 4, 5, 6, 7))
        self.call(CmdSetTime(), "22:00", "It is now Year 2, month 3, day 4, 22:00:00.")

    def test_settime_rejects_invalid_times(self, start_time_events):
        self.call(CmdSetTime(), "25:00", "Time must be between")
        self.call(CmdSetTime(), "noon", "Use HH:MM or HH:MM:SS.")
        self.call(CmdSetTime(), "", "Usage: @settime")

    def test_time_indoors(self, start_time_events):
        self.call(CmdTime(), "", "You can't see the sky from here.")

    def test_time_outdoors(self, start_time_events):
        self.room1.tags.add("external", category="environment")
        gameclock.set_time_of_day(12)
        self.call(CmdTime(), "", "The sun stands high overhead.")

    def test_time_with_time_keeping_skill(self, start_time_events):
        self.room1.tags.add("external", category="environment")
        self.char1.set_skill_level_label("time_keeping", "master")
        gameclock.set_time_of_day(12, 40)
        self.call(CmdTime(), "", "The sun stands high overhead.\nYou reckon it's about 12:30.")


class TestEstimateTime(EvenniaCommandTest):
    def test_precision_by_level(self):
        at = GameDateTime(1, 1, 1, 13, 50, 0)
        self.assertIsNone(estimate_time(at, "untrained"))
        self.assertEqual(estimate_time(at, "novice"), "You reckon it's about 14:00.")
        self.assertEqual(estimate_time(at, "journeyman"), "You reckon it's about 14:00.")
        self.assertEqual(estimate_time(at, "master"), "You reckon it's about 14:00.")
        self.assertEqual(estimate_time(GameDateTime(1, 1, 1, 13, 10, 0), "master"), "You reckon it's about 13:00.")
        self.assertEqual(estimate_time(GameDateTime(1, 1, 1, 23, 50, 0), "journeyman"), "You reckon it's about 00:00.")


class TestDate(EvenniaCommandTest):
    def test_ordinals(self):
        self.assertEqual(
            [ordinal(n) for n in (1, 2, 3, 4, 11, 12, 13, 21, 22, 30)],
            ["1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "22nd", "30th"],
        )

    def test_describe_date(self):
        self.assertEqual(
            describe_date(GameDateTime(1, 1, 12, 15, 46, 0)),
            "It is the 12th day of the 1st month, year 1: early spring.",
        )

    @patch("commands.gametime.gameclock.now", return_value=GameDateTime(2, 3, 21, 23, 0, 0))
    def test_date_command_works_indoors(self, now):
        self.call(CmdDate(), "", "It is the 21st day of the 3rd month, year 2: late spring.")
