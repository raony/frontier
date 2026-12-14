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
