"""Trees, timber and building."""

from evennia import CmdSet

from typeclasses.tools import Tool
from world import gameclock
from world.geography import proximity
from world.toolcare import Mend, Sharpen
from world.woodwork.building import BLUEPRINTS, Build, Repair, find_blueprint, site_here
from world.woodwork.cutting import ChopWood, CutPoles, FellTree, SplitLog, StripBark
from world.woodwork.species import growing_in, split_species

from .command import Command
from .spans import start_for


class CmdTrees(Command):
    """See which trees grow here and what their wood is good for.

    Usage:
      trees
    """

    key = "trees"
    aliases = ["woods"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        if not proximity.can_look(caller):
            return caller.msg("It's too dark to tell one tree from another.")
        growing = growing_in(caller.location)
        if not growing:
            return caller.msg("No trees grow here.")
        lines = [f"  {species.key}: {', '.join(species.uses()) or 'nothing special'}" for species in growing]
        caller.msg("Growing here:\n" + "\n".join(lines))


class CmdChop(Command):
    """Cut down trees, for firewood or for logs.

    Usage:
      chop wood                 a small tree, for firewood
      chop oak                  a small tree of one kind
      fell tree                 a grown tree, for logs
      fell oak
      chop wood 3h              keep at it for a while

    Takes an axe. A steel axe is far quicker than one of stone, and a machete will do
    for want of either. A small tree gives six pieces of firewood, a grown one three
    logs and some firewood. See `trees` for what grows here.
    """

    key = "chop"
    aliases = ["fell", "cut tree", "cut wood"]
    locks = "cmd:all()"

    def func(self):
        rest, seconds = gameclock.split_span(self.args)
        species, _rest = split_species(rest)
        wood = species.key if species else ""
        if self.cmdstring.lower() in ("fell", "cut tree"):
            return start_for(self, FellTree, "$You() $conj(start) felling a tree.", seconds, wood=wood)
        start_for(self, ChopWood, "$You() $conj(start) chopping wood.", seconds, wood=wood)


class CmdCutPoles(Command):
    """Cut straight young stems into poles.

    Usage:
      cut poles
      cut hazel poles
      cut poles 2h

    Takes something sharp: a knife will do, an axe is better, a machete best. Poles make
    spears, bows, arrows, handles, frames and roofs.
    """

    key = "cut"
    aliases = ["cut poles", "cut pole"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        rest, seconds = gameclock.split_span(self.args)
        species, rest = split_species(rest)
        if self.cmdstring.lower() == "cut" and rest not in ("pole", "poles"):
            return caller.msg("Cut what? You can `cut poles`, `chop wood`, `fell tree` or `strip bark`.")
        start_for(self, CutPoles, "$You() $conj(start) cutting poles.", seconds, wood=species.key if species else "")


class CmdStrip(Command):
    """Strip the inner bark off trees, to make fibres of.

    Usage:
      strip bark
      strip linden
      strip bark 2h

    Linden, elm and willow have bark that comes off in long strips. Then `make fibres`,
    and `make cord` of those. Nettles and reeds (`search for fibres`) do as well.
    """

    key = "strip"
    aliases = ["strip bark", "peel bark"]
    locks = "cmd:all()"

    def func(self):
        rest, seconds = gameclock.split_span(self.args)
        species, _rest = split_species(rest)
        start_for(self, StripBark, "$You() $conj(start) stripping bark.", seconds, wood=species.key if species else "")


class CmdSplit(Command):
    """Split logs with an axe.

    Usage:
      split log                  into firewood
      split log into planks      oak, ash and pine only
      split oak log into planks 3h
    """

    key = "split"
    locks = "cmd:all()"

    def func(self):
        rest, seconds = gameclock.split_span(self.args)
        species, rest = split_species(rest)
        if not rest and not species:
            return self.caller.msg("Split what?")
        start_for(
            self,
            SplitLog,
            "$You() $conj(start) splitting logs.",
            seconds,
            wood=species.key if species else "",
            planks="plank" in rest,
        )


class CmdBuild(Command):
    """Build something of wood, stage by stage.

    Usage:
      build                     what can be built, and out of what
      build <thing>             start building, or go on with one begun here
      build <thing> <time>      work on it for a while: build cabin 4h

    Bring the materials for the first stage and lay them by you. The work stays where you
    leave it: stop when you like, look at it to see what it needs next, and go on later.
    Others can lend a hand. For a warm night also `search for bedding` to lie on.
    """

    key = "build"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        name, seconds = gameclock.split_span(self.args)
        if not name:
            lines = [
                f"  {plan.name}: {plan.needs} ({gameclock.describe_span_and_real(plan.minutes * 60)})"
                for plan in BLUEPRINTS.values()
            ]
            return caller.msg("You could build:\n" + "\n".join(lines))
        start_building(self, name, seconds)


def start_building(command, name: str, seconds: float | None = None) -> None:
    caller = command.caller
    plan = find_blueprint(name)
    if plan is None:
        return caller.msg("You don't know how to build that. `build` tells what you can.")
    begun = site_here(caller.location, plan) is not None
    doing = f"$You() $conj(go) on building the {plan.name}." if begun else f"$You() $conj(start) building a {plan.name}."
    start_for(command, Build, doing, seconds, blueprint_key=plan.key)


class CmdRepair(Command):
    """Repair something built of wood before it falls apart, or a tool.

    Usage:
      repair <lean-to, hut, cabin, bed or chest>
      repair <tool>

    A building takes a few poles and a while, by it or inside it. A tool that is worn or
    broken takes new parts: a handle, a cord. Some can't be mended: a stone knife is made
    anew, and a steel blade needs a smith.
    """

    key = "repair"
    aliases = ["mend"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        if not self.args.strip():
            return caller.msg("Repair what?")
        plan = find_blueprint(self.args)
        if plan is None:
            tool = find_tool(self)
            if tool:
                start_for(self, Mend, "$You() $conj(start) mending $you(tool).", None, {"tool": tool}, tool_id=tool.id)
            return
        start_for(self, Repair, f"$You() $conj(start) repairing the {plan.name}.", None, blueprint_key=plan.key)


def find_tool(command):
    """The tool `command` was given, in reach; tells the caller if it isn't one."""
    caller, name = command.caller, command.args.strip()
    tool = caller.search_item(name)
    if not tool:
        caller.msg(f"You don't see {name}.")
    elif command.within_reach(tool):
        if isinstance(tool, Tool):
            return tool
        caller.msg("You don't know how to do that.")
    return None


class CmdSharpen(Command):
    """Sharpen a tool or a spear.

    Usage:
      sharpen <tool>

    Takes a stone (`search for stones`), or something sharp for a wooden spear, and a
    quarter of an hour. A dull tool works slowly and strikes weakly. The better you are at
    crafting, the better the edge. With a stone by you, you sharpen a dull tool
    yourself before going on with your work.
    """

    key = "sharpen"
    aliases = ["hone", "whet"]
    locks = "cmd:all()"

    def func(self):
        if not self.args.strip():
            return self.caller.msg("Sharpen what?")
        tool = find_tool(self)
        if tool:
            start_for(self, Sharpen, "$You() $conj(start) sharpening $you(tool).", None, {"tool": tool}, tool_id=tool.id)


class CmdShoot(Command):
    """Shoot at an animal in sight, with a bow or a sling in hand.

    Usage:
      shoot <animal>

    You shoot from where you stand. Hit or miss, it won't wait for another. Arrows and
    stones you can find again you pick up. To hunt properly, use `hunt`; against wolves and
    bears `fight` keeps shooting while they hold off.
    """

    key = "shoot"
    locks = "cmd:all()"

    def func(self):
        from world.creatures.hunting import Shoot

        caller = self.caller
        name = self.args.strip().removeprefix("at ")
        if not name:
            return caller.msg("Shoot at what?")
        target = caller.search(name)
        if not target:
            return
        if not getattr(target, "wild", False) or getattr(target, "is_dead", False):
            return caller.msg("You wouldn't shoot at that.")
        start_for(self, Shoot, "$You() $conj(take) aim at $you(quarry).", None, {"quarry": target}, quarry_id=target.id)


class WoodworkCmdSet(CmdSet):
    key = "woodwork"

    def at_cmdset_creation(self):
        for command in (CmdTrees, CmdChop, CmdCutPoles, CmdStrip, CmdSplit, CmdBuild, CmdRepair, CmdSharpen, CmdShoot):
            self.add(command())
