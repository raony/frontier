"""Player commands to read the time of day from the sky and to tell the date."""

from commands.command import Command
from world import gameclock, moon


def estimate_time(at: gameclock.GameDateTime, level: str) -> str | None:
    """Return the time a character of `level` in time keeping would guess, or None."""
    minutes = at.hour * 60 + at.minute
    precision = {"novice": 120, "journeyman": 60, "master": 30}.get(level)
    if not precision:
        return None
    rounded = int(round(minutes / precision) * precision) % (24 * 60)
    hour, minute = divmod(rounded, 60)
    return f"You reckon it's about {hour:02}:{minute:02}."


class CmdTime(Command):
    """Look at the sky to tell the time of day.

    Usage:
      time

    Characters trained in time keeping can estimate the hour.
    """

    key = "time"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller

        if not caller.location or not caller.location.tags.has("external", category="environment"):
            return caller.msg("You can't see the sky from here.")

        current = gameclock.now()
        lines = [gameclock.describe_sun(current)]
        if moon.moon_is_seen(current):
            seen = moon.describe_moon(current)
            lines.append(f"{seen[0].upper()}{seen[1:]} is up.")
        elif gameclock.sunlight_level(current) == 0:
            lines.append("There is no moon in the sky.")
        level = caller.get_skill_level_label("time_keeping") if hasattr(caller, "get_skill_level_label") else None
        estimate = estimate_time(current, level)
        if estimate:
            lines.append(estimate)
        caller.msg("\n".join(lines))


def ordinal(number: int) -> str:
    """1st, 2nd, 3rd, 4th, 11th, 12th, 13th, 21st..."""
    if 10 <= number % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")
    return f"{number}{suffix}"


def describe_date(at: gameclock.GameDateTime) -> str:
    return f"It is the {ordinal(at.day)} day of the {ordinal(at.month)} month, year {at.year}."


class CmdDate(Command):
    """Tell the date: which day, month and year it is.

    Usage:
      date

    You keep count of the days even when you can't see the sky. To read
    the hour, use time.
    """

    key = "date"
    locks = "cmd:all()"

    def func(self):
        self.caller.msg(describe_date(gameclock.now()))
