"""Foraging off the land: what an area yields comes from its region's forage quality.

An area can be foraged `FINDS_PER_QUALITY` x quality times before it is picked
clean; what was taken grows back over `REGROWTH_GAME_HOURS`. Quality rounds to a
tier (1 to 3) for how easy and how rich a find is; below MIN_QUALITY there is
nothing edible.
"""

from __future__ import annotations

from evennia.utils import gametime

from .lattice import region_of
from .worldmap import forage_quality

FINDS_PER_QUALITY = 4
REGROWTH_GAME_HOURS = 48
MIN_QUALITY = 0.5
CATEGORY = "forage"


def game_seconds() -> float:
    return gametime.gametime(absolute=True)


class LandForage:
    """The forage of an area, as a source for the Forage action."""

    def __init__(self, area):
        self.area = area

    @property
    def quality_value(self) -> float:
        cell = getattr(self.area, "cell", None)
        return forage_quality(region_of(cell)) if cell is not None else 0.0

    @property
    def edible(self) -> bool:
        return self.quality_value >= MIN_QUALITY and bool(self.yields)

    @property
    def quality(self) -> int:
        return max(1, min(round(self.quality_value), 3))

    @property
    def capacity(self) -> float:
        return FINDS_PER_QUALITY * self.quality_value

    @property
    def yields(self) -> tuple[str, ...]:
        biome = getattr(self.area, "biome", None)
        return biome.forage_yields if biome else ()

    @property
    def used(self) -> float:
        """Finds taken that haven't grown back yet."""
        used = self.area.attributes.get("used", default=0.0, category=CATEGORY)
        since = self.area.attributes.get("since", default=None, category=CATEGORY)
        if not used or since is None or self.capacity <= 0:
            return 0.0
        hours = max(0.0, game_seconds() - since) / 3600
        return max(0.0, used - hours * self.capacity / REGROWTH_GAME_HOURS)

    @property
    def left(self) -> float:
        return max(0.0, self.capacity - self.used)

    @property
    def is_depleted(self) -> bool:
        return self.left < 1

    def take(self) -> None:
        self.area.attributes.add("used", self.used + 1, category=CATEGORY)
        self.area.attributes.add("since", game_seconds(), category=CATEGORY)
