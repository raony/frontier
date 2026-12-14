"""Player command to read the time of day from the sky."""

from commands.command import Command
from world import gameclock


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
        level = caller.get_skill_level_label("time_keeping") if hasattr(caller, "get_skill_level_label") else None
        estimate = estimate_time(current, level)
        if estimate:
            lines.append(estimate)
        caller.msg("\n".join(lines))
