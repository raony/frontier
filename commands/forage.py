"""Foraging: search the area for something to eat.

What is found comes from a builder-placed Resource if there is one, else from the
land itself (`world.geography.forage.LandForage`, from the region's forage quality).
"""

import random

from evennia import create_object

from world import gameclock
from world.actions import ActionFailed
from world.actions.seek import Seek, skill_value

from .command import Command

FORAGE_MINUTES = 10
EFFORT = 2
LONGEST_STINT_HOURS = 24
HANDFUL_KCAL = {
    "wild berries": 30,
    "wild onions": 20,
    "hazelnuts": 190,
    "mushrooms": 15,
    "sorrel leaves": 10,
    "pine nuts": 190,
    "cattail roots": 80,
    "mussels": 80,
}
DEFAULT_KCAL = 40


def find_kcal(name: str, skill: int, quality: int) -> float:
    """Kilocalories in one find: a handful, more for a skilled forager on rich land."""
    return HANDFUL_KCAL.get(name, DEFAULT_KCAL) * (1 + 0.5 * skill + 0.5 * (quality - 1))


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
        location = self.actor.location
        resource = find_resource(location, "foraging")
        if resource:
            return [resource]
        land = getattr(location, "land_forage", None)
        if land is None or not land.edible:
            raise ActionFailed("You find nothing edible here.")
        if land.is_depleted:
            raise ActionFailed("The area has been picked clean; give it time to grow back.")
        return [land]

    def chance(self, source) -> float:
        return success_chance(skill_value(self.actor, "foraging"), quality_of(source))

    def at_found(self, source) -> None:
        actor = self.actor
        location = actor.location
        skill = skill_value(actor, "foraging")
        quality = quality_of(source)
        food = create_object("typeclasses.objects.Food", key=yield_of(source), location=location)
        food.food.set_calories(find_kcal(food.key, skill, quality))
        if food.key.endswith("s"):
            food.tags.add("plural", category="grammar")
        food.move_to(actor, quiet=True)
        use_up(source)
        location.msg_contents("$You() $conj(find) $obj(food).", from_obj=actor, mapping={"food": food})
        if self.on_stint:
            from world.equipment.commands.carry import stow

            stow(actor, food)
        if source.is_depleted:
            location.msg_contents("The area looks picked clean.")


def quality_of(source) -> int:
    if hasattr(source, "db"):
        return max(1, min(int(source.db.quality or 1), 3))
    return source.quality


def yield_of(source) -> str:
    if hasattr(source, "db"):
        return source.db.yields or "wild berries"
    return random.choice(source.yields)


def use_up(source) -> None:
    if hasattr(source, "db"):
        source.db.abundance = max(int(source.db.abundance or 1) - 1, 0)
    else:
        source.take()


class CmdForage(Command):
    """Search the area for something to eat.

    Usage:
      forage
      forage <time>        keep at it for a while: forage 4h, forage 90m

    One search takes about ten minutes of game time; `stop` gives up. Success
    depends on your foraging skill and how rich the land is. What you find
    ends up in your hand, so keep one free. Foraging for a while, you search
    again and again until the time is up, putting what you find away in your
    pack, resting when you grow tired and drinking and eating from what you
    carry. An area picked clean grows back over a couple of days.
    """

    key = "forage"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        if not hasattr(caller, "actions"):
            return caller.msg("You can't forage.")
        args = self.args.strip()
        attributes = {}
        if args:
            seconds = gameclock.parse_span(args)
            if seconds is None:
                return caller.msg("Forage for how long? For example: forage 4h, forage 90m.")
            if seconds < FORAGE_MINUTES * 60:
                return caller.msg(f"One search alone takes about {FORAGE_MINUTES} minutes.")
            if seconds > LONGEST_STINT_HOURS * 3600:
                return caller.msg("You can't plan that far ahead; a day at most.")
            attributes["until"] = gameclock.now_seconds() + seconds
        try:
            caller.actions.start(Forage, **attributes)
        except ActionFailed as failed:
            return caller.msg(str(failed))
        self.send_room_message("$You() $conj(start) searching the area for something to eat.")
        if args:
            caller.msg(f"You mean to keep at it for {gameclock.describe_span_and_real(seconds)}.")
