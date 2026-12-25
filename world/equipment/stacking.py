"""What goes together in a stack or a bundle (`typeclasses.stacks`), and looking into them."""

from __future__ import annotations

from evennia.utils.utils import iter_to_str

from world.geography import proximity
from world.utils import counted, matching

TIES = {"cord": "typeclasses.tools.Cord", "bundle of fibres": "typeclasses.tools.Fibres"}


def alike(one, other) -> bool:
    """Whether two things go in one stack."""
    return (
        getattr(one, "stackable", False)
        and one.key == other.key
        and one.typeclass_path == other.typeclass_path
        and not one.tags.has("equipped", category="equipment")
        and not other.tags.has("equipped", category="equipment")
    )


def is_stack(obj) -> bool:
    """Whether `obj` is several things held as one (`typeclasses.stacks.Stack`)."""
    return bool(getattr(obj, "counted", False))


def counted_mix(pieces: list) -> str:
    """'three oak poles and a hazel pole'."""
    kinds: dict[str, list] = {}
    for piece in pieces:
        kinds.setdefault(piece.key, []).append(piece)
    return iter_to_str([counted(kind[0], len(kind)) for kind in kinds.values()])


def called(searcher, name: str, stack) -> list:
    """The pieces of a stack that `name` fits best: a stack can hold raw meat and roast."""
    return matching(searcher, name, stack.pieces) or stack.pieces


def renamed(obj) -> None:
    """`obj` is called something else now; so may be the stack or bundle it is in."""
    if isinstance(obj.location, Together):
        obj.location.rename()


def unpacked(things) -> list:
    """`things`, with what is in any stack or bundle among them in its place."""
    return [piece for obj in things for piece in (obj.contents if isinstance(obj, Together) else (obj,))]


class Together:
    """What stacks and bundles share: named after what is in them, as heavy and as bulky."""

    default_weight = 0
    default_volume = 0
    container_rigid = False

    @property
    def pieces(self) -> list:
        return [obj for obj in self.contents if obj.pk]

    def holds(self) -> str:
        """'three oak poles', 'six poles' of several woods, 'five things'."""
        pieces = self.pieces
        keys = {piece.key for piece in pieces}
        if len(keys) == 1:
            return counted(pieces[0], len(pieces))
        nouns = {key.split()[-1] for key in keys}
        noun = nouns.pop() if len(nouns) == 1 else "thing"
        return counted(noun, len(pieces))

    def get_display_desc(self, looker, **kwargs):
        pieces = self.pieces
        return pieces[0].get_display_desc(looker, **kwargs) if pieces else super().get_display_desc(looker, **kwargs)

    def rename(self) -> None:
        raise NotImplementedError

    def settle(self) -> None:
        """Something was taken out of it."""
        raise NotImplementedError

    def lay_out(self, destination) -> list:
        """Put the pieces down in `destination`, by this if it lies there."""
        pieces = self.pieces
        self.ndb.coming_apart = True
        for piece in pieces:
            piece.move_to(destination, quiet=True, move_type="drop", move_hooks=False)
            if proximity.uses_spots(destination):
                proximity.join([piece], self)
        return pieces
