"""Tests for the in-game clock."""

from unittest.mock import patch

from django.test import override_settings
from evennia.server.models import ServerConfig
from evennia.utils import gametime
from evennia.utils.test_resources import EvenniaTest, EvenniaTestCase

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
class TestGameDateTime(EvenniaTestCase):
    def test_epoch_is_first_morning_of_year_one(self):
        self.assertEqual(GameDateTime.from_seconds(EPOCH), GameDateTime(1, 1, 1, 6, 0, 0))

    def test_round_trip(self):
        moment = GameDateTime(3, 12, 30, 23, 59, 59)
        self.assertEqual(GameDateTime.from_seconds(moment.to_seconds()), moment)

    def test_days_roll_into_months(self):
        self.assertEqual(GameDateTime.from_seconds(EPOCH + 30 * UNITS["day"]), GameDateTime(1, 2, 1, 6, 0, 0))

    def test_validate_rejects_out_of_range_values(self):
        for invalid in (
            GameDateTime(1, 13, 1, 0, 0, 0),
            GameDateTime(1, 1, 31, 0, 0, 0),
            GameDateTime(1, 0, 1, 0, 0, 0),
            GameDateTime(1, 1, 1, 24, 0, 0),
            GameDateTime(1, 1, 1, 0, 60, 0),
        ):
            with self.assertRaises(ValueError):
                invalid.validate()

    def test_str(self):
        self.assertEqual(str(GameDateTime(2, 3, 4, 5, 6, 7)), "Year 2, month 3, day 4, 05:06:07")


@override_settings(TIME_UNITS=UNITS)
class TestSunlight(EvenniaTestCase):
    def at(self, hour, minute=0):
        return GameDateTime(1, 1, 1, hour, minute, 0)

    def test_night_is_dark(self):
        self.assertEqual(gameclock.sunlight_level(self.at(2)), 0)
        self.assertEqual(gameclock.sunlight_level(self.at(4, 59)), 0)
        self.assertEqual(gameclock.sunlight_level(self.at(20)), 0)
        self.assertEqual(gameclock.sunlight_level(self.at(23)), 0)

    def test_day_is_bright(self):
        self.assertEqual(gameclock.sunlight_level(self.at(7)), 100)
        self.assertEqual(gameclock.sunlight_level(self.at(12)), 100)
        self.assertEqual(gameclock.sunlight_level(self.at(17, 59)), 100)

    def test_dawn_and_dusk_ramp(self):
        self.assertEqual(gameclock.sunlight_level(self.at(6)), 50)
        self.assertEqual(gameclock.sunlight_level(self.at(19)), 50)
        self.assertEqual(gameclock.sunlight_level(self.at(5, 30)), 25)

    def test_describe_sun(self):
        self.assertEqual(gameclock.describe_sun(self.at(3)), "The sun is below the horizon.")
        self.assertEqual(gameclock.describe_sun(self.at(6)), "The sun is rising over the eastern horizon.")
        self.assertEqual(gameclock.describe_sun(self.at(12)), "The sun stands high overhead.")
        self.assertEqual(gameclock.describe_sun(self.at(19)), "The sun is setting beyond the western horizon.")


