from evennia import AttributeProperty

from typeclasses.skills import SkillableMixin
from world.creatures.base import Creature


class Person(SkillableMixin, Creature):
    possessive_pronoun = AttributeProperty(default="their")
