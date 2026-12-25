"""How anything built ages.

It has `built_at`, and stands for `lasts_days` from then, longer or shorter by the wood it is
of. Repairing it sets `built_at` to now. `wear_down` (run by the weather's watch) takes down
what has had its time.
"""

from __future__ import annotations

from evennia import AttributeProperty
from evennia.utils.search import search_tag

from world import gameclock

from .species import SPECIES

CATEGORY = "building"
STANDING = "standing"
SAGS_AFTER = 0.75


class StandingMixin:
    """Something built that ages. `lasts_days` is for an average wood."""

    built_at = AttributeProperty(default=0.0, category=CATEGORY)
    lasts_days = AttributeProperty(default=365.0, category=CATEGORY)
    blueprint_key = AttributeProperty(default="", category=CATEGORY)
    wood = AttributeProperty(default=None, category=CATEGORY)

    def at_object_creation(self):
        super().at_object_creation()
        self.tags.add(STANDING, category=CATEGORY)
        self.built_at = gameclock.now_seconds()

    @property
    def age(self) -> float:
        """0 when new, 1 when it falls apart."""
        lasts = self.lasts_days * (SPECIES[self.wood].lasts if self.wood in SPECIES else 1.0)
        return (gameclock.now_seconds() - self.built_at) / 86400 / lasts

    @property
    def sags(self) -> bool:
        return self.age >= SAGS_AFTER

    def fall_apart(self) -> None:
        if self.location:
            self.location.msg_contents(f"The {self.key} sags and falls apart.")
        self.delete()


def wear_down() -> None:
    """Take down whatever has stood its time."""
    for built in search_tag(STANDING, category=CATEGORY):
        if built.age >= 1:
            built.fall_apart()
