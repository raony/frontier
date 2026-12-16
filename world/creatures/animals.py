"""Animals."""

from evennia import AttributeProperty

from .base import Creature
from .behavior import AnimalBehaviourMixin


class Dog(AnimalBehaviourMixin, Creature):
    """Carries things in its mouth and gets hungry fast."""

    body_plan = "quadruped"
    base_abilities = {"strength": 0.4, "endurance": 1.5, "agility": 1.5, "perception": 1.5}
    grip = 0.75
    natural_insulation = 2.5
    follows_owner = True
    fetches = True
    wanders = True
    elusiveness = 0.15
    default_weight = 25000
    need_rates = {"hunger": 0.5, "thirst": 1.6, "tiredness": 0.8}
    grasp_volume = AttributeProperty(default=3000, category="holding")
    dominant_grasp = AttributeProperty(default="mouth", category="holding")


class Horse(AnimalBehaviourMixin, Creature):
    """Cannot pick things up, but carries a lot on its back."""

    body_plan = "equine"
    rideable = True
    base_abilities = {"strength": 5.0, "endurance": 4.0, "agility": 1.2, "perception": 1.2}
    natural_insulation = 3.0
    wanders = True
    elusiveness = 0.03
    default_weight = 500000
    need_rates = {"hunger": 0.6, "thirst": 1.2, "tiredness": 0.5}


class Hare(AnimalBehaviourMixin, Creature):
    """Small, wary and quick: it spots you early and vanishes into any cover."""

    body_plan = "quadruped"
    base_abilities = {"strength": 0.1, "endurance": 2.0, "agility": 2.5, "perception": 1.5}
    natural_insulation = 2.0
    wanders = True
    wild = True
    elusiveness = 0.7
    default_weight = 3500
    need_rates = {"hunger": 0.6, "thirst": 1.2, "tiredness": 0.6}


class Deer(AnimalBehaviourMixin, Creature):
    """Watchful and fast; bounds away at the first sight of people."""

    body_plan = "quadruped"
    base_abilities = {"strength": 1.5, "endurance": 3.0, "agility": 2.0, "perception": 1.4}
    natural_insulation = 2.5
    wanders = True
    wild = True
    elusiveness = 0.35
    flee_verb = "bound"
    default_weight = 70000
    need_rates = {"hunger": 0.5, "thirst": 1.2, "tiredness": 0.5}
