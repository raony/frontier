"""Equipment system exceptions."""


class NotInInventoryError(Exception):
    """The item is not carried by the wearer."""


class CannotWearError(Exception):
    """The item cannot be worn by this wearer (not wearable, wrong anatomy, missing part)."""


class MissingBodyPartError(CannotWearError):
    """The wearer lacks a body part the item would cover."""


class AlreadyEquippedError(Exception):
    """Another worn item already covers one of the slots. `args[0]` is that item."""

    @property
    def worn(self):
        return self.args[0] if self.args else None


class CoveredError(Exception):
    """An outer layer is in the way: take it off first. `args[0]` is that item."""

    @property
    def over(self):
        return self.args[0] if self.args else None


class CannotGrabError(Exception):
    """The holder cannot take the item in hand."""


class HandsFullError(CannotGrabError):
    """Not enough free grasping parts right now."""


class TooHeavyError(CannotGrabError):
    """Even every grasping part together cannot lift the item."""
