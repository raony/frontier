"""Abilities: what a body is naturally capable of, as opposed to skills (what it has learned).

Each ability is a decimal where 1.0 is an average adult human, on one scale for every
creature, so a horse (strength 5.0) and a hare (perception 1.5) compare with people.
A kind of creature sets its baseline in `base_abilities`; an individual can differ
(attribute category "ability"), and use can train it. That is its natural value; what it can do right now is
the natural value weakened by its conditions (a stage effect such as
`{"abilities": {"endurance": 0.8}}`), never below MIN_FACTOR of it.

- strength: how much it can hold and carry.
- endurance: how much moving tires it.
- agility: nothing yet (stealth, dodging and climbing will use it).
- perception: how readily it notices things out in the open.
"""

from __future__ import annotations

from evennia.utils.utils import lazy_property

ABILITIES = ("strength", "endurance", "agility", "perception")
CATEGORY = "ability"
WORDS = ((0.6, "very poor"), (0.85, "poor"), (1.15, "average"), (1.5, "good"), (2.5, "excellent"))
TOP_WORD = "exceptional"
MIN_FACTOR = 0.25
TRAINED_UP_TO = 1.5
TRAINING_HOURS = 1000.0
WEAKENED_BELOW = 0.97


def describe(value: float) -> str:
    return next((word for limit, word in WORDS if value < limit), TOP_WORD)


class AbilitiesHandler:
    def __init__(self, obj):
        self.obj = obj

    def base(self, key: str) -> float:
        return float(getattr(self.obj, "base_abilities", {}).get(key, 1.0))

    def natural(self, key: str) -> float:
        if key not in ABILITIES:
            raise KeyError(key)
        return float(self.obj.attributes.get(key, default=self.base(key), category=CATEGORY))

    def factor(self, key: str) -> float:
        """How much conditions weaken `key` now: 1.0 is not at all."""
        health = getattr(self.obj, "health", None)
        factor = 1.0
        if health is not None:
            for effects in health.effects("abilities"):
                factor *= effects.get(key, 1.0)
        return max(MIN_FACTOR, factor)

    def get(self, key: str) -> float:
        return self.natural(key) * self.factor(key)

    def weakened(self, key: str) -> bool:
        return self.factor(key) < WEAKENED_BELOW

    def set(self, key: str, value: float) -> None:
        if key not in ABILITIES:
            raise KeyError(key)
        if value <= 0:
            raise ValueError("Abilities must be above zero.")
        self.obj.attributes.add(key, float(value), category=CATEGORY)

    def train(self, key: str, hours: float) -> None:
        """Use slowly raises an ability towards TRAINED_UP_TO times what its kind is born
        with, by less the closer it is."""
        now, most = self.natural(key), self.base(key) * TRAINED_UP_TO
        if now < most:
            self.set(key, now + (most - now) * min(1.0, hours / TRAINING_HOURS))

    def reset(self, key: str) -> None:
        self.obj.attributes.remove(key, category=CATEGORY)

    def all(self) -> dict[str, float]:
        return {key: self.get(key) for key in ABILITIES}


class AbilitiesMixin:
    base_abilities: dict[str, float] = {}

    @lazy_property
    def abilities(self) -> AbilitiesHandler:
        return AbilitiesHandler(self)

    @property
    def strength(self) -> float:
        return self.abilities.get("strength")

    @property
    def endurance(self) -> float:
        return self.abilities.get("endurance")

    @property
    def agility(self) -> float:
        return self.abilities.get("agility")

    @property
    def perception(self) -> float:
        return self.abilities.get("perception")
