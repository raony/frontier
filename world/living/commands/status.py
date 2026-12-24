"""Status command to display survival need levels in text form."""

from commands.command import Command
from world.temperature import describe_air


class CmdStatus(Command):
    """Show your current condition without revealing exact numbers.

    Usage:
      status

    Hunger, thirst, tiredness (the strain of effort), sleep, your load, the
    air, and what ails you.
    """

    key = "status"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller

        if not hasattr(caller, "hunger"):
            caller.msg("You don't have needs to report.")
            return

        lines = [
            "You check your condition:",
            f"  Hunger: {self.need(caller.hunger)}",
            f"  Thirst: {self.need(caller.thirst)}",
            f"  Tiredness: {caller.tiredness.label}",
            f"  Sleep: {caller.sleep.label}",
        ]
        if caller.is_asleep:
            lines.append("  You are asleep.")
        if hasattr(caller, "burden"):
            lines.append(f"  Load: {caller.burden.label}")
        if hasattr(caller, "thermal"):
            lines.append(f"  Air: {describe_air(caller.thermal.ambient)}, and you feel {caller.thermal.feeling}")
        if hasattr(caller, "wet") and caller.wet.label:
            lines.append(f"  {caller.wet.label}")
        if hasattr(caller, "health"):
            lines.extend(f"  {label}" for label in caller.health.labels())
        caller.msg("\n".join(lines))

    @staticmethod
    def need(handler) -> str:
        sign = handler.sign
        return f"{handler.label}, though {sign}" if sign else handler.label
