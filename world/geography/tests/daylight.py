"""Out in the land, tests run at noon on a clear summer day, whatever the clock says, with
people who miss nothing and never fall."""

from unittest.mock import patch

NOON_LIGHT = 100


def keep_daylight(testcase) -> None:
    for patcher in (
        patch("world.gameclock.sunlight_level", return_value=NOON_LIGHT),
        patch("world.moon.moonlight_level", return_value=0),
        patch("world.climate.weather.held", return_value="clear"),
        patch("world.climate.seasons.season", return_value="summer"),
        patch("world.geography.noticing.UNTRAINED", 10.0),
        patch("world.health.accidents.fall_chance", return_value=0.0),
    ):
        patcher.start()
        testcase.addCleanup(patcher.stop)
