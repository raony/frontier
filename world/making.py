"""Making things by hand out of what is within reach: tools, weapons, leather, clothes.

A `Recipe` says what it uses up, whether it needs something sharp or a fire, how long it takes and
what comes out. The `crafting` skill makes the work go faster and grows with it.
"""

from __future__ import annotations

from dataclasses import dataclass

from evennia import AttributeProperty, create_object, search_object
from evennia.utils.utils import class_from_module

from world.actions import Action, ActionFailed
from world.actions.seek import practise, skill_value
from world.creatures.hunting import sharp_tool
from world.equipment.stacking import unpacked
from world.geography import proximity
from world.health.accidents import may_slip
from world.living.cooking import fire_by
from world.living.selfcare import carried
from world.toolcare import hone_first, use_tool
from world.utils import a, narrate
from world.woodwork.species import species_of

SKILL = "crafting"
TAN_MINUTES_PER_UNIT = 40
CUTTING_SHARE = 0.5


@dataclass(frozen=True)
class Material:
    """Something a recipe uses up: `count` of it, of any of `typeclasses`. A hide counts for
    as many as it is big (`units`), and only once it is tanned."""

    label: str
    typeclasses: str | tuple[str, ...]
    count: int = 1

    def fits(self, obj) -> bool:
        paths = (self.typeclasses,) if isinstance(self.typeclasses, str) else self.typeclasses
        return any(obj.is_typeclass(path, exact=False) for path in paths) and getattr(obj, "tanned", True)


STONE = Material("a stone", "typeclasses.tools.Stone")
POLE = Material("a pole", "typeclasses.timber.Pole")
STALKS = Material("a bundle of nettles, reeds or bark strips", ("typeclasses.timber.Stalks", "typeclasses.timber.Bark"))
FIBRES = Material("a bundle of fibres", "typeclasses.tools.Fibres")
CORD = Material("a cord", "typeclasses.tools.Cord")
CLAY = Material("a lump of clay", "typeclasses.tools.Clay")
SHIRT = Material("a shirt", "typeclasses.objects.Shirt")
SPEAR = Material("a spear", "typeclasses.tools.Spear")


def leather(count: int) -> Material:
    amount = "a small tanned hide" if count == 1 else f"tanned hide as big as {count} hare skins"
    return Material(amount, "typeclasses.hides.Hide", count)


@dataclass(frozen=True)
class Recipe:
    key: str
    typeclass: str
    materials: tuple[Material, ...]
    minutes: int
    needs_sharp: bool = False
    needs_fire: bool = False
    cutting: bool = False
    makes: int = 1
    pair: bool = False
    aliases: tuple[str, ...] = ()

    @property
    def uses(self) -> str:
        return ", ".join(material.label for material in self.materials)

    @property
    def needs(self) -> str:
        """All it takes, in words."""
        return f"{self.uses}{', something sharp' if self.needs_sharp else ''}{', a fire' if self.needs_fire else ''}"

    @property
    def named(self) -> str:
        """With its article, if it takes one: 'a spear', 'an arrow', 'hide boots'."""
        if self.pair:
            return self.key
        return f"{'an' if self.key[0] in 'aeiou' else 'a'} {self.key}"


