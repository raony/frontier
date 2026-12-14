"""How much what a creature carries wears it out.

Weight held in hands tires more than the same weight worn on the body or
packed in worn containers.
"""

from evennia import AttributeProperty
from evennia.utils.utils import lazy_property

HELD_FACTOR = 2.0
WORN_FACTOR = 1.0
LABELS = ((0, "unburdened"), (0.5, "lightly burdened"), (1.0, "heavily burdened"), (float("inf"), "overloaded"))


class BurdenHandler:
    def __init__(self, carrier):
        self.carrier = carrier

    @property
    def held_weight(self) -> float:
        return sum(item.weight.total for item in self.carrier.held_items.all)

    @property
    def worn_weight(self) -> float:
        return sum(item.weight.total for item in self.carrier.equipment.all)

    @property
    def rider_weight(self) -> float:
        rider = getattr(self.carrier, "rider", None)
        return rider.weight.total if rider else 0

    @property
    def load(self) -> float:
        return self.held_weight * HELD_FACTOR + (self.worn_weight + self.rider_weight) * WORN_FACTOR

    @property
    def ratio(self) -> float:
        """Load relative to what the carrier bears comfortably (1.0 = at capacity)."""
        capacity = self.carrier.carry_capacity
        return self.load / capacity if capacity > 0 else float("inf")

    @property
    def movement_factor(self) -> float:
        """Multiplier on the tiredness cost of moving."""
        return 1.0 + self.ratio

    @property
    def idle_effort(self) -> float:
        """Extra tiredness per metabolism tick from holding things up."""
        strength = self.carrier.holding_strength
        return self.held_weight / strength if strength > 0 else 0.0

    @property
    def label(self) -> str:
        ratio = self.ratio
        if ratio == 0:
            return LABELS[0][1]
        return next(label for limit, label in LABELS[1:] if ratio < limit)


class BurdenMixin:
    """Requires HolderMixin and WearerMixin."""

    carry_capacity = AttributeProperty(default=20000, category="holding")

    @lazy_property
    def burden(self) -> BurdenHandler:
        return BurdenHandler(self)

    def movement_cost(self, base: float) -> float:
        cost = base * self.burden.movement_factor
        return getattr(super(), "movement_cost", lambda value: value)(cost)

    @property
    def idle_effort(self) -> float:
        return self.burden.idle_effort
