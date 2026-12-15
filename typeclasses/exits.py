"""
Exits

Exits are connectors between Rooms. An exit always has a destination property
set and has a single command defined on itself with the same name as its key,
for allowing Characters to traverse the exit to its destination.

"""

from evennia.objects.objects import DefaultExit
from evennia import AttributeProperty

from .objects import ObjectParent

EASY_COST = 2
HARD_COST = 6


class Exit(ObjectParent, DefaultExit):
    """Base exit connecting two rooms with effort cost on traverse."""

    tiredness_cost = AttributeProperty(default=0)

    def at_post_traverse(self, traversing_object, source_location, **kwargs):
        """Tire the traveller by `tiredness_cost`, scaled by what it carries."""
        super().at_post_traverse(traversing_object, source_location, **kwargs)
        cost = self.tiredness_cost or 0
        if cost and hasattr(traversing_object, "tiredness"):
            if hasattr(traversing_object, "movement_cost"):
                cost = traversing_object.movement_cost(cost)
            traversing_object.tiredness.increase(cost)


class EasyExit(Exit):
    """Exit that requires little effort to traverse."""

    tiredness_cost = AttributeProperty(default=EASY_COST)


class HardExit(Exit):
    """Exit that requires a lot of effort to traverse."""

    tiredness_cost = AttributeProperty(default=HARD_COST)