TOOLS, HIDES = "typeclasses.tools", "typeclasses.hides"
RECIPES = {
    recipe.key: recipe
    for recipe in (
        Recipe("stone knife", f"{TOOLS}.StoneKnife", (STONE,), 30, cutting=True),
        Recipe("bundle of fibres", f"{TOOLS}.Fibres", (STALKS,), 30, aliases=("fibers", "fibre", "fiber")),
        Recipe("cord", f"{TOOLS}.Cord", (FIBRES,), 30),
        Recipe("snare", "world.creatures.snares.Snare", (CORD,), 10),
        Recipe("clay pot", "world.physical.liquid.ClayPot", (CLAY,), 120, needs_fire=True),
        Recipe("bandage", "world.health.treatment.Bandage", (SHIRT,), 10, makes=4),
        Recipe("spear", f"{TOOLS}.Spear", (POLE,), 90, needs_sharp=True, cutting=True),
        Recipe("fire-hardened spear", f"{TOOLS}.HardenedSpear", (SPEAR,), 30, needs_fire=True),
        Recipe("stone-tipped spear", f"{TOOLS}.StoneTippedSpear", (SPEAR, STONE, CORD), 60, cutting=True),
        Recipe("stone axe", f"{TOOLS}.StoneAxe", (STONE, POLE, CORD), 120, cutting=True),
        Recipe("sling", f"{TOOLS}.Sling", (Material("two cords", f"{TOOLS}.Cord", 2),), 30),
        Recipe("bow", f"{TOOLS}.Bow", (POLE, CORD), 240, needs_sharp=True, cutting=True),
        Recipe("arrow", f"{TOOLS}.Arrow", (POLE, STONE, CORD), 60, needs_sharp=True, cutting=True, makes=6),
        Recipe("hide mittens", f"{HIDES}.HideMittens", (leather(1), CORD), 60, needs_sharp=True, pair=True),
        Recipe("hide hood", f"{HIDES}.HideHood", (leather(1), CORD), 60, needs_sharp=True),
        Recipe("hide boots", f"{HIDES}.HideBoots", (leather(2), CORD), 120, needs_sharp=True, pair=True),
        Recipe("hide trousers", f"{HIDES}.HideTrousers", (leather(4), CORD), 180, needs_sharp=True, pair=True),
        Recipe("hide coat", f"{HIDES}.HideCoat", (leather(6), CORD), 300, needs_sharp=True),
    )
}


def find_recipe(name: str) -> Recipe | None:
    """The recipe called `name`: exactly, else by one of its words or its plural."""
    name = name.lower().strip().removeprefix("a ").removeprefix("an ")
    if not name:
        return None
    for wanted in (name, name.removesuffix("s")):
        if wanted in RECIPES:
            return RECIPES[wanted]
    return next((recipe for key, recipe in RECIPES.items() if name in (*key.split(), *recipe.aliases)), None)


def within_reach(maker) -> list:
    """What the maker could use up: carried, else lying by them; not the clothes on their back."""
    equipment = getattr(maker, "equipment", None)
    worn = equipment.all if equipment else []
    nearby = unpacked(obj for obj in maker.location.contents if obj != maker and proximity.together(maker, obj))
    return [obj for obj in (*carried(maker), *nearby) if obj not in worn]


def units(obj) -> int:
    return getattr(obj, "units", 1)


def gather(material: Material, things: list) -> list | None:
    """Enough of `material` among `things`, or None."""
    found, amount = [], 0
    for obj in things:
        if amount >= material.count:
            break
        if material.fits(obj):
            found.append(obj)
            amount += units(obj)
    return found if amount >= material.count else None


def wood_worth(recipe: Recipe, obj) -> float:
    """How good the wood of `obj` is for what is to be made; the best is used first."""
    trait = getattr(class_from_module(recipe.typeclass), "wood_as", "")
    species = species_of(obj)
    return getattr(species, trait) if trait and species else 0.0


def materials_for(recipe: Recipe, maker, wood: str = "") -> list[tuple[Material, list]]:
    """What to use up for `recipe`, of the kind of `wood` asked for. Raises ActionFailed
    naming what is missing."""
    things = sorted(within_reach(maker), key=lambda obj: -wood_worth(recipe, obj))
    if wood:
        things = [obj for obj in things if getattr(obj, "wood", None) in (None, wood)]
    chosen = []
    for material in recipe.materials:
        found = gather(material, things)
        if found is None:
            lacking = f"You have no {wood} for that. " if wood else ""
            raise ActionFailed(f"{lacking}You need {recipe.uses} to make {recipe.named}.")
        chosen.append((material, found))
        things = [obj for obj in things if obj not in found]
    return chosen


def use_up(material: Material, found: list) -> None:
    left = material.count
    for obj in found:
        used = min(left, units(obj))
        left -= used
        if used < units(obj):
            obj.cut_off(used)
        else:
            obj.delete()


