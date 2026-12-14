"""Foraging: search the area's resources for something to eat."""

from random import random

from evennia import create_object

from .command import Command

SKILL_VALUES = {"untrained": 0, "novice": 1, "journeyman": 2, "master": 3}
EFFORT = 2


def skill_value(caller, skill_key: str) -> int:
    label = caller.get_skill_level_label(skill_key) if hasattr(caller, "get_skill_level_label") else "untrained"
    return SKILL_VALUES.get((label or "untrained").lower(), 0)


def find_resource(location, kind: str):
    for obj in location.contents:
        if obj.tags.has(f"resource:{kind}", category="system") and not obj.is_depleted:
            return obj
    return None


def success_chance(skill: int, quality: int) -> float:
    base = 0.05 if skill == 0 else 0.2
    return base + 0.15 * max(skill - 1, 0) + 0.1 * (quality - 1)


class CmdForage(Command):
    """Search the area for something to eat.

    Usage:
      forage

    Success depends on your foraging skill and how rich the area is. What you
    find ends up in your hand, so keep one free.
    """

    key = "forage"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller

        if hasattr(caller, "held_items") and not caller.held_items.available_slots:
            return caller.msg("Your hands are full.")

        if hasattr(caller, "tiredness"):
            caller.tiredness.increase(EFFORT)

        resource = find_resource(caller.location, "foraging")
        if not resource:
            return caller.msg("You find nothing edible here.")

        skill = skill_value(caller, "foraging")
        quality = max(1, min(int(resource.db.quality or 1), 3))
        if random() > success_chance(skill, quality):
            return caller.msg("You search around but find nothing this time.")

        food = create_object("typeclasses.objects.Food", key=resource.db.yields or "wild berries", location=caller.location)
        food.food.set_calories(5 * (1 + skill + quality))
        if food.key.endswith("s"):
            food.tags.add("plural", category="grammar")
        food.move_to(caller, quiet=True)
        resource.db.abundance = max(int(resource.db.abundance or 1) - 1, 0)

        self.send_room_message("$You() $conj(find) $obj(food).", mapping={"food": food})
        if resource.is_depleted:
            caller.location.msg_contents("The area looks picked clean.")
