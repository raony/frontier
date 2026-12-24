"""What an area yields off the land: food for foraging, deadwood for firewood.

Each kind of yield (a `Stock`) has a quality from the area's region (0 to 3: set on
its HexTile, else from its biome); food also depends on the season (`forage_now`, `IN_SEASON`). An area gives `per_quality` x quality finds before
it is picked clean; what was taken comes back over `regrowth_hours` of game time.
Quality rounds to a tier (1 to 3) for how easy and how rich a find is; below
MIN_QUALITY there is nothing to be had.
"""

from __future__ import annotations

from dataclasses import dataclass

from evennia.utils import gametime

from world.climate import seasons
from world.climate.weather import snow_depth

from .lattice import region_of
from .worldmap import forage_quality, region_biome, wood_quality

SNOW_THAT_BURIES = 30.0
IN_SEASON = {
    "wild berries": (seasons.SUMMER, seasons.AUTUMN),
    "wild onions": (seasons.SPRING, seasons.SUMMER),
    "wild greens": (seasons.SPRING, seasons.SUMMER),
    "wild garlic": (seasons.SPRING,),
    "bird eggs": (seasons.SPRING,),
    "sorrel leaves": (seasons.SPRING, seasons.SUMMER),
    "mushrooms": (seasons.SPRING, seasons.AUTUMN),
    "hazelnuts": (seasons.AUTUMN, seasons.WINTER),
    "beech nuts": (seasons.AUTUMN, seasons.WINTER),
    "rose hips": (seasons.AUTUMN, seasons.WINTER),
    "burdock roots": (seasons.AUTUMN, seasons.WINTER),
    "pine nuts": (seasons.AUTUMN, seasons.WINTER),
}

MIN_QUALITY = 0.5


def forage_now(region) -> float:
    """The region's forage at this time of the year, with the snow that lies on it."""
    quality, biome = forage_quality(region), region_biome(region)
    if biome is None:
        return quality
    buried = min(1.0, snow_depth(region, biome) / SNOW_THAT_BURIES)
    return quality * biome.by_season[seasons.SEASONS.index(seasons.season())] * (1 - buried)


@dataclass(frozen=True)
class Stock:
    key: str
    quality: object
    per_quality: int
    regrowth_hours: float


FORAGE = Stock("forage", forage_now, per_quality=4, regrowth_hours=48)
WOOD = Stock("wood", wood_quality, per_quality=4, regrowth_hours=96)
FINDS_PER_QUALITY = FORAGE.per_quality
REGROWTH_GAME_HOURS = FORAGE.regrowth_hours


def game_seconds() -> float:
    return gametime.gametime(absolute=True)


class LandYield:
    """One kind of yield of an area."""

    def __init__(self, area, stock: Stock):
        self.area = area
        self.stock = stock

    @property
    def quality_value(self) -> float:
        cell = getattr(self.area, "cell", None)
        return self.stock.quality(region_of(cell)) if cell is not None else 0.0

    @property
    def available(self) -> bool:
        return self.quality_value >= MIN_QUALITY

    @property
    def quality(self) -> int:
        return max(1, min(round(self.quality_value), 3))

    @property
    def capacity(self) -> float:
        return self.stock.per_quality * self.quality_value

    @property
    def used(self) -> float:
        """Finds taken that haven't come back yet."""
        category = self.stock.key
        used = self.area.attributes.get("used", default=0.0, category=category)
        since = self.area.attributes.get("since", default=None, category=category)
        if not used or since is None or self.capacity <= 0:
            return 0.0
        hours = max(0.0, game_seconds() - since) / 3600
        return max(0.0, used - hours * self.capacity / self.stock.regrowth_hours)

    @property
    def left(self) -> float:
        return max(0.0, self.capacity - self.used)

    @property
    def is_depleted(self) -> bool:
        return self.left < 1

    def take(self, amount: float = 1) -> None:
        self.area.attributes.add("used", self.used + amount, category=self.stock.key)
        self.area.attributes.add("since", game_seconds(), category=self.stock.key)


class LandForage(LandYield):
    """The food of an area, as a source for the Forage action."""

    def __init__(self, area):
        super().__init__(area, FORAGE)

    @property
    def yields(self) -> tuple[str, ...]:
        biome = getattr(self.area, "biome", None)
        now = seasons.season()
        return tuple(name for name in biome.forage_yields if now in IN_SEASON.get(name, seasons.SEASONS)) if biome else ()

    @property
    def edible(self) -> bool:
        return self.available and bool(self.yields)


class LandWood(LandYield):
    """The deadwood of an area, gathered for firewood."""

    def __init__(self, area):
        super().__init__(area, WOOD)
