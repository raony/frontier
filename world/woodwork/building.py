"""Building: from a pile of poles to somewhere to live.

A `Blueprint` is what can be built, in stages; each `Stage` takes its materials when it is
begun and so many minutes of work. The work stays where it was left, on a `BuildingSite`:
stop, come back another day, or let someone else go on. When the last stage is done the site
turns into the real thing. To add something to build, add a blueprint.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from evennia import AttributeProperty, create_object
from evennia.utils.utils import iter_to_str

from world import gameclock
from world.actions import Action, ActionFailed
from world.actions.seek import practise, skill_value
from world.climate.outdoors import weather_at
from world.climate.shelter import Shelter
from world.creatures.hunting import sharp_tool
from world.geography import proximity
from world.making import Material, gather, use_up, within_reach
from world.toolcare import hone_first, use_tool
from world.utils import narrate

from .cutting import best_tool
from .species import species_of
from .standing import CATEGORY, STANDING
from .structures import Bed, BuildingSite, Chest, Dwelling, raise_dwelling

SKILL = "crafting"
SPELL_MINUTES = 30
REPAIR_SHARE = 0.15
CUTTING_SHARE = 0.4

ANY_WOOD = ("typeclasses.light.Firewood", "typeclasses.timber.Pole")
SHARP, AXE = "sharp", "axe"


def poles(count: int) -> Material:
    return Material(f"{count} poles", "typeclasses.timber.Pole", count)


def logs(count: int) -> Material:
    return Material(f"{count} logs", "typeclasses.timber.Log", count)


def planks(count: int) -> Material:
    return Material(f"{count} planks", "typeclasses.timber.Plank", count)


def cords(count: int) -> Material:
    return Material("a cord" if count == 1 else f"{count} cords", "typeclasses.tools.Cord", count)


def grass(count: int) -> Material:
    return Material(f"{count} heaps of dry grass", "world.climate.shelter.Bedding", count)


@dataclass(frozen=True)
class Stage:
    """`does` says what is done, `done` what is seen once it is."""

    does: str
    done: str
    materials: tuple[Material, ...]
    minutes: int
    tool: str = SHARP


@dataclass(frozen=True)
class Blueprint:
    """`typeclass` of what comes out, or None for a dwelling, a place of its own to go into."""

    key: str
    name: str
    desc: str
    stages: tuple[Stage, ...]
    typeclass: type | None = None
    lasts_days: float = 365.0
    aliases: tuple[str, ...] = ()
    keeps_out: float = 0.0
    holds_heat: float = 1.0
    outdoors: bool = True

    @property
    def minutes(self) -> int:
        return sum(stage.minutes for stage in self.stages)

    @property
    def is_dwelling(self) -> bool:
        return self.typeclass is None

    @property
    def needs(self) -> str:
        return "; then ".join(iter_to_str([material.label for material in stage.materials]) for stage in self.stages)


BLUEPRINTS = {
    blueprint.key: blueprint
    for blueprint in (
        Blueprint(
            "lean-to",
            "lean-to",
            "Branches lean against each other under a roof of leaves, open on one side.",
            (Stage("leaning branches together", "", (Material("4 pieces of wood", ANY_WOOD, 4),), 60, tool=""),),
            typeclass=Shelter,
            lasts_days=20,
            aliases=("shelter", "leanto", "lean to"),
        ),
        Blueprint(
            "hut",
            "hut",
            "Bent poles tied with cord hold up a thick roof of grass. The earth floor is dry, and a hole at the top"
            " lets the smoke out.",
            (
                Stage("setting up the frame", "A frame of bent poles stands here.", (poles(8), cords(2)), 180),
                Stage("weaving the walls", "The walls are woven, but it is open to the sky.", (poles(8),), 180),
                Stage("laying the roof", "", (grass(6), cords(2)), 180),
            ),
            lasts_days=720,
            aliases=("wattle hut", "grass hut"),
            keeps_out=0.3,
            holds_heat=1.4,
        ),
        Blueprint(
            "cabin",
            "log cabin",
            "Notched logs sit snugly one on the other, the gaps stuffed with moss. There is a hearth of stones, a"
            " heavy door and a shuttered window.",
            (
                Stage("raising the walls", "Four walls of notched logs stand here, without a roof.", (logs(16),), 960, tool=AXE),
                Stage("putting on the roof", "The roof is on, but wind blows in where the door should be.", (poles(8), grass(8)), 480),
                Stage("hanging the door", "", (planks(6), cords(2)), 360, tool=AXE),
            ),
            lasts_days=3600,
            aliases=("log cabin", "house", "log house"),
            keeps_out=0.55,
            holds_heat=2.0,
        ),
        Blueprint(
            "bed",
            "bed",
            "A wooden frame strung with cord, off the cold ground.",
            (Stage("putting the frame together", "", (poles(4), cords(2)), 120),),
            typeclass=Bed,
            lasts_days=2000,
            outdoors=False,
        ),
        Blueprint(
            "chest",
            "wooden chest",
            "Planks pegged tight, with a lid.",
            (Stage("fitting the planks", "", (planks(5), cords(1)), 240, tool=AXE),),
            typeclass=Chest,
            lasts_days=3000,
            aliases=("wooden chest", "box"),
            outdoors=False,
        ),
    )
}


def find_blueprint(name: str) -> Blueprint | None:
    name = name.lower().strip().removeprefix("a ").removeprefix("the ")
    return next((plan for plan in BLUEPRINTS.values() if name in (plan.key, plan.name, *plan.aliases)), None)


def needed_for(stage: Stage, location) -> tuple[Material, ...]:
    """Among trees half the wood of a lean-to can be left standing."""
    biome = getattr(location, "biome", None)
    if biome is None or biome.open_sight:
        return stage.materials
    return tuple(
        Material(f"{material.count // 2} pieces of wood", material.typeclasses, material.count // 2)
        if material.typeclasses == ANY_WOOD
        else material
        for material in stage.materials
    )


def says_what_is_next(site: BuildingSite, blueprint: Blueprint) -> str:
    """What stands there, and what it takes to go on."""
    before = blueprint.stages[site.stage - 1].done if site.stage else "The ground is cleared and marked out."
    stage = blueprint.stages[site.stage]
    left = gameclock.describe_span(max(5, stage.minutes - site.minutes_done) * 60)
    if site.supplied:
        return f"{before} What is left of {stage.does} is {left} of work."
    needs = iter_to_str([material.label for material in needed_for(stage, site.location)])
    return f"{before} Next is {stage.does}: {needs}, and {left} of work."


def site_here(location, blueprint: Blueprint) -> BuildingSite | None:
    return next(
        (obj for obj in location.contents if isinstance(obj, BuildingSite) and obj.blueprint_key == blueprint.key), None
    )


class Build(Action):
    """Work on something, begun here or by someone else, until it stands."""

    noun = "building"
    exertion = 1.0
    blueprint_key = AttributeProperty(default="")
    plan_attributes = ("until", "blueprint_key")

    @property
    def blueprint(self) -> Blueprint:
        return BLUEPRINTS[self.blueprint_key]

    def progress_label(self) -> str:
        return f"Building a {self.blueprint.name}"

    @property
    def site(self) -> BuildingSite | None:
        return site_here(self.actor.location, self.blueprint)

    def check_ground(self) -> None:
        """Whether this can be built here at all."""
        actor, plan = self.actor, self.blueprint
        location = actor.location
        if plan.typeclass is Shelter:
            if weather_at(location) is None:
                raise ActionFailed("There is no need for a shelter here.")
            if any(isinstance(obj, Shelter) and proximity.together(actor, obj) for obj in location.contents):
                raise ActionFailed("There is already a shelter here.")
        elif plan.outdoors and getattr(location, "cell", None) is None:
            raise ActionFailed(f"You need to be out in the open to build a {plan.name}.")
        if plan.is_dwelling and any(getattr(way.destination, "kind_key", "") == plan.key for way in location.exits):
            raise ActionFailed(f"There is already a {plan.name} here.")
        if self.site and not proximity.together(actor, self.site):
            raise ActionFailed(f"There is a half-built {plan.name} here. Approach it to go on with it.")

    def check_tool(self, stage: Stage) -> None:
        if stage.tool == SHARP and sharp_tool(self.actor) is None:
            raise ActionFailed("You need something sharp to work the wood with.")
        if stage.tool == AXE and best_tool(self.actor, "felling") is None:
            raise ActionFailed("You need an axe for this.")

    def tool_for(self, stage: Stage):
        if stage.tool == AXE:
            return best_tool(self.actor, "felling")
        return sharp_tool(self.actor) if stage.tool == SHARP else None

    def gather_for(self, stage: Stage) -> list:
        """What the stage takes, all of it at hand; or why not."""
        things = within_reach(self.actor)
        chosen, lacking = [], []
        for material in needed_for(stage, self.actor.location):
            found = gather(material, things)
            if found is None:
                have = sum(1 for obj in things if material.fits(obj))
                lacking.append(f"{material.label} (you have {have or 'none'})")
                continue
            chosen.append((material, found))
            things = [obj for obj in things if obj not in found]
        if lacking:
            raise ActionFailed(f"You need {iter_to_str(lacking)} by you for {stage.does}.")
        return chosen

    def supply(self) -> BuildingSite:
        """The site with the materials of its stage in place, begun if there is none yet."""
        actor, plan, site = self.actor, self.blueprint, self.site
        stage = plan.stages[site.stage if site else 0]
        self.check_tool(stage)
        if site and site.supplied:
            return site
        chosen = self.gather_for(stage)
        if site is None:
            site = create_object(BuildingSite, key=f"half-built {plan.name}", aliases=[plan.key], location=actor.location)
            site.blueprint_key = plan.key
            if proximity.uses_spots(actor.location):
                proximity.join([site], actor)
        site.woods = [*site.woods, *(obj.wood for _material, found in chosen for obj in found if species_of(obj))]
        for material, found in chosen:
            use_up(material, found)
        site.supplied = True
        return site

    @property
    def pace(self) -> float:
        """Of the work: skill helps, a dull tool holds it up."""
        site = self.site
        tool = self.tool_for(self.blueprint.stages[site.stage]) if site else None
        return (1 + 0.25 * skill_value(self.actor, SKILL)) * getattr(tool, "keenness", 1.0)

    def at_begin(self) -> float:
        self.check_ground()
        site = self.supply()
        left = self.blueprint.stages[site.stage].minutes - site.minutes_done
        honing = hone_first(self.actor, self.tool_for(self.blueprint.stages[site.stage]))
        return (min(SPELL_MINUTES, max(1, left / self.pace)) + honing) * 60

    def at_step(self) -> float | None:
        actor, plan = self.actor, self.blueprint
        self.check_ground()
        site = self.site
        if site is None:
            raise ActionFailed("Someone has finished it.")
        practise(actor, SKILL, SPELL_MINUTES)
        site.minutes_done = site.minutes_done + SPELL_MINUTES * self.pace
        use_tool(actor, self.tool_for(plan.stages[site.stage]), SPELL_MINUTES * CUTTING_SHARE)
        if site.minutes_done < plan.stages[site.stage].minutes:
            return None if self.on_stint else self.at_begin()
        if site.stage + 1 >= len(plan.stages):
            self.complete(site)
            return None
        actor.msg(plan.stages[site.stage].done)
        site.stage, site.supplied, site.minutes_done = site.stage + 1, False, 0.0
        return None if self.on_stint else self.at_begin()

    def wants_more(self) -> bool:
        return self.site is not None

    def complete(self, site: BuildingSite) -> None:
        actor, plan = self.actor, self.blueprint
        location = actor.location
        counted = Counter(site.woods).most_common(1)
        wood = counted[0][0] if counted else None
        if plan.is_dwelling:
            built = raise_dwelling(location, plan, wood)
        else:
            built = create_object(plan.typeclass, key=plan.name, aliases=[plan.key, *plan.aliases], location=location)
            built.db.desc = plan.desc
            if proximity.uses_spots(location):
                proximity.join([built], actor)
        built.wood, built.lasts_days, built.blueprint_key = wood, plan.lasts_days, plan.key
        site.delete()
        if plan.is_dwelling:
            narrate(actor, f"$You() $conj(finish) building a {plan.name}. It is ready to live in.")
        else:
            narrate(actor, f"$You() $conj(build) a {plan.name}.")


def standing_by(creature, blueprint: Blueprint):
    """What of this kind the creature is in or by, that could be repaired."""
    location = creature.location
    if isinstance(location, Dwelling) and location.blueprint_key == blueprint.key:
        return location
    inside = [way.destination for way in location.exits if isinstance(way.destination, Dwelling)]
    by = [
        obj
        for obj in location.contents
        if obj.tags.has(STANDING, category=CATEGORY) and proximity.together(creature, obj)
    ]
    return next((built for built in (*by, *inside) if built.blueprint_key == blueprint.key), None)


class Repair(Action):
    """Replace what has rotted or come loose: some poles and a share of the work."""

    noun = "repairing"
    blueprint_key = AttributeProperty(default="")

    @property
    def blueprint(self) -> Blueprint:
        return BLUEPRINTS[self.blueprint_key]

    @property
    def material(self) -> Material:
        count = 1 if self.blueprint.minutes <= 240 else 3
        return Material("a pole" if count == 1 else f"{count} poles", ANY_WOOD if count == 1 else "typeclasses.timber.Pole", count)

    def ensure_possible(self) -> tuple:
        built = standing_by(self.actor, self.blueprint)
        if built is None:
            raise ActionFailed(f"There is no {self.blueprint.name} here to repair.")
        if built.age < 0.1:
            raise ActionFailed(f"The {self.blueprint.name} is as good as new.")
        found = gather(self.material, within_reach(self.actor))
        if found is None:
            raise ActionFailed(f"You need {self.material.label} to repair the {self.blueprint.name}.")
        return built, found

    def at_begin(self) -> float:
        self.ensure_possible()
        minutes = max(30, self.blueprint.minutes * REPAIR_SHARE)
        return minutes * 60 / (1 + 0.25 * skill_value(self.actor, SKILL))

    def at_step(self) -> None:
        built, found = self.ensure_possible()
        use_up(self.material, found)
        built.built_at = gameclock.now_seconds()
        practise(self.actor, SKILL, 30)
        narrate(self.actor, f"$You() $conj(repair) the {self.blueprint.name}.")
        return None
