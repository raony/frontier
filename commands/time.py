"""Builder commands to inspect and set the in-game clock."""

from __future__ import annotations

import re

from evennia.commands.default.system import CmdTime as EvenniaCmdTime

from commands.command import Command
from world import gameclock

TIME_RE = re.compile(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?$")
DATE_RE = re.compile(r"^(\d+)-(\d{1,2})-(\d{1,2})$")


def parse_time(text: str) -> tuple[int, int, int]:
    match = TIME_RE.match(text.strip())
    if not match:
        raise ValueError("Use HH:MM or HH:MM:SS.")
    hour, minute, second = match.groups()
    return int(hour), int(minute), int(second or 0)


class CmdSetDateTime(Command):
    """Show or set the in-game date and time.

    Usage:
      @setdatetime
      @setdatetime <year>-<month>-<day> <HH:MM[:SS]>

    Months and days start at 1. The calendar has 12 months of 30 days.

    Examples:
      @setdatetime 1-3-15 06:00
    """

    key = "@setdatetime"
    locks = "cmd:perm(Builder)"
    help_category = "Building"

    def func(self):
        caller = self.caller
        args = self.args.strip()

        if not args:
            return caller.msg(f"It is {gameclock.now()}.")

        parts = args.split()
        date_match = DATE_RE.match(parts[0])
        if len(parts) != 2 or not date_match:
            return caller.msg("Usage: @setdatetime <year>-<month>-<day> <HH:MM[:SS]>")

        try:
            hour, minute, second = parse_time(parts[1])
            year, month, day = (int(value) for value in date_match.groups())
            gameclock.set_now(gameclock.GameDateTime(year, month, day, hour, minute, second))
        except ValueError as err:
            return caller.msg(str(err))

        caller.msg(f"It is now {gameclock.now()}.")


class CmdSetTime(Command):
    """Set the in-game time of day, keeping the current date.

    Usage:
      @settime <HH:MM[:SS]>

    Examples:
      @settime 05:30
    """

    key = "@settime"
    locks = "cmd:perm(Builder)"
    help_category = "Building"

    def func(self):
        caller = self.caller

        if not self.args.strip():
            return caller.msg("Usage: @settime <HH:MM[:SS]>")

        try:
            gameclock.set_time_of_day(*parse_time(self.args))
        except ValueError as err:
            return caller.msg(str(err))

        caller.msg(f"It is now {gameclock.now()}.")


class CmdUptime(EvenniaCmdTime):
    """Show server uptime and the raw game time statistics.

    Usage:
      @uptime
    """

    key = "@uptime"
    aliases = []
    locks = "cmd:perm(Builder)"
