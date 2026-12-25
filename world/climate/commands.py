"""Reading the weather, and holding it still for builders."""

from evennia import CmdSet

from commands.command import Command
from world.geography import proximity

from .weather import PRESETS, held, hold


class CmdWeather(Command):
    """Look up at the sky and see what the weather is doing.

    Usage:
      weather
    """

    key = "weather"
    aliases = ["sky"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        described = caller.location.describe_weather() if hasattr(caller.location, "describe_weather") else ""
        if not described:
            return caller.msg("You can't tell the weather from here.")
        if not proximity.can_look(caller):
            weather = caller.location.weather
            return caller.msg("It's too dark to see, but you feel the rain." if weather.falling else "It's too dark to see.")
        caller.msg(described)


class CmdSetWeather(Command):
    """Hold the weather still everywhere, or let it change again.

    Usage:
      @weather
      @weather <clear, cloudy, drizzle, rain, storm or windy>
      @weather free
    """

    key = "@weather"
    aliases = ["@wx"]
    locks = "cmd:perm(Builder)"
    help_category = "Building"

    def func(self):
        caller = self.caller
        word = self.args.strip().lower()
        if word == "free":
            hold(None)
        elif word in PRESETS:
            hold(word)
        elif word:
            return caller.msg(f"Usage: @weather <{', '.join(PRESETS)} or free>")
        lines = [f"The weather is held at '{held()}'." if held() else "The weather is free to change."]
        weather = getattr(caller.location, "weather", None)
        if weather is not None:
            lines.append(
                f"Here: {weather.temperature:.1f} C, clouds {weather.clouds:.0%}, rain {weather.rain:.1f} mm/h, "
                f"wind {weather.wind:.1f} m/s, snow on the ground {caller.location.snow:.0f} cm."
            )
        caller.msg("\n".join(lines))


class ClimateCmdSet(CmdSet):
    key = "climate"

    def at_cmdset_creation(self):
        self.add(CmdWeather())
        self.add(CmdSetWeather())