@override_settings(TIME_UNITS=UNITS, TIME_FACTOR=6.0, TIME_GAME_EPOCH=EPOCH)
@patch("world.ingame_time.start_time_events")
class TestSettingTheClock(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.original_offset = gametime.GAME_TIME_OFFSET
        self.runtime = 1000.0
        runtime_patcher = patch("evennia.utils.gametime.runtime", side_effect=lambda: self.runtime)
        runtime_patcher.start()
        self.addCleanup(runtime_patcher.stop)
        gametime.GAME_TIME_OFFSET = 0

    def tearDown(self):
        gametime.GAME_TIME_OFFSET = self.original_offset
        super().tearDown()

    def test_now_follows_runtime_times_factor(self, start_time_events):
        self.assertEqual(gameclock.now(), GameDateTime.from_seconds(EPOCH + 6000))

    def test_set_now(self, start_time_events):
        target = GameDateTime(5, 6, 7, 8, 9, 10)
        gameclock.set_now(target)
        self.assertEqual(gameclock.now(), target)
        start_time_events.assert_called_once()

    def test_clock_keeps_running_after_set(self, start_time_events):
        gameclock.set_now(GameDateTime(5, 6, 7, 8, 0, 0))
        self.runtime += 600
        self.assertEqual(gameclock.now(), GameDateTime(5, 6, 7, 9, 0, 0))

    def test_offset_is_persisted(self, start_time_events):
        gameclock.set_now(GameDateTime(5, 6, 7, 8, 0, 0))
        self.assertEqual(ServerConfig.objects.conf("gametime_offset"), gametime.GAME_TIME_OFFSET)

    def test_clock_can_move_backwards(self, start_time_events):
        gameclock.set_now(GameDateTime(9, 1, 1, 0, 0, 0))
        gameclock.set_now(GameDateTime(2, 1, 1, 0, 0, 0))
        self.assertEqual(gameclock.now(), GameDateTime(2, 1, 1, 0, 0, 0))

    def test_set_time_of_day_keeps_date(self, start_time_events):
        gameclock.set_now(GameDateTime(5, 6, 7, 8, 0, 0))
        gameclock.set_time_of_day(21, 30)
        self.assertEqual(gameclock.now(), GameDateTime(5, 6, 7, 21, 30, 0))

    def test_invalid_target_is_rejected(self, start_time_events):
        before = gameclock.now()
        with self.assertRaises(ValueError):
            gameclock.set_now(GameDateTime(1, 13, 1, 0, 0, 0))
        self.assertEqual(gameclock.now(), before)


class TestDescribeSpan(EvenniaTestCase):
    def test_rough_lengths_of_time(self):
        cases = {
            3 * 60: "about 5 minutes",
            24 * 60: "about 25 minutes",
            50 * 60: "about 50 minutes",
            58 * 60: "about an hour",
            95 * 60: "about an hour and a half",
            2 * 3600: "about 2 hours",
            2.6 * 3600: "about 2 and a half hours",
        }
        for seconds, words in cases.items():
            self.assertEqual(gameclock.describe_span(seconds), words)

    @override_settings(TIME_FACTOR=6)
    def test_real_time_in_brackets(self):
        cases = {
            3 * 60: "30 s",
            25 * 60: "4 min",
            4 * 3600: "40 min",
            10 * 3600: "1 h 40 min",
            12 * 3600: "2 h",
        }
        for seconds, words in cases.items():
            self.assertEqual(gameclock.describe_real(seconds), words)
        self.assertEqual(gameclock.describe_span_and_real(4 * 3600), "about 4 hours (40 min real time)")


class TestParseSpan(EvenniaTestCase):
    def test_hours_and_minutes(self):
        self.assertEqual(gameclock.parse_span("4h"), 4 * 3600)
        self.assertEqual(gameclock.parse_span("for 1.5 hours"), 1.5 * 3600)
        self.assertEqual(gameclock.parse_span("90m"), 90 * 60)
        self.assertEqual(gameclock.parse_span("30 minutes"), 30 * 60)
        self.assertIsNone(gameclock.parse_span("berries"))
        self.assertIsNone(gameclock.parse_span(""))


class TestSplitSpan(EvenniaTestCase):
    def setUp(self):
        clock = patch("world.gameclock.now_seconds", return_value=5 * 86400 + 15 * 3600)
        clock.start()
        self.addCleanup(clock.stop)

    def test_takes_the_time_off_the_end(self):
        self.assertEqual(gameclock.split_span("for firewood 2h"), ("for firewood", 7200))
        self.assertEqual(gameclock.split_span("for firewood for 90 minutes"), ("for firewood", 5400))
        self.assertEqual(gameclock.split_span("4h"), ("", 14400))
        self.assertEqual(gameclock.split_span("for firewood"), ("for firewood", None))
        self.assertEqual(gameclock.split_span(""), ("", None))

    def test_until_a_moment_of_the_day(self):
        self.assertEqual(gameclock.split_span("until dusk"), ("", 4 * 3600))
        self.assertEqual(gameclock.split_span("for wood until sunrise"), ("for wood", 15 * 3600))
        self.assertEqual(gameclock.split_span("until I drop"), ("until I drop", None))
