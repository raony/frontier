"""Foraging: search the area's resources for something to eat."""

from evennia import create_object

from world.actions import ActionFailed
from world.actions.seek import Seek, skill_value

from .command import Command

FORAGE_MINUTES = 10
EFFORT = 2


def has_free_hand(creature) -> bool:
    holding = getattr(creature, "held_items", None)
    return holding is None or bool(holding.available_slots)


def find_resource(location, kind: str):
    for obj in location.contents:
        if obj.tags.has(f"resource:{kind}", category="system") and not obj.is_depleted:
            return obj
    return None


def success_chance(skill: int, quality: int) -> float:
    base = 0.05 if skill == 0 else 0.2
    return base + 0.15 * max(skill - 1, 0) + 0.1 * (quality - 1)


class Forage(Seek):
    """Search the area for something to eat; the outcome comes when the search is over."""

    noun = "foraging"
    minutes = FORAGE_MINUTES
    effort = EFFORT
    nothing_found = "You search around but find nothing this time."

    def ensure_possible(self) -> None:
        if not has_free_hand(self.actor):
            raise ActionFailed("Your hands are full.")

    def candidates(self) -> list:
        resource = find_resource(self.actor.location, "foraging")
        if not resource:
            raise ActionFailed("You find nothing edible here.")
        return [resource]

    def chance(self, resource) -> float:
        quality = max(1, min(int(resource.db.quality or 1), 3))
        return success_chance(skill_value(self.actor, "foraging"), quality)

    def at_found(self, resource) -> None:
        actor = self.actor
        location = actor.location
        skill = skill_value(actor, "foraging")
        quality = max(1, min(int(resource.db.quality or 1), 3))
        food = create_object("typeclasses.objects.Food", key=resource.db.yields or "wild berries", location=location)
        food.food.set_calories(5 * (1 + skill + quality))
        if food.key.endswith("s"):
            food.tags.add("plural", category="grammar")
        food.move_to(actor, quiet=True)
        resource.db.abundance = max(int(resource.db.abundance or 1) - 1, 0)
        location.msg_contents("$You() $conj(find) $obj(food).", from_obj=actor, mapping={"food": food})
        if resource.is_depleted:
            location.msg_contents("The area looks picked clean.")


class CmdForage(Command):
    """Search the area for something to eat.

    Usage:
      forage

    Searching takes a while (about ten minutes of game time); `stop` gives up.
    Success depends on your foraging skill and how rich the area is. What you
    find ends up in your hand, so keep one free.
    """

    key = "forage"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        if not hasattr(caller, "actions"):
            return caller.msg("You can't forage.")
        try:
            caller.actions.start(Forage)
        except ActionFailed as failed:
            return caller.msg(str(failed))
        self.send_room_message("$You() $conj(start) searching the area for something to eat.")
