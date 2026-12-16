"""Lighting and putting out light sources."""

import re

from evennia import CmdSet, create_object

from commands.command import Command
from world.equipment.commands.carry import CarryCommand, carried_containers
from world.geography import proximity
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


class CmdLight(CarryCommand):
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
        if not self.within_reach(item):
            return
        if not hasattr(item, "light"):
            return caller.msg(f"You can't light {self.get_display_name(item)}.")
        if item.light.is_lit:
            return caller.msg(f"{self.get_display_name(item)} is already lit.")
        if item.light.fuel <= 0:
            return caller.msg(f"{self.get_display_name(item)} is burnt out.")
        if not has_fire(caller):
            return caller.msg("You have nothing to light it with.")
        if caller.held_items.is_holdable(item) and not self.ready_in_hand(item, allow_floor=True):
            return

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
        if not self.within_reach(item):
            return
        if not hasattr(item, "light") or not item.light.is_lit:
            return caller.msg(f"{self.get_display_name(item)} is not lit.")

        item.light.extinguish()
        self.send_room_message("$You() $conj(put) out $obj(item).", mapping={"item": item})


def is_firewood(obj) -> bool:
    return obj.tags.has("firewood", category="light")


def find_firewood(caller, name=""):
    """Firewood in hand first, then in what you carry (a backpack), then on the ground."""
    packed = [obj for container in carried_containers(caller) for obj in container.contents]
    candidates = (
        list(caller.contents) + packed + [obj for obj in caller.location.contents if proximity.together(caller, obj)]
    )
    if name:
        found = caller.quiet_search(name, candidates=candidates)
        return found if found and is_firewood(found) else None
    return next((obj for obj in candidates if is_firewood(obj)), None)


class CmdBuildFire(Command):
    """Build a campfire from firewood and light it.

    Usage:
      build fire
      make fire

    You need firewood and something to light it with.
    """

    key = "build fire"
    aliases = ["make fire", "build campfire", "make campfire"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        if any(obj.is_typeclass("typeclasses.light.Campfire", exact=False) for obj in caller.location.contents):
            return caller.msg("There is already a fire here.")

        wood = find_firewood(caller)
        if not wood:
            return caller.msg("You need firewood.")
        if not has_fire(caller):
            return caller.msg("You have nothing to light it with.")

        fire = create_object("typeclasses.light.Campfire", key="campfire", location=caller.location)
        proximity.join([fire], caller)
        fire.kindle(wood.fuel_value)
        wood.delete()
        self.send_room_message("$You() $conj(build) a campfire and $conj(light) it.")


class CmdFeed(Command):
    """Add firewood to a fire.

    Usage:
      feed <fire>
      feed <fire> with <firewood>

    A piece burns in flames for half an hour. Left alone, a fire dies down to
    embers that glow and warm for twice as long as the flames burnt (up to six
    hours); feeding the embers brings the flames back.
    """

    key = "feed"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        parts = re.split(r"\s+with\s+", self.args.strip(), maxsplit=1)
        fire_name = parts[0]
        wood_name = parts[1] if len(parts) > 1 else ""

        if not fire_name:
            return caller.msg("Feed what?")

        fire = caller.quiet_search(fire_name, candidates=caller.location.contents)
        if not fire or not fire.is_typeclass("typeclasses.light.Campfire", exact=False):
            return caller.msg(f"You don't see a fire called {fire_name}.")
        if not self.within_reach(fire):
            return

        wood = find_firewood(caller, wood_name)
        if not wood:
            return caller.msg("You have no firewood to add.")

        fire.light.add_fuel(wood.fuel_value)
        self.send_room_message("$You() $conj(add) $obj(wood) to the fire.", mapping={"wood": wood})
        wood.delete()


class LightCmdSet(CmdSet):
    key = "Light"

    def at_cmdset_creation(self):
        self.add(CmdLight())
        self.add(CmdExtinguish())
        self.add(CmdBuildFire())
        self.add(CmdFeed())
