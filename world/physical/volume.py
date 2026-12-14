"""Volume of objects, in millilitres."""

from evennia.utils.utils import lazy_property

CATEGORY = "physical"


class VolumeHandler:
    """An object's own volume (`value`) and the room it takes up (`total`).

    A flexible container (a sack) swells with what it holds; a rigid one (a
    chest) takes up its own volume however full it is.
    """

    def __init__(self, obj):
        self.obj = obj

    @property
    def value(self):
        return self.obj.attributes.get("volume", default=0, category=CATEGORY)

    @value.setter
    def value(self, value):
        self.obj.attributes.add("volume", value, category=CATEGORY)

    @property
    def contents(self):
        return sum(item.volume.total for item in self.obj.contents if hasattr(item, "volume"))

    @property
    def total(self):
        if getattr(self.obj, "container_rigid", True):
            return self.value
        return self.value + self.contents


class VolumeMixin:
    default_volume = 0

    @lazy_property
    def volume(self):
        return VolumeHandler(self)

    def at_object_creation(self):
        super().at_object_creation()
        self.volume.value = self.default_volume
