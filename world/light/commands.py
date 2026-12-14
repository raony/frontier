"""Lighting and putting out light sources."""

from evennia import CmdSet

from commands.command import Command
from world.light.levels import emitted


def has_fire(caller) -> bool:
    """A firestarter in reach, or a flame already burning nearby."""
    nearby = list(caller.contents) + list(caller.location.contents)
    for obj in nearby:
        if obj.tags.has("firestarter", category="light") or emitted(obj) > 0:
            return True
        if hasattr(obj, "held_items"):
            if any(emitted(carried) > 0 for carried in obj.contents):
                return True
    return any(
        obj.tags.has("firestarter", category="light")
        for container in caller.contents
        for obj in container.contents
    )


class CmdLight(Command):
    """Light a torch, candle or other light source you hold.

    Usage:
      light <item>

    You need fire: a tinderbox, or another flame nearby.
    """

    key = "light"
    aliases = ["ignite"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        if not self.args.strip():
            return caller.msg("Light what?")

        item = caller.search_item(self.args.strip())
        if not item:
            return caller.msg(f"You don't see {self.args.strip()}.")
        if not hasattr(item, "light"):
            return caller.msg(f"You can't light {self.get_display_name(item)}.")
        if item not in caller.held_items.all:
            return caller.msg(f"You need to hold {self.get_display_name(item)} to light it.")
        if item.light.is_lit:
            return caller.msg(f"{self.get_display_name(item)} is already lit.")
        if item.light.fuel <= 0:
            return caller.msg(f"{self.get_display_name(item)} is burnt out.")
        if not has_fire(caller):
            return caller.msg("You have nothing to light it with.")

        item.light.light()
        self.send_room_message("$You() $conj(light) $obj(item).", mapping={"item": item})


class CmdExtinguish(Command):
    """Put out a light source.

    Usage:
      extinguish <item>
      douse <item>
    """

    key = "extinguish"
    aliases = ["douse"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        if not self.args.strip():
            return caller.msg("Extinguish what?")

        item = caller.search_item(self.args.strip())
        if not item:
            return caller.msg(f"You don't see {self.args.strip()}.")
        if not hasattr(item, "light") or not item.light.is_lit:
            return caller.msg(f"{self.get_display_name(item)} is not lit.")

        item.light.extinguish()
        self.send_room_message("$You() $conj(put) out $obj(item).", mapping={"item": item})


class LightCmdSet(CmdSet):
    key = "Light"

    def at_cmdset_creation(self):
        self.add(CmdLight())
        self.add(CmdExtinguish())
