"""Making simple things by hand out of what is within reach.

A `Recipe` says what it uses up, whether it needs something sharp or a fire, how long it takes and
what comes out. The `crafting` skill makes the work go faster and grows with it.
"""

from __future__ import annotations

from dataclasses import dataclass

from evennia import AttributeProperty, create_object

from world.actions import Action, ActionFailed
from world.actions.seek import skill_value
from world.creatures.hunting import sharp_tool
from world.geography import proximity
from world.health.accidents import may_slip
from world.living.cooking import fire_by
from world.living.selfcare import carried
from world.utils import a, narrate

SKILL = "crafting"


@dataclass(frozen=True)
class Recipe:
    key: str
    typeclass: str
    uses: str
    uses_typeclass: str
    minutes: int
    needs_sharp: bool = False
    needs_fire: bool = False
    cutting: bool = False
    makes: int = 1


RECIPES = {
    recipe.key: recipe
    for recipe in (
        Recipe("stone knife", "typeclasses.tools.StoneKnife", "a stone", "typeclasses.tools.Stone", 30, cutting=True),
        Recipe("cord", "typeclasses.tools.Cord", "a bundle of fibres", "typeclasses.tools.Fibres", 30),
        Recipe("snare", "world.creatures.snares.Snare", "a cord", "typeclasses.tools.Cord", 10),
        Recipe("clay pot", "world.physical.liquid.ClayPot", "a lump of clay", "typeclasses.tools.Clay", 120, needs_fire=True),
        Recipe("spear", "typeclasses.tools.Spear", "a piece of firewood", "typeclasses.light.Firewood", 90, True, cutting=True),
        Recipe("bandage", "world.health.treatment.Bandage", "a shirt", "typeclasses.objects.Shirt", 10, makes=4),
    )
}


def find_recipe(name: str) -> Recipe | None:
    name = name.lower().strip().removeprefix("a ")
    return next((recipe for key, recipe in RECIPES.items() if name and (name == key or name in key.split())), None)


def material_for(recipe: Recipe, maker):
    """The first thing in reach that `recipe` can use up: carried, else lying by the maker.
    Clothes on the maker's back are left alone."""
    equipment = getattr(maker, "equipment", None)
    worn = equipment.all if equipment else []
    nearby = [obj for obj in maker.location.contents if obj != maker and proximity.together(maker, obj)]
    for obj in (*carried(maker), *nearby):
        if obj not in worn and obj.is_typeclass(recipe.uses_typeclass, exact=False):
            return obj
    return None


class Make(Action):
    noun = "working"
    exertion = 0.3
    recipe_key = AttributeProperty(default="")

    @property
    def recipe(self) -> Recipe:
        return RECIPES[self.recipe_key]

    def progress_label(self) -> str:
        return f"Making a {self.recipe_key}"

    def ensure_possible(self):
        actor, recipe = self.actor, self.recipe
        material = material_for(recipe, actor)
        if material is None:
            raise ActionFailed(f"You need {recipe.uses} to make a {recipe.key}.")
        if recipe.needs_sharp and sharp_tool(actor) is None:
            raise ActionFailed(f"You need something sharp to make a {recipe.key}.")
        if recipe.needs_fire and fire_by(actor) is None:
            raise ActionFailed(f"You need a fire burning right by you to make a {recipe.key}.")
        return material

    def at_begin(self) -> float:
        self.ensure_possible()
        return self.recipe.minutes * 60 / (1 + 0.25 * skill_value(self.actor, SKILL))

    def at_step(self) -> None:
        actor, recipe = self.actor, self.recipe
        material = self.ensure_possible()
        material.delete()
        for _ in range(recipe.makes):
            made = self.make_one()
        if hasattr(actor, "practise"):
            actor.practise(SKILL, recipe.minutes / 60)
        if recipe.cutting:
            may_slip(actor, recipe.minutes, SKILL)
        if recipe.makes > 1:
            narrate(actor, f"$You() $conj(make) {recipe.makes} {recipe.key}s.")
        else:
            narrate(actor, "$You() $conj(make) $you(made).", made=a(made))
        return None

    def make_one(self):
        """One of what the recipe gives, in a free hand or by the maker."""
        actor, recipe = self.actor, self.recipe
        made = create_object(recipe.typeclass, key=recipe.key, location=None)
        held = getattr(actor, "held_items", None)
        made.move_to(actor if held is not None and held.available_slots else actor.location, quiet=True)
        if made.location != actor:
            made.move_to(actor.location, quiet=True)
            if proximity.uses_spots(actor.location):
                proximity.join([made], actor)
        return made
