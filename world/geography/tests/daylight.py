"""Out in the land, tests run at noon so the hour on the real clock doesn't matter."""

from unittest.mock import patch

NOON_LIGHT = 100


def keep_daylight(testcase) -> None:
    patcher = patch("world.gameclock.sunlight_level", return_value=NOON_LIGHT)
    patcher.start()
    testcase.addCleanup(patcher.stop)
