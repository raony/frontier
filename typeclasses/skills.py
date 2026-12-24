"""Skills: what a creature has learned, and learns by doing.

Inside, each is a number from 0 (never tried) to MASTERY; players only see the band it
falls in. Whoever works at something practises it (`practise`), fast at first and ever
more slowly: LEARNING_HOURS of game time for the first band, SLOWER times as long for
each one after.
"""

from evennia import AttributeProperty
from evennia.objects.objects import DefaultObject

LEVELS = ("untrained", "novice", "journeyman", "master")
MASTERY = 3.0
LEARNING_HOURS = 40.0
SLOWER = 3.0


def level_label(value: float) -> str:
    return LEVELS[min(len(LEVELS) - 1, int(value + 1e-9))]


def as_value(stored) -> float:
    """The number behind what is stored: a number, or the name of a level."""
    if isinstance(stored, str):
        return float(LEVELS.index(stored.lower())) if stored.lower() in LEVELS else 0.0
    return min(MASTERY, max(0.0, float(stored or 0)))


class SkillableMixin:
    """Mixin for entities that can have skills, stored as a mapping from skill keys to numbers."""

    skills = AttributeProperty(default=dict)

    VALID_SKILL_LEVELS = set(LEVELS)

    def get_skill_value(self, skill_key: str) -> float:
        return as_value((self.skills or {}).get(skill_key))

    def set_skill_value(self, skill_key: str, value: float) -> None:
        known = dict(self.skills or {})
        known[skill_key] = as_value(value)
        self.skills = known

    def get_skill_level_label(self, skill_key: str) -> str:
        return level_label(self.get_skill_value(skill_key))

    def set_skill_level_label(self, skill_key: str, level: str) -> None:
        if level not in LEVELS:
            raise ValueError("Invalid skill level label")
        self.set_skill_value(skill_key, as_value(level))

    def practise(self, skill_key: str, hours: float) -> None:
        """Learn from `hours` of game time spent at it, and tell of a new level reached."""
        before = self.get_skill_value(skill_key)
        if before >= MASTERY or hours <= 0:
            return
        after = min(MASTERY, before + hours / (LEARNING_HOURS * SLOWER ** int(before)))
        self.set_skill_value(skill_key, after)
        if level_label(after) != level_label(before):
            self.msg(f"Practice pays off: at {skill_name(skill_key)} you are now a {level_label(after)}.")


def skill_name(skill_key: str) -> str:
    return skill_key.replace("_", " ")


class Skill(DefaultObject):
    """Represents a globally defined skill.

    Instances of this typeclass act as skill definitions. They should be
    created by builders using a command. Characters then reference skills by
    the skill object's key.
    """

    def at_object_creation(self):
        super().at_object_creation()
        self.tags.add("skill", category="system")
        if not self.db.display_name:
            self.db.display_name = skill_name(self.key).title()

    @property
    def display_name(self) -> str:
        return self.db.display_name or self.key
