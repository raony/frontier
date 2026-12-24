"""Going to known water when the skins run dry, and back to work.

A journey there along remembered ways, a drink and every skin filled, and the way
back to whatever the walker left (a pile of wood, a mark); then the work that was put
aside for it (`resume`) goes on.
"""

from __future__ import annotations

from evennia import AttributeProperty, search_object

from world.actions import ActionFailed
from world.living import selfcare

from . import proximity
from .memory import known_path, leg_minutes, nearest_water
from .places import Area
from .travel import Travel

FARTHEST_MINUTES = 180
DRINK_MINUTES = 5


class FetchWater(Travel):
    noun = "fetching water"
    mode = AttributeProperty(default="path")
    source_id = AttributeProperty(default=None)
    home_id = AttributeProperty(default=None)
    anchor_id = AttributeProperty(default=None)
    going_back = AttributeProperty(default=False)
    by_the_water = AttributeProperty(default=False)

    def needs_sleep(self) -> bool:
        """Thirst comes first."""
        return False

    def progress_label(self) -> str:
        return "Going back" if self.going_back else "Fetching water"

    def at_begin(self) -> float:
        if self.path:
            return super().at_begin()
        return self.head_for_mark() or self.drink_soon()

    def drink_soon(self) -> float:
        self.by_the_water = True
        return DRINK_MINUTES * 60

    def at_arrival(self) -> float | None:
        self.path = list(self.path)[1:]
        if self.path:
            return self.plan_leg()
        ahead = self.head_for_mark()
        if ahead is not None or self.going_back:
            return ahead
        return self.drink_soon()

    def at_step(self) -> float | None:
        if self.by_the_water:
            self.by_the_water = False
            self.drink_and_fill()
            return self.head_back()
        if self.approaching:
            self.approaching = False
            if self.going_back:
                return self.come_back()
            self.walk_up_to_mark()
            return self.drink_soon()
        return super().at_step()

    def come_back(self) -> None:
        """Up to what was left behind, if it is still there."""
        try:
            self.walk_up_to_mark()
        except ActionFailed:
            pass

    def drink_and_fill(self) -> None:
        source = search_object(f"#{self.source_id}")
        if not source or not proximity.together(self.actor, source[0]):
            raise ActionFailed("You can't find the water any more.")
        selfcare.drink_from(self.actor, source[0], source[0])
        selfcare.fill_skins(self.actor, source[0])

    def head_back(self) -> float | None:
        self.going_back = True
        self.approach_id = self.anchor_id
        self.target_name = "where you left off"
        home = search_object(f"#{self.home_id}")
        if not home:
            return None
        if home[0] == self.actor.location:
            return self.head_for_mark()
        self.path = known_path(self.actor, self.actor.location, home[0], cost=leg_minutes) or []
        return self.plan_leg() if self.path else None

    def interrupt(self, narrate: bool = True) -> None:
        self.resume = None
        super().interrupt(narrate=narrate)


def left_by(person):
    """Something small lying by the person, to come back to."""
    for obj in proximity.members(person.location, proximity.spot_of(person)):
        if obj != person and not obj.tags.has("living_being", category="living_state"):
            return obj
    return None


def fetch_water(person) -> bool:
    """Put the current stint aside and go for the nearest known water. True if they set off."""
    current = person.actions.current
    if current is None or not current.on_stint or not isinstance(person.location, Area):
        return False
    water = nearest_water(person)
    if water is None or water[2] > FARTHEST_MINUTES:
        return False
    source, path, _minutes = water
    anchor = left_by(person)
    plan = current.plan()
    person.actions.interrupt(narrate=False)
    try:
        person.actions.start(
            FetchWater,
            path=path,
            source_id=source.id,
            approach_id=source.id,
            target_name=source.key,
            home_id=person.location.id,
            anchor_id=anchor.id if anchor else None,
            resume=plan,
        )
    except ActionFailed as failed:
        person.msg(str(failed))
        person.actions.resume(plan)
        return False
    person.location.msg_contents("$You() $conj(set) off to fetch water.", from_obj=person)
    return True
