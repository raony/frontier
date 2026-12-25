"""Getting raw wood and bark out of the land, and logs into smaller pieces.

Trees are felled with an axe, poles cut with anything sharp (a machete is best), bark peeled
off the kinds that have it. An area has only so many trees and saplings, and they take
months and years to grow back (`Stock`).
"""

from __future__ import annotations

from evennia import AttributeProperty, create_object, search_object

from world.actions import Action, ActionFailed
from world.actions.seek import practise, skill_value
from world.geography import proximity
from world.geography.forage import LandYield, Stock
from world.geography.worldmap import land_quality
from world.health.accidents import may_slip
from world.living.selfcare import carried
from world.toolcare import hone_first, use_tool
from world.utils import narrate

from .species import SPECIES, Species, growing_in, species_of

SKILL = "crafting"
FELL_MINUTES = 90
FIREWOOD_TREE_MINUTES = 60
FIREWOOD_PER_TREE = 6
LOGS_PER_TREE = 3
FIREWOOD_FROM_THE_TOP = 2
POLES_MINUTES = 30
POLES_PER_ROUND = 3
BARK_MINUTES = 30
BARK_PER_ROUND = 2
SPLIT_MINUTES = 30
FIREWOOD_PER_LOG = 8
PLANK_MINUTES = 90
PLANKS_PER_LOG = 4
TREES_FOR_LOGS = 1.0


def tree_quality(region) -> float:
    return land_quality(region, "tree_quality", "trees")


TREES = Stock("trees", tree_quality, per_quality=12, regrowth_hours=24 * 720)
SAPLINGS = Stock("saplings", tree_quality, per_quality=30, regrowth_hours=24 * 120)


def best_tool(creature, attribute: str):
    """What the creature carries that does the job best: `felling` or `lopping`."""
    tools = [item for item in carried(creature) if hasattr(item, "works") and item.works(attribute) > 0]
    return max(tools, key=lambda item: item.works(attribute), default=None)


def lay_down(actor, typeclass: str, count: int, wood: str | None = None, key: str = "") -> list:
    """Put `count` new things on the ground by `actor`."""
    made = []
    for _ in range(count):
        thing = create_object(typeclass, key=key or "wood", location=None)
        if wood:
            thing.set_wood(wood)
        thing.move_to(actor.location, quiet=True)
        if proximity.uses_spots(actor.location):
            proximity.join([thing], actor)
        made.append(thing)
    return made


class Woodcutting(Action):
    """Work on what grows here: `stock` is what it takes from, `tool` what the tool must do."""

    exertion = 1.4
    minutes = 30
    stock = TREES
    tool = "felling"
    needs_tool = "You need an axe to cut a tree down."
    all_gone = "All the trees worth cutting here have been cut."
    wood = AttributeProperty(default="")
    plan_attributes = ("until", "wood")

    def suits(self, species: Species) -> bool:
        return True

    def growing(self) -> list[Species]:
        """The kinds here that would do, or why none does."""
        location = self.actor.location
        here = growing_in(location)
        if not here or not LandYield(location, self.stock).available:
            raise ActionFailed("There are no trees here to cut.")
        return [species for species in here if self.suits(species)]

    def none_suits(self) -> str:
        return "Nothing but brush grows here; there are no trees big enough."

    def species(self) -> Species:
        fitting = self.growing()
        if self.wood:
            asked = SPECIES[self.wood]
            if asked not in growing_in(self.actor.location):
                raise ActionFailed(f"No {asked.key} grows here.")
            if not self.suits(asked):
                raise ActionFailed(self.unsuitable(asked))
            return asked
        if not fitting:
            raise ActionFailed(self.none_suits())
        return fitting[0]

    def unsuitable(self, species: Species) -> str:
        return self.none_suits()

    def ensure_possible(self) -> Species:
        species = self.species()
        if best_tool(self.actor, self.tool) is None:
            raise ActionFailed(self.needs_tool)
        if LandYield(self.actor.location, self.stock).is_depleted:
            raise ActionFailed(self.all_gone)
        return species

    def at_begin(self) -> float:
        actor, species = self.actor, self.ensure_possible()
        tool = best_tool(actor, self.tool)
        honing = hone_first(actor, tool)
        ease = tool.works(self.tool) * (1 + 0.2 * skill_value(actor, SKILL))
        ease *= getattr(actor, "strength", 1.0) ** 0.5
        return honing * 60 + self.minutes * 60 * species.density / ease

    def at_step(self) -> None:
        actor, species = self.actor, self.ensure_possible()
        practise(actor, SKILL, self.minutes / 2)
        use_tool(actor, best_tool(actor, self.tool), self.minutes)
        LandYield(actor.location, self.stock).take(1)
        self.bring_in(species)
        may_slip(actor, self.minutes, SKILL)
        return None

    def bring_in(self, species: Species) -> None:
        raise NotImplementedError


def big_enough(actor, species: Species) -> bool:
    biome = getattr(actor.location, "biome", None)
    return biome is not None and biome.trees >= TREES_FOR_LOGS and not species.shrub


