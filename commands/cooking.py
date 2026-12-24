"""Cooking, drying meat and boiling water."""

from evennia import CmdSet

from world.geography import proximity
from world.living import foods
from world.living.cooking import Boil, Cook, in_reach, suits

from .command import Command
from .spans import start_for


class CmdCook(Command):
    """Roast food over a fire.

    Usage:
      cook <food>          cook venison, cook mushrooms

    You need a fire burning right by you, flames or embers. Every piece of that
    food you carry or have lying by you gets done, four at a time, in about
    twenty minutes. Cooked meat is safe to eat, gives you more and keeps
    longer. The cooking skill keeps you from burning it.
    """

    key = "cook"
    aliases = ["roast"]
    locks = "cmd:all()"
    state = foods.COOKED
    nothing = "That doesn't need cooking."

    def func(self):
        caller = self.caller
        name = self.args.strip()
        if not name:
            return caller.msg(f"{self.key.capitalize()} what?")
        found = caller.search_item(name)
        if not found:
            return caller.msg(f"You don't have {name}.")
        if not self.within_reach(found):
            return
        piece = next((obj for obj in in_reach(caller) if obj.key == found.key and suits(self.state, obj)), None)
        if piece is None:
            return caller.msg(self.nothing)
        start_for(self, Cook, self.announcement(), None, {"food": piece}, food_key=piece.key, state=self.state)

    def announcement(self) -> str:
        return "$You() $conj(put) $you(food) over the fire."


class CmdDry(CmdCook):
    """Dry meat over a fire so that it keeps.

    Usage:
      dry <meat>           dry venison

    You need a fire burning right by you, and some six hours of game time for up
    to twelve pieces; have firewood by you and you keep the fire going yourself.
    Dried meat is light and keeps for months.
    """

    key = "dry"
    aliases = ["smoke"]
    state = foods.DRIED
    nothing = "Only meat can be dried."

    def announcement(self) -> str:
        return "$You() $conj(hang) $you(food) up to dry over the fire."


class CmdBoil(Command):
    """Boil the water in a pot or a skin, which makes foul water safe.

    Usage:
      boil <vessel>        boil pot, boil waterskin

    You need a fire burning right by you. A pot takes a quarter of an hour; a
    skin would burn, but with a stone by you to heat and drop in you can boil
    that too, in twice the time.
    """

    key = "boil"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        name = self.args.strip()
        if not name:
            return caller.msg("Boil what?")
        vessel = caller.search_item(name)
        if not vessel:
            return caller.msg(f"You don't see {name}.")
        if not proximity.together(caller, vessel):
            return caller.msg("It is too far away. Approach it first.")
        if not hasattr(vessel, "liquid"):
            return caller.msg("There is no water in it.")
        start_for(self, Boil, "$You() $conj(start) boiling the water in $you(vessel).", None, {"vessel": vessel}, vessel_id=vessel.id)


class CookingCmdSet(CmdSet):
    key = "cooking"

    def at_cmdset_creation(self):
        self.add(CmdCook())
        self.add(CmdDry())
        self.add(CmdBoil())
