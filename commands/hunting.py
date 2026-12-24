"""Hunting, butchering and making the simple tools for both."""

from evennia import CmdSet

from typeclasses.hides import Hide
from typeclasses.tools import Carcass
from world import gameclock
from world.actions import ActionFailed
from world.creatures.hunting import Butcher, Hunt, Stalk
from world.creatures.snares import SetSnare, Snare, check, snares_in
from world.geography import proximity
from world.living.selfcare import carried
from world.making import RECIPES, ChopWood, Make, Tan, find_recipe

from .command import Command
from .spans import start_for


class CmdHunt(Command):
    """Hunt for game, with a weapon in hand.

    Usage:
      hunt
      hunt <time>          keep at it for a while: hunt 4h, hunt until dusk
      hunt <animal>        go after an animal you see

    You look for tracks, stalk what you find and strike when close enough. A spear
    brings down deer and hares; a stone thrown well can kill a hare. A bow (with arrows)
    or a sling (with stones) strikes from afar, before the animal is as likely to notice you. The hunting skill,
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


class CmdSetSnare(Command):
    """Set a snare for small game, or check the ones you set.

    Usage:
      set snare
      check snares

    Setting one takes a quarter of an hour. Come back hours later and check it: it may
    hold a hare. Rich land, the hunting skill and leaving some room between snares help.
    To take a snare down, just get it.
    """

    key = "set snare"
    aliases = ["check snare", "check snares", "check"]
    locks = "cmd:all()"

    def func(self):
        if self.cmdstring.lower().startswith("check"):
            return self.check()
        caller = self.caller
        snare = next((obj for obj in carried(caller) if isinstance(obj, Snare)), None)
        if snare is None:
            return caller.msg("You have no snare to set.")
        start_for(self, SetSnare, "$You() $conj(start) setting a snare.", None, snare_id=snare.id)

    def check(self):
        caller = self.caller
        if not proximity.can_look(caller):
            return caller.msg("It's too dark to see.")
        seen = [snare for snare in snares_in(caller.location) if snare.access(caller, "view")]
        if not seen:
            return caller.msg("You see no snares set here.")
        near = [snare for snare in seen if proximity.together(caller, snare)]
        if not near:
            return caller.msg("The snare is too far away. Approach it first.")
        for snare in near:
            carcass = check(snare)
            if carcass:
                self.send_room_message("$You() $conj(find) $you(carcass) in a snare.", mapping={"carcass": carcass})
            else:
                caller.msg("The snare is empty.")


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
                f"  {recipe.key}: {recipe.needs}"
                f" ({gameclock.describe_span_and_real(recipe.minutes * 60)})"
                for recipe in RECIPES.values()
            ]
            return caller.msg("You could make:\n" + "\n".join(lines))
        recipe = find_recipe(self.args)
        if recipe is None:
            return caller.msg("You don't know how to make that.")
        start_for(self, Make, f"$You() $conj(start) making {recipe.named}.", None, recipe_key=recipe.key)


class CmdTan(Command):
    """Tan a raw hide so that you can make clothes of it.

    Usage:
      tan <hide>

    You need something sharp to scrape it and a fire by you to smoke it over. A hare
    skin takes most of an hour, a deer hide some hours. See `make` for what to do with it:
    mittens, a hood, boots, trousers, a coat.
    """

    key = "tan"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        name = self.args.strip()
        if not name:
            return caller.msg("Tan what?")
        hide = caller.search_item(name)
        if not hide:
            return caller.msg(f"You don't see {name}.")
        if not self.within_reach(hide):
            return
        if not isinstance(hide, Hide):
            return caller.msg("That is no hide.")
        start_for(self, Tan, "$You() $conj(start) tanning $you(hide).", None, {"hide": hide}, hide_id=hide.id)


class CmdChop(Command):
    """Cut down small trees for firewood.

    Usage:
      chop wood
      chop wood <time>     keep at it: chop wood 3h

    Takes an axe and about an hour a tree, for six pieces of firewood. It is hard work,
    and best done where there are trees: the forest above all, or hills.
    """

    key = "chop"
    aliases = ["chop wood", "chop tree", "cut tree", "cut wood", "fell tree"]
    locks = "cmd:all()"

    def func(self):
        _rest, seconds = gameclock.split_span(self.args)
        start_for(self, ChopWood, "$You() $conj(start) chopping wood.", seconds)


class HuntingCmdSet(CmdSet):
    key = "hunting"

    def at_cmdset_creation(self):
        self.add(CmdHunt())
        self.add(CmdStalk())
        self.add(CmdButcher())
        self.add(CmdSetSnare())
        self.add(CmdMake())
        self.add(CmdTan())
        self.add(CmdChop())
