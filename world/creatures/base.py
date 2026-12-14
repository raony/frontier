"""The base for every living, embodied creature: people, dogs, horses."""

from evennia import AttributeProperty
from evennia.objects.objects import DefaultCharacter

from typeclasses.objects import ObjectParent
from world.body import BodyMixin
from world.equipment import BurdenMixin, HolderMixin, WearerMixin
from world.living.base import LivingMixin


class Creature(LivingMixin, BodyMixin, ObjectParent, HolderMixin, WearerMixin, BurdenMixin, DefaultCharacter):
    """A living body that can hold, wear and carry things.

    Subclasses pick a `body_plan` and tune the class-level defaults: weight,
    strength, carry capacity and `need_rates` (hunger, thirst, tiredness).
    """

    possessive_pronoun = AttributeProperty(default="its")
