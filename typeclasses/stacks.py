"""Several of the same thing carried as one: a stack in the hands, a bundle tied with cord.

Both hold the real things, so whatever looks through what someone carries (recipes, fires,
meals) finds them there. A `Stack` exists only in the hands of whoever made it: put down or
packed away it comes apart, and with one thing left it is just that thing. A `Bundle` is tied:
it stays together anywhere, and goes on the back.
"""

from evennia import AttributeProperty, create_object

from world.equipment.stacking import TIES, Together, counted_mix
from world.geography import proximity

from .objects import Item, WearableItem

CATEGORY = "stack"


class Stack(Together, Item):
    """A handful or an armful of the same thing."""

    counted = True

    def rename(self) -> None:
        self.key = counted_mix(self.pieces)
        self.aliases.clear()
        self.aliases.add(list({name for piece in self.pieces for name in (piece.key, *piece.aliases.all())}))

    def settle(self) -> None:
        if self.pk is None or self.ndb.coming_apart:
            return
        pieces, holder = self.pieces, self.location
        held = getattr(holder, "held_items", None)
        if len(pieces) > 1:
            self.rename()
            if held is not None:
                held.fit_grip(self)
            return
        self.ndb.coming_apart = True
        slots = held.get_slots_for(self) if held is not None else []
        if held is not None:
            held.remove(self)
        for piece in pieces:
            piece.move_to(holder, quiet=True, move_type="hold")
            if held is not None:
                held.add(piece, slots[: held.slots_needed(piece)])
        self.delete()

    def at_post_move(self, source_location, move_type="move", **kwargs):
        super().at_post_move(source_location, move_type=move_type, **kwargs)
        if self.location is not None and not hasattr(self.location, "held_items") and not self.ndb.coming_apart:
            self.lay_out(self.location)
            self.delete()


class Bundle(Together, WearableItem):
    """Tied up with `tie`, to be slung on the back."""

    conspicuous = True
    comes_off_on_the_ground = True
    wear_location = AttributeProperty(default="shoulders", category="equipment")
    tie = AttributeProperty(default="cord", category=CATEGORY)

    def rename(self) -> None:
        self.key = f"bundle of {self.holds()}"

    def settle(self) -> None:
        if self.pk is None or self.ndb.coming_apart:
            return
        if self.pieces:
            return self.rename()
        self.ndb.coming_apart = True
        self.give_back_tie()
        self.delete()

    def give_back_tie(self):
        """What held it together, in the hands of whoever has it or on the ground by it."""
        ground = proximity.on_the_ground(self)
        tie = create_object(TIES[self.tie], key=self.tie, location=None)
        held = getattr(ground, "held_items", None)
        if held is not None and held.has_room_for(tie):
            tie.move_to(ground, quiet=True)
        elif ground.location is not None:
            tie.move_to(ground.location, quiet=True)
            if proximity.uses_spots(ground.location):
                proximity.join([tie], ground)
        return tie

    def open_up(self, person) -> list:
        """Undo it: everything comes to lie on the ground by `person`. Returns the pieces."""
        location = person.location
        self.give_back_tie()
        self.ndb.coming_apart = True
        pieces = self.pieces
        for piece in pieces:
            piece.move_to(location, quiet=True, move_type="drop", move_hooks=False)
            if proximity.uses_spots(location):
                proximity.join([piece], person)
        self.delete()
        return pieces
