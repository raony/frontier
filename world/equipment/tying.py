"""Tying things into a bundle with cord or fibres, to carry on the back."""

from __future__ import annotations

from evennia import AttributeProperty, create_object

from world.actions import Action, ActionFailed
from world.geography import proximity
from world.utils import a, matching, narrate

from .stacking import TIES, is_stack, unpacked

TIE_MINUTES = 3
MOST_GRAMS = 36000
MOST_VOLUME = 80000


def can_be_tied(obj) -> bool:
    return getattr(obj, "stackable", False) or getattr(obj, "ties_alone", False)


def fits_in_one(things: list, limit: float) -> list:
    """As many of `things` as one can still get on one's back."""
    chosen, grams, volume = [], 0, 0
    for thing in things:
        grams, volume = grams + thing.weight.total, volume + thing.volume.total
        if len(chosen) >= limit or grams > MOST_GRAMS or volume > MOST_VOLUME:
            break
        chosen.append(thing)
    return chosen


class Tie(Action):
    """Tie up what is called `wanted`, out of the hands and off the ground, `limit` at most."""

    noun = "tying a bundle"
    strenuous = False
    wanted = AttributeProperty(default="")
    limit = AttributeProperty(default=0)

    def tie(self):
        from world.living.selfcare import carried

        actor = self.actor
        near = [obj for obj in actor.location.contents if obj != actor and proximity.together(actor, obj)]
        for key, typeclass in TIES.items():
            for obj in (*carried(actor), *near):
                if obj.is_typeclass(typeclass, exact=False):
                    return key, obj
        raise ActionFailed("You need a cord or some fibres to tie it with.")

    def things(self, tie) -> list:
        from typeclasses.stacks import Bundle

        actor = self.actor
        near = [obj for obj in actor.location.contents if obj != actor and proximity.together(actor, obj)]
        reach = [obj for obj in (*actor.held_items.all, *near) if not isinstance(obj, Bundle)]
        named = matching(actor, self.wanted, reach)
        named = [*(obj for obj in named if is_stack(obj)), *(obj for obj in named if not is_stack(obj))]
        found = [obj for obj in unpacked(named) if can_be_tied(obj) and obj != tie]
        if not found:
            raise ActionFailed(f"You have no {self.wanted} by you that you could tie up.")
        chosen = fits_in_one(found, self.limit or float("inf"))
        if not chosen:
            raise ActionFailed("That is too heavy to carry on your back.")
        return chosen

    def at_begin(self) -> float:
        _key, tie = self.tie()
        self.things(tie)
        return TIE_MINUTES * 60

    def at_step(self) -> None:
        from typeclasses.stacks import Bundle

        actor = self.actor
        key, tie = self.tie()
        things = self.things(tie)
        bundle = create_object(Bundle, key="bundle", location=None)
        bundle.tie = key
        for thing in things:
            thing.move_to(bundle, quiet=True, move_type="tie")
        tie.delete()
        bundle.rename()
        held = actor.held_items
        if held.has_room_for(bundle):
            bundle.move_to(actor, quiet=True)
        else:
            bundle.move_to(actor.location, quiet=True)
            if proximity.uses_spots(actor.location):
                proximity.join([bundle], actor)
        narrate(actor, "$You() $conj(tie) up $you(bundle).", bundle=a(bundle))
        return None
