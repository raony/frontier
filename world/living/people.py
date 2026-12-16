from evennia import AttributeProperty

from typeclasses.skills import SkillableMixin
from world.creatures.base import Creature
from world.creatures.wildlife import GameFinderMixin


class Person(GameFinderMixin, SkillableMixin, Creature):
    frightens_wildlife = True
    concealment = 1.0
    possessive_pronoun = AttributeProperty(default="their")
