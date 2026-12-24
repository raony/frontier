"""Hunting, butchering and making the simple tools for both."""

from evennia import CmdSet

from typeclasses.tools import Carcass
from world import gameclock
from world.actions import ActionFailed
from world.creatures.hunting import Butcher, Hunt, Stalk
from world.geography import proximity
from world.making import RECIPES, Make, find_recipe

from .command import Command
from .spans import start_for


class CmdHunt(Command):
    """Hunt for game, with a weapon in hand.

    Usage:
      hunt
      hunt <time>          keep at it for a while: hunt 4h, hunt until dusk
      hunt <animal>        go after an animal you see

    You look for tracks, stalk what you find and strike when close enough. A spear
    brings down deer and hares; a stone thrown well can kill a hare. The hunting skill,
    a keen eye and land rich in game all help, and skill grows with practice. Hunting
    for a while, you pack the small game you kill and stop at the first big one.
    """

    key = "hunt"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        rest, seconds = gameclock.split_span(self.args)
        if not rest:
            return start_for(self, Hunt, "$You() $conj(start) looking for game.", seconds)
        quarry = caller.search(rest)
        if not quarry:
            return
        if not getattr(quarry, "wild", False) or getattr(quarry, "is_dead", False):
            return caller.msg("That is no wild game.")
        start_for(self, Hunt, "$You() $conj(start) stalking $you(quarry).", None, {"quarry": quarry}, quarry_id=quarry.id)


class CmdStalk(Command):
    """Creep up to an animal without being noticed.

    Usage:
      stalk <animal>

    Slower than walking up to it, but far less likely to scare it off. The
    hunting skill helps.
    """

    key = "stalk"
    aliases = ["sneak"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        if not self.args.strip():
            return caller.msg("Stalk what?")
        target = caller.search(self.args.strip())
        if not target:
            return
        if not proximity.uses_spots(caller.location):
            return caller.msg("There is no room to stalk anything here.")
        start_for(self, Stalk, "$You() $conj(start) creeping up on $you(target).", None, {"target": target}, target_id=target.id)


class CmdButcher(Command):
    """Cut up a dead animal into meat and hide.

    Usage:
      butcher <carcass>

    Takes something sharp, such as a stone knife, and a while: a quarter of an
    hour for a hare, an hour and a half for a deer.
    """

    key = "butcher"
    aliases = ["skin"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        if not self.args.strip():
            return caller.msg("Butcher what?")
        carcass = caller.search_item(self.args.strip())
        if not carcass:
            return caller.msg(f"You don't see {self.args.strip()}.")
        if not self.within_reach(carcass):
            return
        if not isinstance(carcass, Carcass):
            return caller.msg("That is no carcass.")
        start_for(self, Butcher, "$You() $conj(start) butchering $you(carcass).", None, {"carcass": carcass}, carcass_id=carcass.id)


class CmdMake(Command):
    """Make something simple by hand.

    Usage:
      make
      make <thing>

    Without an argument, tells what can be made and out of what. The materials
    must be carried or lying by you.
    """

    key = "make"
    aliases = ["craft"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        if not self.args.strip():
            lines = [
                f"  {recipe.key}: {recipe.uses}{', something sharp' if recipe.needs_sharp else ''}"
                f" ({gameclock.describe_span_and_real(recipe.minutes * 60)})"
                for recipe in RECIPES.values()
            ]
            return caller.msg("You could make:\n" + "\n".join(lines))
        recipe = find_recipe(self.args)
        if recipe is None:
            return caller.msg("You don't know how to make that.")
        start_for(self, Make, f"$You() $conj(start) making a {recipe.key}.", None, recipe_key=recipe.key)


class HuntingCmdSet(CmdSet):
    key = "hunting"

    def at_cmdset_creation(self):
        self.add(CmdHunt())
        self.add(CmdStalk())
        self.add(CmdButcher())
        self.add(CmdMake())
