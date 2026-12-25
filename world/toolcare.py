"""Tools wear: edges dull with work and can be sharpened, handles and strings give out and can
be replaced, and in the end a tool breaks.

Every use goes through `use_tool`. A dull edge (`Tool.edge`) makes the work slower and the blow
weaker (`Tool.keenness`); how sound the tool is (`Tool.soundness`) only shows when it is about
to break. Someone with a stone by them hones a dull blade before going on with their work
(`hone_first`), so a long job doesn't grind to a halt.
"""

from __future__ import annotations

from evennia import AttributeProperty, search_object

from world.actions import Action, ActionFailed
from world.actions.seek import practise, skill_value
from world.equipment.stacking import unpacked
from world.geography import proximity
from world.living.selfcare import carried
from world.utils import narrate

SKILL = "crafting"
SHARPEN_MINUTES = 15
MEND_MINUTES = 45
UNTRAINED_EDGE = 0.75
WORN = 0.5
BLADE, STONE = "blade", "stone"


def by_hand(creature) -> list:
    """What the creature carries or has lying by it."""
    near = [obj for obj in creature.location.contents if obj != creature and proximity.together(creature, obj)]
    return unpacked((*carried(creature), *near))


def use_tool(creature, tool, minutes: float) -> None:
    """`minutes` of work with `tool`, telling its user when it dulls or breaks."""
    if tool is None or not hasattr(tool, "wear_out"):
        return
    was_dull = tool.is_dull
    tool.wear_out(minutes)
    if tool.broken:
        creature.msg(f"Your {tool.key} breaks.")
        if not tool.can_be_mended:
            tool.delete()
    elif tool.is_dull and not was_dull:
        creature.msg(f"Your {tool.key} is getting dull.")


def hone_for(creature, tool):
    """What the creature has to sharpen `tool` with, or None."""
    for obj in by_hand(creature):
        if obj == tool:
            continue
        if tool.honed_with == STONE and obj.is_typeclass("typeclasses.tools.Stone", exact=False):
            return obj
        if tool.honed_with == BLADE and getattr(obj, "sharp", False) and not obj.broken:
            return obj
    return None


def hone(creature, tool) -> None:
    """Bring the edge back, the better the more skilled, at a small cost to the tool."""
    skill = min(1.0, skill_value(creature, SKILL) / 2)
    tool.edge = max(tool.edge, UNTRAINED_EDGE + (1 - UNTRAINED_EDGE) * skill)
    tool.soundness = max(0.01, tool.soundness - tool.honing_costs)
    practise(creature, SKILL, SHARPEN_MINUTES)


def hone_first(creature, tool) -> float:
    """Before a spell of work: sharpen a dull tool if there is anything to do it with.
    Returns the minutes it takes."""
    if tool is None or not getattr(tool, "is_dull", False) or hone_for(creature, tool) is None:
        return 0.0
    narrate(creature, "$You() $conj(sharpen) $you(tool) first.", tool=tool)
    hone(creature, tool)
    return SHARPEN_MINUTES


class CareAction(Action):
    """Work on a tool one has."""

    strenuous = False
    tool_id = AttributeProperty(default=None)

    def tool(self):
        found = search_object(f"#{self.tool_id}")
        if not found or not proximity.together(self.actor, found[0]):
            raise ActionFailed("You don't have it by you any more.")
        return found[0]


class Sharpen(CareAction):
    noun = "sharpening"

    def ensure_possible(self):
        tool = self.tool()
        if not tool.edge_hours:
            raise ActionFailed("It has no edge to sharpen.")
        if tool.broken:
            raise ActionFailed("It is broken; sharpening won't help.")
        if tool.edge > 0.9:
            raise ActionFailed("It is as sharp as it gets.")
        if hone_for(self.actor, tool) is None:
            what = "a stone to sharpen it on" if tool.honed_with == STONE else "something sharp to whittle it with"
            raise ActionFailed(f"You need {what}.")
        return tool

    def at_begin(self) -> float:
        self.ensure_possible()
        return SHARPEN_MINUTES * 60

    def at_step(self) -> None:
        tool = self.ensure_possible()
        before = tool.edge
        hone(self.actor, tool)
        narrate(self.actor, "$You() $conj(sharpen) $you(tool).", tool=tool)
        if tool.edge < 0.9 or tool.edge - before < 0.05:
            self.actor.msg("It is the best edge you can put on it.")
        return None


class Mend(CareAction):
    """Put in a new handle, string or lashing."""

    noun = "mending"

    def ensure_possible(self) -> tuple:
        tool = self.tool()
        if not tool.can_be_mended:
            raise ActionFailed(f"You can't mend a {tool.key}; that takes a smith." if tool.steel else "It isn't worth mending. Make a new one.")
        if tool.soundness > WORN:
            raise ActionFailed("It needs no mending yet.")
        parts, lacking, things = [], [], [obj for obj in by_hand(self.actor) if obj != tool]
        for label, typeclass in tool.mended_with:
            part = next((obj for obj in things if obj.is_typeclass(typeclass, exact=False)), None)
            if part is None:
                lacking.append(label)
            else:
                things.remove(part)
                parts.append(part)
        if lacking:
            raise ActionFailed(f"You need {' and '.join(lacking)} to mend it.")
        return tool, parts

    def at_begin(self) -> float:
        self.ensure_possible()
        return MEND_MINUTES * 60 / (1 + 0.25 * skill_value(self.actor, SKILL))

    def at_step(self) -> None:
        tool, parts = self.ensure_possible()
        for part in parts:
            part.delete()
        tool.soundness = 1.0
        practise(self.actor, SKILL, MEND_MINUTES)
        narrate(self.actor, "$You() $conj(mend) $you(tool).", tool=tool)
        return None
