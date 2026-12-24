"""Wild game: animals that exist only while someone has them in sight.

A region (3-mile hex) has a `forage_quality` (from its biome unless set), and its
game follows from it: `small_game` is the region's own forage, `big_game` the
average forage of the region and its neighbours, as large animals range widely.
Both are stored on the region's HexTile by `survey_game` and can be edited there.

Every WILDLIFE_GAME_MINUTES, each person out in an area may come upon an animal:
a chance from the game of the region, their perception and how hard they look
for it (`game_seeking`); hunting looks for it actively (`hunting`). The animal turns up in the
distance, already seen by whoever found it; others there may notice it too, and
it may take fright. Once nobody has it in sight any more, it is gone (deleted),
unless it is dead, led or ridden, or has just run in from the next area (`stay_until`).
"""

from __future__ import annotations

import random

from django.conf import settings
from evennia import TICKER_HANDLER, create_object

from world import gameclock
from world.actions import Walk
from world.geography import proximity
from world.geography.pace import pace_of
from world.geography.lattice import region_of
from world.geography.worldmap import forage_quality, region_tile

SMALL = "small"
BIG = "big"
GAME = {
    "hare": "world.creatures.animals.Hare",
    "deer": "world.creatures.animals.Deer",
}
SMALL_GAME_CHANCE = 0.08
BIG_GAME_CHANCE = 0.03
MAX_WILD = 3
WILDLIFE_GAME_MINUTES = 30
GAME_TAKEN = {SMALL: 0.05, BIG: 0.15}
GROWS_BACK_DAYS = {SMALL: 60, BIG: 150}
TICKER_ID = "wildlife"
CATEGORY = "wildlife"


def compute_game(region) -> tuple[float, float]:
    """Small game lives off the region itself; big game off the region and those around it."""
    around = [forage_quality(other) for other in [region, *region.neighbors()] if region_tile(other)]
    big = sum(around) / len(around) if around else 0.0
    return forage_quality(region), round(big, 2)


def survey_game() -> None:
    """Work out and store the game of every region from the forage around it."""
    from typeclasses.hextile import HexTile
    from world.geography.lattice import Hex

    for tile in HexTile.objects.all_family():
        region = Hex(int(tile.db.q or 0), int(tile.db.r or 0))
        tile.db.small_game, tile.db.big_game = compute_game(region)


def region_game(region) -> tuple[float, float]:
    tile = region_tile(region)
    if tile is None:
        return 0.0, 0.0
    if tile.db.small_game is None or tile.db.big_game is None:
        small, big = compute_game(region)
    else:
        small, big = float(tile.db.small_game), float(tile.db.big_game)
    return small * (1 - hunted_out(tile, SMALL)), big * (1 - hunted_out(tile, BIG))


def hunted_out(tile, kind: str) -> float:
    """How much of the region's game of a kind has been killed off, 0 to 1, by now."""
    share, at = tile.attributes.get(f"hunted_{kind}", default=(0.0, 0.0), category=CATEGORY)
    days = max(0.0, gameclock.now_seconds() - at) / 86400
    return min(1.0, max(0.0, share - days / GROWS_BACK_DAYS[kind]))


def take_game(region, kind: str) -> None:
    """A kill thins the game of the region for a while."""
    tile = region_tile(region)
    if tile is not None:
        share = min(1.0, hunted_out(tile, kind) + GAME_TAKEN[kind])
        tile.attributes.add(f"hunted_{kind}", (share, gameclock.now_seconds()), category=CATEGORY)


def is_wild_game(creature) -> bool:
    return creature.tags.has("game", category=CATEGORY)


def wild_in(location) -> list:
    return [obj for obj in location.contents if getattr(obj, "wild", False) and not getattr(obj, "is_dead", False)]


def spawn_chance(person, density: float, base: float) -> float:
    return density * base * getattr(person, "perception", 1.0) * getattr(person, "game_seeking", 1.0)


def come_upon_game(person):
    """`person` may come upon an animal in its area. Returns it, if one turns up."""
    location = person.location
    cell = getattr(location, "cell", None)
    biome = getattr(location, "biome", None)
    if cell is None or biome is None or not proximity.uses_spots(location):
        return None
    if any(getattr(person, state, False) for state in ("is_dead", "is_unconscious", "is_asleep")):
        return None
    if not proximity.can_look(person):
        return None
    if len(wild_in(location)) >= MAX_WILD:
        return None
    small, big = region_game(region_of(cell))
    for density, base, species in ((big, BIG_GAME_CHANCE, biome.big_game), (small, SMALL_GAME_CHANCE, biome.small_game)):
        if species and random.random() < spawn_chance(person, density, base):
            return spawn(location, random.choice(species), person)
    return None


def spawn(location, species: str, finder=None, wary: bool = True):
    """Bring an animal of `species` into `location`, seen in the distance by `finder`. Unless
    `wary`, it hasn't looked about yet and won't bolt at once."""
    creature = create_object(GAME[species], key=species, location=None)
    creature.tags.add("game", category=CATEGORY)
    if finder is not None:
        proximity.catch_sight_of(finder, creature)
        finder.msg(f"You notice {creature.get_display_name(finder, command_narration=True)} in the distance.")
    creature.move_to(location, quiet=True, move_type="spawn" if wary else "unaware")
    return creature


def fade_if_unseen(creature, excluding=None) -> bool:
    """Delete wild game nobody has in sight any more. Returns True if it is gone."""
    if creature.pk is None or not is_wild_game(creature) or getattr(creature, "is_dead", False):
        return False
    if getattr(creature, "is_minded", False) or getattr(creature, "stay_until", 0) > gameclock.now_seconds():
        return False
    if creature.location is not None and proximity.seen_by_anyone(creature, excluding=excluding):
        return False
    creature.delete()
    return True


def fade_unseen_in(location, excluding=None) -> None:
    for creature in wild_in(location):
        fade_if_unseen(creature, excluding=excluding)


class GameFinderMixin:
    """People out in the land now and then come upon wild animals, or are come upon."""

    tracks_sight = True

    @property
    def game_seeking(self) -> float:
        """How much it looks out for game: on the move, more the slower it goes."""
        return pace_of(self).notices if isinstance(self.actions.current, Walk) else 1.0

    @property
    def wildlife_interval(self) -> int:
        return max(1, int(WILDLIFE_GAME_MINUTES * 60 / settings.TIME_FACTOR))

    def start_wildlife(self, interval: int | None = None) -> None:
        self.stop_wildlife()
        interval = interval or self.wildlife_interval
        TICKER_HANDLER.add(interval, self.at_wildlife_tick, idstring=TICKER_ID)
        self.attributes.add("ticker_interval", interval, category=CATEGORY)

    def stop_wildlife(self) -> None:
        interval = self.attributes.get("ticker_interval", category=CATEGORY)
        if not interval:
            return
        try:
            TICKER_HANDLER.remove(interval, self.at_wildlife_tick, idstring=TICKER_ID)
        except KeyError:
            pass
        self.attributes.remove("ticker_interval", category=CATEGORY)

    def at_wildlife_tick(self, **kwargs) -> None:
        from .predators import come_prowling

        proximity.look_about(self)
        come_upon_game(self)
        come_prowling(self)

    def at_object_creation(self):
        super().at_object_creation()
        self.start_wildlife()