class ChopWood(Woodcutting):
    """Fell a small tree and cut it up for firewood."""

    noun = "chopping wood"
    minutes = FIREWOOD_TREE_MINUTES

    def suits(self, species: Species) -> bool:
        return big_enough(self.actor, species)

    def bring_in(self, species: Species) -> None:
        narrate(self.actor, f"$You() $conj(fell) a small {species.key} and $conj(cut) it into {FIREWOOD_PER_TREE} pieces of firewood.")
        lay_down(self.actor, "typeclasses.light.Firewood", FIREWOOD_PER_TREE, species.key)


class FellTree(Woodcutting):
    """Bring down a grown tree and cut its trunk into logs."""

    noun = "felling trees"
    minutes = FELL_MINUTES

    def suits(self, species: Species) -> bool:
        return big_enough(self.actor, species)

    def bring_in(self, species: Species) -> None:
        article = "an" if species.key[0] in "aeiou" else "a"
        narrate(
            self.actor,
            f"{article.capitalize()} {species.key} comes crashing down. $You() $conj(cut) it into {LOGS_PER_TREE} logs"
            f" and some firewood.",
        )
        lay_down(self.actor, "typeclasses.timber.Log", LOGS_PER_TREE, species.key)
        lay_down(self.actor, "typeclasses.light.Firewood", FIREWOOD_FROM_THE_TOP, species.key)


class CutPoles(Woodcutting):
    """Cut and trim straight young stems."""

    noun = "cutting poles"
    exertion = 0.9
    minutes = POLES_MINUTES
    stock = SAPLINGS
    tool = "lopping"
    needs_tool = "You need something sharp to cut poles with."
    all_gone = "All the straight young stems here have been cut."

    def bring_in(self, species: Species) -> None:
        narrate(self.actor, f"$You() $conj(cut) {POLES_PER_ROUND} {species.key} poles.")
        lay_down(self.actor, "typeclasses.timber.Pole", POLES_PER_ROUND, species.key)


class StripBark(Woodcutting):
    """Peel the inner bark off trees that have it in long strips."""

    noun = "stripping bark"
    exertion = 0.5
    minutes = BARK_MINUTES
    stock = SAPLINGS
    tool = "lopping"
    needs_tool = "You need something sharp to strip bark with."
    all_gone = "The trees here have been stripped bare."

    def suits(self, species: Species) -> bool:
        return species.bast

    def none_suits(self) -> str:
        return "No tree here has bark that comes off in strips. Look for linden, elm or willow."

    def unsuitable(self, species: Species) -> str:
        return f"The bark of {species.key} only breaks into pieces. Look for linden, elm or willow."

    def bring_in(self, species: Species) -> None:
        narrate(self.actor, f"$You() $conj(strip) {BARK_PER_ROUND} bundles of inner bark off the {species.key}.")
        lay_down(self.actor, "typeclasses.timber.Bark", BARK_PER_ROUND, key="bundle of bark strips")


class SplitLog(Action):
    """Split a log with an axe, into firewood or into planks."""

    noun = "splitting logs"
    exertion = 1.2
    wood = AttributeProperty(default="")
    planks = AttributeProperty(default=False)
    log_id = AttributeProperty(default=None)
    plan_attributes = ("until", "wood", "planks")

    def log(self):
        """The log in hand, else another by the actor of the kind asked for."""
        actor = self.actor
        current = search_object(f"#{self.log_id}") if self.log_id else []
        if current and proximity.together(actor, current[0]):
            return current[0]
        logs = [
            obj
            for obj in actor.location.contents
            if obj.is_typeclass("typeclasses.timber.Log", exact=False) and proximity.together(actor, obj)
        ]
        logs = [log for log in logs if not self.wood or log.wood == self.wood]
        if not logs:
            raise ActionFailed(f"There is no {f'{self.wood} ' if self.wood else ''}log by you to split.")
        if self.planks:
            logs = [log for log in logs if species_of(log) and species_of(log).splits]
            if not logs:
                raise ActionFailed("That wood won't split into planks; it tears. Oak, ash and pine will.")
        return logs[0]

    @property
    def minutes(self) -> int:
        return PLANK_MINUTES if self.planks else SPLIT_MINUTES

    def ensure_possible(self):
        log = self.log()
        if best_tool(self.actor, "felling") is None:
            raise ActionFailed("You need an axe to split logs.")
        return log

    def at_begin(self) -> float:
        self.log_id = None
        self.log_id = self.ensure_possible().id
        tool = best_tool(self.actor, "felling")
        honing = hone_first(self.actor, tool)
        return honing * 60 + self.minutes * 60 / tool.works("felling") ** 0.5 / (1 + 0.25 * skill_value(self.actor, SKILL))

    def at_step(self) -> None:
        actor, log = self.actor, self.ensure_possible()
        practise(actor, SKILL, self.minutes / 2)
        use_tool(actor, best_tool(actor, "felling"), self.minutes)
        wood = log.wood
        what = f"{PLANKS_PER_LOG} planks" if self.planks else f"{FIREWOOD_PER_LOG} pieces of firewood"
        narrate(actor, f"$You() $conj(split) $you(log) into {what}.", log=log)
        log.delete()
        if self.planks:
            lay_down(actor, "typeclasses.timber.Plank", PLANKS_PER_LOG, wood)
        else:
            lay_down(actor, "typeclasses.light.Firewood", FIREWOOD_PER_LOG, wood)
        may_slip(actor, self.minutes, SKILL)
        return None
