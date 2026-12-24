"""The world map: regions (3-mile hexes), each with a biome and a feature."""

from __future__ import annotations

from typeclasses.hextile import HexTile

from .atlas import ATLAS, STARTER_MAP
from .biomes import Biome, get_biome
from .lattice import Hex, region_of, region_position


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


def seed(regions: dict[tuple[int, int], tuple[str, str]]) -> int:
    """Create the regions that are missing; what builders have changed stays."""
    for (q, r), (biome, feature) in regions.items():
        tile, _created = HexTile.get_or_create_by_coords(q, r, -q - r, terrain=biome)
        if tile.db.terrain is None:
            tile.db.terrain = biome
        if tile.db.feature is None:
            tile.db.feature = feature
    from world.creatures.wildlife import survey_game

    survey_game()
    return len(regions)


def seed_starter_map() -> int:
    """Create the regions around the start. Returns how many there are."""
    return seed(STARTER_MAP)


def seed_world_map() -> int:
    """Create every region of the atlas. Returns how many there are."""
    return seed(ATLAS)


def set_region(region: Hex, biome: str, feature: str | None = None) -> HexTile:
    """Draw a region of the map: its biome and, if given, its feature."""
    tile, _created = HexTile.get_or_create_by_coords(region.q, region.r, region.s, terrain=biome)
    tile.db.terrain = biome
    if feature:
        tile.db.feature = feature
    from world.creatures.wildlife import survey_game

    survey_game()
    return tile


MAP_LETTERS = {"plains": "-", "forest": "f", "hills": "n", "mountains": "M", "marsh": "m", "beach": ".", "sea": "~"}


def draw_map(here: Hex | None = None) -> str:
    """The regions as letters, north up; `here` is shown as @."""
    rows: dict[int, dict[int, str]] = {}
    for tile in HexTile.objects.all_family():
        region = Hex(int(tile.db.q or 0), int(tile.db.r or 0))
        x, y = region_position(region)
        letter = "@" if region == here else MAP_LETTERS.get(tile.db.terrain, "?")
        rows.setdefault(round(y * 2), {})[round(x / 0.866)] = letter
    if not rows:
        return ""
    left = min(min(row) for row in rows.values())
    lines = []
    for y in sorted(rows, reverse=True):
        row = rows[y]
        lines.append("".join(row.get(x, " ") for x in range(left, max(row) + 1)))
    return "\n".join(lines)
