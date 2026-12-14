from evennia import AttributeProperty
from evennia.objects.objects import DefaultCharacter
from typeclasses.objects import ObjectParent
from world.living.base import LivingMixin
from world.body import BodyMixin
from world.equipment import BurdenMixin, HolderMixin, WearerMixin
from typeclasses.skills import SkillableMixin

class Person(LivingMixin, BodyMixin, ObjectParent, HolderMixin, WearerMixin, BurdenMixin, SkillableMixin, DefaultCharacter):
    possessive_pronoun = AttributeProperty(default="their")