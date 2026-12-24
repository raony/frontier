"""Builder tools for temperature."""

from commands.command import Command

from .ambient import air_around, base_temperature, felt_temperature, heat_from_sources

from .thermal import wind_on


class CmdTemperature(Command):
    """Show or set the air temperature here, with the numbers players never see.

    Usage:
      @temperature
      @temperature <celsius>
      @temperature free

    Without an argument, shows this place's air temperature and your own body
    heat. With a number, sets the base temperature of the room (fires add to it) and
    keeps it there; `free` hands it back to the season and the weather.
    """

    key = "@temperature"
    aliases = ["@temp"]
    locks = "cmd:perm(Builder)"
    help_category = "Building"

    def func(self):
        caller = self.caller
        room = caller.location
        if not room:
            return caller.msg("You are nowhere.")

        if self.args.strip():
            word = self.args.strip().lower()
            try:
                value = None if word == "free" else float(word)
            except ValueError:
                return caller.msg("Usage: @temperature <celsius>, or @temperature free")
            if not hasattr(room, "air"):
                return caller.msg("This place has no temperature of its own.")
            room.air = value
            caller.msg(f"Set the air of {self.get_display_name(room)} to {room.air:.1f} C.")

        lines = [
            f"Air: {air_around(caller):.1f} C "
            f"(base {base_temperature(room):.1f} C, fires +{heat_from_sources(room, caller):.1f} C), "
            f"feels like {felt_temperature(caller):.1f} C, wind {wind_on(caller):.1f} m/s"
        ]
        thermal = getattr(caller, "thermal", None)
        if thermal is not None:
            low, high = thermal.band
            lines.append(
                f"You: core {thermal.core:.2f} C, insulation {thermal.insulation:.2f} clo, "
                f"{thermal.activity}, comfortable at {thermal.comfort:.1f} C (copes {low:.1f} to {high:.1f} C)"
            )
        health = getattr(caller, "health", None)
        if health is not None:
            conditions = [f"{condition.name} ({stage.key})" for condition, stage, _part in health.active()]
            lines.append(f"Conditions: {', '.join(conditions) or 'none'}")
        caller.msg("\n".join(lines))
