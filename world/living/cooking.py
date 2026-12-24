"""Work by a fire: roasting, drying meat over it, boiling water.

All of it needs a fire burning (or glowing) right by the cook. A cook with firewood in
reach keeps the fire going.
"""

from __future__ import annotations

import random

from evennia import AttributeProperty, search_object

from world.actions import Action, ActionFailed
from world.actions.seek import skill_value
from world.geography import proximity
from world.health.accidents import may_burn
from world.utils import narrate

from . import foods

SKILL = "cooking"
ROAST_MINUTES = 20
DRY_HOURS = 6
BOIL_MINUTES = 15
AT_ONCE = {foods.COOKED: 4, foods.DRIED: 12}
BURNS = 0.2
BURNS_LESS_PER_SKILL = 0.08


def fire_by(creature):
    """The burning campfire the creature is right by, if any."""
    return next(
        (
            obj
            for obj in creature.location.contents
            if obj.is_typeclass("typeclasses.light.Campfire", exact=False)
            and obj.light.is_lit
            and proximity.together(creature, obj)
        ),
        None,
    )


def in_reach(creature) -> list:
    from .selfcare import carried

    nearby = [obj for obj in creature.location.contents if obj != creature and proximity.together(creature, obj)]
    return [*carried(creature), *nearby]


def suits(state: str, obj) -> bool:
    """Whether `obj` can be roasted (COOKED) or dried (DRIED)."""
    food = getattr(obj, "food", None)
    if food is None or not hasattr(food, "kind") or food.calories <= 0:
        return False
    if state == foods.DRIED:
        return food.kind.meat and food.state in (foods.RAW, foods.COOKED)
    return food.kind.cooked is not None and food.state == foods.RAW


class FiresideAction(Action):
    """Something done over a fire, which the actor feeds while there is wood in reach."""

    strenuous = False

    def fire(self):
        fire = fire_by(self.actor)
        if fire is None:
            raise ActionFailed("You need a fire burning right by you.")
        return fire

    def tend(self) -> None:
        from world.light.commands import find_firewood

        fire = self.fire()
        if not fire.is_embers and fire.light.fuel > 1200:
            return
        wood = find_firewood(self.actor)
        if wood:
            fire.light.add_fuel(wood.fuel_value)
            wood.delete()
            narrate(self.actor, "$You() $conj(put) another piece of wood on the fire.")


class Cook(FiresideAction):
    """Roast (or dry) every piece of one kind of food in reach, a few at a time."""

    noun = "cooking"
    food_key = AttributeProperty(default="")
    state = AttributeProperty(default=foods.COOKED)
    hours_left = AttributeProperty(default=0)

    def progress_label(self) -> str:
        return "Drying meat" if self.state == foods.DRIED else "Cooking"

    def pieces(self) -> list:
        """The pieces that go over the fire next."""
        found = [obj for obj in in_reach(self.actor) if obj.key == self.food_key and suits(self.state, obj)]
        return found[: AT_ONCE[self.state]]

    def at_begin(self) -> float:
        self.fire()
        if not self.pieces():
            raise ActionFailed("There is nothing left to put over the fire.")
        self.tend()
        if self.state == foods.DRIED:
            self.hours_left = DRY_HOURS
            return 3600
        return ROAST_MINUTES * 60

    def at_step(self) -> float | None:
        actor = self.actor
        self.tend()
        if self.state == foods.DRIED and self.hours_left > 1:
            self.hours_left -= 1
            return 3600
        pieces = self.pieces()
        burnt = 0
        for piece in pieces:
            state = self.state
            if state == foods.COOKED and random.random() < BURNS - BURNS_LESS_PER_SKILL * skill_value(actor, SKILL):
                state = foods.BURNT
                burnt += 1
            piece.food.prepare(state)
        if hasattr(actor, "practise"):
            actor.practise(SKILL, (DRY_HOURS / 3 if self.state == foods.DRIED else ROAST_MINUTES / 60))
        if pieces:
            name = self.food_key.removeprefix("raw ")
            narrate(actor, f"$You() $conj(take) {self.amount(len(pieces))} of {name} off the fire.")
        if burnt:
            actor.msg("You let some of it burn." if burnt < len(pieces) else "You let it burn.")
            may_burn(actor)
        try:
            return self.at_begin()
        except ActionFailed:
            return None

    @staticmethod
    def amount(count: int) -> str:
        return "a piece" if count == 1 else f"{count} pieces"


class Boil(FiresideAction):
    """Boil the water in a vessel, which makes it safe. A pot goes on the fire; a skin
    needs a hot stone dropped in, which takes twice as long."""

    noun = "boiling water"
    vessel_id = AttributeProperty(default=None)

    def vessel(self):
        found = search_object(f"#{self.vessel_id}")
        if not found or not proximity.together(self.actor, found[0]):
            raise ActionFailed("You don't have it by you any more.")
        if not found[0].liquid or found[0].liquid.type != "water":
            raise ActionFailed("There is no water in it.")
        return found[0]

    def at_begin(self) -> float:
        self.fire()
        vessel = self.vessel()
        self.tend()
        if getattr(vessel, "heatproof", False):
            return BOIL_MINUTES * 60
        if not any(obj.is_typeclass("typeclasses.tools.Stone", exact=False) for obj in in_reach(self.actor)):
            raise ActionFailed("It would burn on the fire. With a stone to heat and drop in, you could boil it.")
        return 2 * BOIL_MINUTES * 60

    def at_step(self) -> None:
        self.fire()
        vessel = self.vessel()
        vessel.liquid.taint = 0.0
        if hasattr(self.actor, "practise"):
            self.actor.practise(SKILL, BOIL_MINUTES / 60)
        narrate(self.actor, "$You() $conj(boil) the water in $you(vessel).", vessel=vessel)
        return None


class Meal(Action):
    """Eat your fill of one kind of food, bite after bite."""

    noun = "eating"
    strenuous = False
    food_key = AttributeProperty(default="")
    MINUTES_PER_BITE = 3

    def piece(self):
        return next(
            (
                obj
                for obj in in_reach(self.actor)
                if obj.key == self.food_key and hasattr(obj, "food") and hasattr(obj.food, "eat") and obj.food.calories > 0
            ),
            None,
        )

    def at_begin(self) -> float:
        if self.piece() is None:
            raise ActionFailed("There is nothing left to eat.")
        if self.actor.hunger.room <= 0:
            raise ActionFailed("You are full; you can't eat any more just now.")
        return self.MINUTES_PER_BITE * 60

    def at_step(self) -> float | None:
        actor, piece = self.actor, self.piece()
        if piece is None:
            return None
        piece.food.eat(actor)
        if actor.hunger.room > 0 and actor.hunger.wanted > 0 and self.piece() is not None:
            return self.MINUTES_PER_BITE * 60
        narrate(actor, "$You() $conj(finish) eating.")
        return None


