"""Status command to display survival need levels in text form."""

from commands.command import Command
from world.temperature import describe_air


class CmdStatus(Command):
    """Show your current condition without revealing exact numbers.

    Displays text labels for hunger, thirst, and tiredness.
    """

    key = "status"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller

        if not hasattr(caller, "hunger"):
            caller.msg("You don't have needs to report.")
            return

        hunger_label = caller.hunger.status() or "sated"
        thirst_label = caller.thirst.status() or "quenched"
        tired_label = caller.tiredness.status() or "rested"

        lines = [
            "You check your condition:",
            f"  Hunger: {hunger_label}",
            f"  Thirst: {thirst_label}",
            f"  Tiredness: {tired_label}",
        ]
        if hasattr(caller, "burden"):
            lines.append(f"  Load: {caller.burden.label}")
        if hasattr(caller, "thermal"):
            lines.append(f"  Air: {describe_air(caller.thermal.ambient)}, and you feel {caller.thermal.feeling}")
        if hasattr(caller, "health"):
            lines.extend(f"  {label}" for label in caller.health.labels())
        caller.msg("\n".join(lines))
