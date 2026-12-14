"""Objects that hold other objects, limited by volume and by weight."""

from evennia import AttributeProperty


def is_container(obj) -> bool:
    return obj.tags.has("container", category="container")


class ContainerMixin:
    """Holds other objects.

    Volume and weight are checked independently: a sack fills up with feathers
    long before they get too heavy for it, and a pouch tears under stones long
    before it is full. Flexible containers (`container_rigid` False) swell with
    their contents.
    """

    container_volume = AttributeProperty(default=10000)
    container_weight_limit = AttributeProperty(default=5000)
    container_rigid = AttributeProperty(default=False)
    container_locked = AttributeProperty(default=False)

    def at_object_creation(self):
        super().at_object_creation()
        self.tags.add("container", category="container")

    def is_locked(self) -> bool:
        return self.container_locked

    @property
    def free_volume(self):
        return self.container_volume - self.volume.contents

    def is_too_big(self, item) -> bool:
        """The item would not fit even in the empty container."""
        return item.volume.total > self.container_volume

    def is_full(self, item=None) -> bool:
        """No room left for `item` (or for anything, without one)."""
        needed = item.volume.total if item is not None else 1
        return needed > self.free_volume

    def is_too_heavy(self, item) -> bool:
        contents_weight = self.weight.total - self.weight.value
        return contents_weight + item.weight.total > self.container_weight_limit

    def can_hold_item(self, item) -> bool:
        return not (self.is_locked() or self.is_full(item) or self.is_too_heavy(item))

    def at_pre_object_receive(self, obj, source_location, **kwargs):
        if not self.can_hold_item(obj):
            return False
        return super().at_pre_object_receive(obj, source_location, **kwargs)
