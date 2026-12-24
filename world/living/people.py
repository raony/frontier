from evennia import AttributeProperty

from typeclasses.skills import SkillableMixin
from world.living import selfcare
from world.creatures.base import Creature
from world.creatures.wildlife import GameFinderMixin
from world.geography.hiding import HidingMixin


class Person(HidingMixin, GameFinderMixin, SkillableMixin, Creature):
    frightens_wildlife = True
    possessive_pronoun = AttributeProperty(default="their")

    def metabolism_tick(self, hours: float) -> None:
        super().metabolism_tick(hours)
        selfcare.look_after(self)
