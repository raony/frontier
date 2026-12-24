"""The year: its seasons, its warmth and the length of its days."""

import unittest

from world import gameclock
from world.climate import seasons
from world.gameclock import GameDateTime


def day(month, of_month=1, hour=12):
    return GameDateTime(1, month, of_month, hour, 0, 0)


class TestSeasons(unittest.TestCase):
    def test_the_year_starts_with_spring(self):
        names = [seasons.season(day(month)) for month in (1, 3, 4, 7, 10, 12)]
        self.assertEqual(names, ["spring", "spring", "summer", "autumn", "winter", "winter"])

    def test_described(self):
        self.assertEqual(seasons.describe_season(day(1)), "early spring")
        self.assertEqual(seasons.describe_season(day(5)), "midsummer")
        self.assertEqual(seasons.describe_season(day(8)), "mid-autumn")
        self.assertEqual(seasons.describe_season(day(12)), "late winter")

    def test_warmest_a_month_into_summer(self):
        self.assertAlmostEqual(seasons.warmth(day(5)), 1.0)
        self.assertAlmostEqual(seasons.warmth(day(11)), -1.0)
        self.assertGreater(seasons.warmth(day(3)), seasons.warmth(day(1)))


class TestDaylight(unittest.TestCase):
    def test_summer_days_are_long_and_winter_days_short(self):
        self.assertEqual(gameclock.sunlight_level(day(1, hour=4)), 0)
        self.assertGreater(gameclock.sunlight_level(day(4, hour=4)), 0)
        self.assertEqual(gameclock.sunlight_level(day(4, hour=19)), 100)
        self.assertEqual(gameclock.sunlight_level(day(10, hour=6)), 0)
        self.assertEqual(gameclock.sunlight_level(day(10, hour=18)), 0)
        self.assertEqual(gameclock.sunlight_level(day(10, hour=12)), 100)

    def test_the_moments_of_the_sun_shift_with_it(self):
        self.assertAlmostEqual(gameclock.sun_hour(6, day(4)), 4)
        self.assertAlmostEqual(gameclock.sun_hour(18, day(4)), 20)
        self.assertAlmostEqual(gameclock.sun_hour(18, day(10)), 16)