class Make(Action):
    noun = "working"
    exertion = 0.3
    recipe_key = AttributeProperty(default="")
    wood = AttributeProperty(default="")
    plan_attributes = ("until", "recipe_key", "wood")

    @property
    def recipe(self) -> Recipe:
        return RECIPES[self.recipe_key]

    def progress_label(self) -> str:
        return f"Making {self.recipe.named}"

    def ensure_possible(self) -> list[tuple[Material, list]]:
        actor, recipe = self.actor, self.recipe
        found = materials_for(recipe, actor, self.wood)
        if recipe.needs_sharp and sharp_tool(actor) is None:
            raise ActionFailed(f"You need something sharp to make {recipe.named}.")
        if recipe.needs_fire and fire_by(actor) is None:
            raise ActionFailed(f"You need a fire burning right by you to make {recipe.named}.")
        return found

    def at_begin(self) -> float:
        self.ensure_possible()
        pace = 1 + 0.25 * skill_value(self.actor, SKILL)
        if not self.recipe.needs_sharp:
            return self.recipe.minutes * 60 / pace
        blade = sharp_tool(self.actor)
        return (self.recipe.minutes + hone_first(self.actor, blade)) * 60 / pace / blade.keenness

    def at_step(self) -> None:
        actor, recipe = self.actor, self.recipe
        using = self.ensure_possible()
        if recipe.needs_sharp:
            use_tool(actor, sharp_tool(actor), recipe.minutes * CUTTING_SHARE)
        wood = next((species_of(obj).key for _material, found in using for obj in found if species_of(obj)), None)
        for material, found in using:
            use_up(material, found)
        for _ in range(recipe.makes):
            made = create_object(recipe.typeclass, key=recipe.key, location=None)
            if wood and hasattr(made, "set_wood"):
                made.set_wood(wood)
                if made.wood_as and " " not in recipe.key:
                    made.key = f"{wood} {recipe.key}"
            lay_by(actor, made)
        if hasattr(actor, "practise"):
            actor.practise(SKILL, recipe.minutes / 60)
        if recipe.makes > 1:
            narrate(actor, f"$You() $conj(make) {recipe.makes} {recipe.key}s.")
        else:
            narrate(actor, "$You() $conj(make) $you(made).", made=made if recipe.pair else a(made))
        if recipe.cutting:
            may_slip(actor, recipe.minutes, SKILL)
        return None


def lay_by(actor, thing):
    """Put something new in a free hand, else down by `actor`."""
    held = getattr(actor, "held_items", None)
    thing.move_to(actor if held is not None and held.has_room_for(thing) else actor.location, quiet=True)
    if thing.location != actor:
        thing.move_to(actor.location, quiet=True)
        if proximity.uses_spots(actor.location):
            proximity.join([thing], actor)
    return thing


class Tan(Action):
    """Scrape a raw hide and smoke it soft over a fire: the bigger, the longer."""

    noun = "tanning"
    exertion = 0.4
    hide_id = AttributeProperty(default=None)

    def hide(self):
        found = search_object(f"#{self.hide_id}")
        if not found or not proximity.together(self.actor, found[0]):
            raise ActionFailed("The hide isn't here any more.")
        if found[0].tanned:
            raise ActionFailed("That hide is tanned already.")
        if sharp_tool(self.actor) is None:
            raise ActionFailed("You need something sharp to scrape it with.")
        if fire_by(self.actor) is None:
            raise ActionFailed("You need a fire burning right by you to smoke it over.")
        return found[0]

    def at_begin(self) -> float:
        return self.hide().units * TAN_MINUTES_PER_UNIT * 60 / (1 + 0.25 * skill_value(self.actor, SKILL))

    def at_step(self) -> None:
        hide = self.hide()
        practise(self.actor, SKILL, hide.units * TAN_MINUTES_PER_UNIT)
        use_tool(self.actor, sharp_tool(self.actor), hide.units * TAN_MINUTES_PER_UNIT * CUTTING_SHARE)
        narrate(self.actor, "$You() $conj(finish) tanning $you(hide).", hide=hide)
        hide.tan()
        return None
