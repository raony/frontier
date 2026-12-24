"""Looking out from an area toward one of the eight compass directions.

Cells are hexes with neighbours to the north, northeast, southeast, south,
southwest and northwest. North and south look straight into one neighbour;
the diagonals into the one that lies closest; east and west fall between two
neighbours, so a look that way takes in both.
"""

from __future__ import annotations

from world import gameclock

from .lattice import COMPASS, Hex, angle_between, bearing, cell_position, next_cell_along, region_of, step_name
from .memory import knows
from .noticing import makes_out
from .places import area_at
from .worldmap import cell_biome, region_feature

FIELD_OF_VIEW = 45
SIGHT_MILES = 3
FIRE_GLOWS_BELOW = 40


def cells_toward(cell: Hex, direction: str) -> list[Hex]:
    """The neighbouring cells that lie `direction` of `cell`, nearest the line first."""
    heading = COMPASS[direction]
    here = cell_position(cell)
    seen = [
        (angle_between(bearing(here, cell_position(neighbour)), heading), neighbour)
        for neighbour in cell.neighbors()
    ]
    return [neighbour for angle, neighbour in sorted(seen, key=lambda item: item[0]) if angle < FIELD_OF_VIEW]


def has_fire(area) -> bool:
    """Whether a campfire burns in `area`, which shows for miles."""
    return any(
        obj.is_typeclass("typeclasses.light.Campfire", exact=False) and obj.light.is_lit and not obj.is_embers
        for obj in area.contents
    )


def describe_cell(cell: Hex, viewer) -> str:
    """What the next mile that way looks like from here."""
    biome = cell_biome(cell)
    if biome is None:
        return "the land runs on beyond what you can make out"
    text = biome.view or biome.horizon or biome.plural
    region = region_of(cell)
    if makes_out(viewer, cell):
        feature = region_feature(region)
        if feature:
            text += f", and you can make out {feature}"
    area = area_at(cell)
    if area is not None and knows(viewer, area):
        text += f" ({area.get_display_name(viewer, command_narration=True)})"
    if area is not None and has_fire(area):
        text += "; a fire glows there" if gameclock.sunlight_level() < FIRE_GLOWS_BELOW else "; a thread of smoke rises there"
    return text


def farther_off(cell: Hex, direction: str, near_biomes: set[str]) -> str | None:
    """The first different land within SIGHT_MILES along `direction`, as a horizon phrase."""
    current = cell
    for _mile in range(SIGHT_MILES):
        current = next_cell_along(cell, current, COMPASS[direction])
        biome = cell_biome(current)
        if biome is None:
            return None
        if biome.key not in near_biomes:
            return biome.horizon or biome.plural
    return None


def view_toward(area, direction: str, viewer) -> str:
    """A player-facing sentence for looking `direction` out of `area`."""
    here = area.biome
    if here is not None and not here.open_sight:
        return f"The trees close in; you can't see far to the {direction}."
    cells = cells_toward(area.cell, direction)
    if not cells:
        return f"You see nothing in particular to the {direction}."
    views = [(step_name(area.cell, cell), describe_cell(cell, viewer)) for cell in cells]
    if len({text for _way, text in views}) == 1:
        text = _sentence(f"To the {direction}, {views[0][1]}.")
    else:
        parts = "; ".join(f"toward the {way}, {text}" for way, text in views)
        text = _sentence(f"To the {direction}: {parts}.")
    near = {biome.key for cell in cells if (biome := cell_biome(cell))}
    beyond = farther_off(area.cell, direction, near)
    if beyond:
        text += f" Farther off, {beyond}."
    return text


def _sentence(text: str) -> str:
    return text[0].upper() + text[1:]
