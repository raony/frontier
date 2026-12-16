"""The world map: regions (3-mile hexes), each with a biome and a feature."""

from __future__ import annotations

from typeclasses.hextile import HexTile

from .biomes import Biome, get_biome
from .lattice import Hex, region_of

STARTER_MAP: dict[tuple[int, int], tuple[str, str]] = {
    (0, 0): ("plains", "a lone oak on a low rise"),
    (0, -1): ("mountains", "a waterfall spilling over a granite lip"),
    (-1, -1): ("mountains", "a cliff riddled with caves"),
    (0, -2): ("mountains", "a twin-peaked summit"),
    (1, -2): ("hills", "a standing stone on a bare crest"),
    (-2, 0): ("hills", "a cairn of lichen-covered stones"),
    (-1, 0): ("plains", "a gravel ford across a clear creek"),
    (1, -1): ("forest", "a giant hollow oak"),
    (2, -2): ("forest", "a moss-covered boulder the size of a house"),
    (2, -1): ("forest", "a forest pool fed by a spring"),
    (2, 0): ("forest", "a creek running through a ravine"),
    (1, 0): ("plains", "a lightning-struck pine"),
    (1, 1): ("plains", "a ring of old standing stones"),
    (0, 1): ("plains", "a river crossing at a fallen tree"),
    (0, 2): ("marsh", "a heron rookery in dead trees"),
    (-1, 1): ("beach", "a sea stack offshore"),
    (-1, 2): ("beach", "the ribs of a wrecked boat"),
    (-2, 1): ("sea", "open water"),
    (-2, 2): ("sea", "open water"),
}


def region_tile(region: Hex) -> HexTile | None:
    return HexTile.get_by_coords(region.q, region.r, region.s)


def region_biome(region: Hex) -> Biome | None:
    tile = region_tile(region)
    return get_biome(tile.db.terrain) if tile else None


def cell_biome(cell: Hex) -> Biome | None:
    return region_biome(region_of(cell))


def land_quality(region: Hex, attribute: str, biome_field: str) -> float:
    """How much the region's land has of something (0 to 3): the tile's `attribute` if
    set, else its biome's `biome_field`."""
    tile = region_tile(region)
    if tile is None:
        return 0.0
    value = tile.attributes.get(attribute)
    if value is not None:
        return float(value)
    biome = get_biome(tile.db.terrain)
    return float(getattr(biome, biome_field, 0.0)) if biome else 0.0


def forage_quality(region: Hex) -> float:
    """How much food the region's land yields (0 to 3)."""
    return land_quality(region, "forage_quality", "forage")


WATER_FEATURES = ("creek", "spring", "pool", "river", "waterfall", "ford", "stream")
WATER_FEATURE_QUALITY = 3.0


def water_quality(region: Hex) -> float:
    """How readily fresh water is found in the region (0 to 3); a region whose feature is
    water (a creek, a spring...) has plenty."""
    quality = land_quality(region, "water_quality", "water")
    feature = (region_feature(region) or "").lower()
    if any(word in feature for word in WATER_FEATURES):
        return max(quality, WATER_FEATURE_QUALITY)
    return quality


def wood_quality(region: Hex) -> float:
    """How much deadwood lies about in the region (0 to 3)."""
    return land_quality(region, "wood_quality", "wood")


def region_feature(region: Hex) -> str | None:
    tile = region_tile(region)
    return tile.db.feature if tile else None


def seed_starter_map() -> int:
    """Create (or update) the starter regions. Returns how many there are."""
    for (q, r), (biome, feature) in STARTER_MAP.items():
        tile, _created = HexTile.get_or_create_by_coords(q, r, -q - r, terrain=biome)
        tile.db.terrain = biome
        tile.db.feature = feature
    from world.creatures.wildlife import survey_game

    survey_game()
    return len(STARTER_MAP)
