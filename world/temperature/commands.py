"""Builder tools for temperature."""

from commands.command import Command

from .ambient import DEFAULT_TEMPERATURE, ambient_temperature, heat_from_sources


class CmdTemperature(Command):
    """Show or set the air temperature here, with the numbers players never see.

    Usage:
      @temperature
      @temperature <celsius>

    Without an argument, shows this place's air temperature and your own body
    heat. With a number, sets the base temperature of the room (fires add to it).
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
            try:
                value = float(self.args.strip())
            except ValueError:
                return caller.msg("Usage: @temperature <celsius>")
            if not hasattr(room, "temperature"):
                return caller.msg("This place has no temperature of its own.")
            room.temperature = value
            caller.msg(f"Set the air of {self.get_display_name(room)} to {value:.1f} C.")

        lines = [
            f"Air: {ambient_temperature(room):.1f} C "
            f"(base {getattr(room, 'temperature', DEFAULT_TEMPERATURE):.1f} C, fires +{heat_from_sources(room):.1f} C)"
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
