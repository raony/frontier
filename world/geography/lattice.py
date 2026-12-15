"""Geometry of the world: regions (3-mile hexes) made of cells (1-mile hexes).

The world map is drawn at region level: every region has a biome and a
feature. Players never see hexes; they move between *cells*, the outdoor
areas they walk through, about a mile across. Cells form a flat-top hex grid
in axial coordinates (q, r), one mile between neighbouring centres. Seven
cells (a centre and its six neighbours) make one region, and these
seven-cell flowers tile the plane, so the regions form a hex grid of their
own (rotated about 19 degrees against the cells, which nobody can tell).

Positions are in miles, x to the east and y to the north.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

SQRT3 = math.sqrt(3)


@dataclass(frozen=True, order=True)
class Hex:
    """An axial hex coordinate, for cells or for regions."""

    q: int
    r: int

    def __add__(self, other: Hex) -> Hex:
        return Hex(self.q + other.q, self.r + other.r)

    def __sub__(self, other: Hex) -> Hex:
        return Hex(self.q - other.q, self.r - other.r)

    @property
    def s(self) -> int:
        return -self.q - self.r

    def distance(self, other: Hex) -> int:
        d = self - other
        return (abs(d.q) + abs(d.r) + abs(d.s)) // 2

    def neighbors(self) -> list[Hex]:
        return [self + step for step in HEX_STEPS]

    def key(self) -> str:
        return f"{self.q},{self.r}"

    @classmethod
    def from_key(cls, key: str) -> Hex:
        q, r = (int(part) for part in key.split(","))
        return cls(q, r)


HEX_STEPS = (Hex(1, 0), Hex(1, -1), Hex(0, -1), Hex(-1, 0), Hex(-1, 1), Hex(0, 1))

REGION_Q = Hex(2, 1)
REGION_R = Hex(-1, 3)

COMPASS = {
    "north": 0,
    "northeast": 45,
    "east": 90,
    "southeast": 135,
    "south": 180,
    "southwest": 225,
    "west": 270,
    "northwest": 315,
}
ABBREVIATIONS = {"n": "north", "ne": "northeast", "e": "east", "se": "southeast",
                 "s": "south", "sw": "southwest", "w": "west", "nw": "northwest"}


def cell_position(cell: Hex) -> tuple[float, float]:
    """Centre of a cell, in miles (x east, y north)."""
    return (SQRT3 / 2 * cell.q, -(cell.r + cell.q / 2))


def region_center(region: Hex) -> Hex:
    """The cell at the centre of a region."""
    return Hex(region.q * REGION_Q.q + region.r * REGION_R.q, region.q * REGION_Q.r + region.r * REGION_R.r)


def region_cells(region: Hex) -> list[Hex]:
    center = region_center(region)
    return [center, *center.neighbors()]


def region_of(cell: Hex) -> Hex:
    """The region a cell belongs to."""
    determinant = REGION_Q.q * REGION_R.r - REGION_R.q * REGION_Q.r
    a = (cell.q * REGION_R.r - REGION_R.q * cell.r) / determinant
    b = (REGION_Q.q * cell.r - cell.q * REGION_Q.r) / determinant
    candidates = (Hex(math.floor(a) + i, math.floor(b) + j) for i in (-1, 0, 1, 2) for j in (-1, 0, 1, 2))
    return next(region for region in candidates if region_center(region).distance(cell) <= 1)


def region_position(region: Hex) -> tuple[float, float]:
    return cell_position(region_center(region))


def bearing(origin: tuple[float, float], target: tuple[float, float]) -> float:
    """Compass bearing in degrees (0 north, 90 east) from origin to target."""
    dx, dy = target[0] - origin[0], target[1] - origin[1]
    return math.degrees(math.atan2(dx, dy)) % 360


def compass_word(degrees: float) -> str:
    """The nearest of the eight compass directions."""
    return min(COMPASS, key=lambda word: angle_between(COMPASS[word], degrees))


def angle_between(a: float, b: float) -> float:
    return abs((a - b + 180) % 360 - 180)


def step_name(origin: Hex, target: Hex) -> str:
    """Compass name of the step between two neighbouring cells."""
    return compass_word(bearing(cell_position(origin), cell_position(target)))


def unit(degrees: float) -> tuple[float, float]:
    radians = math.radians(degrees)
    return (math.sin(radians), math.cos(radians))


def next_cell_along(start: Hex, current: Hex, degrees: float) -> Hex:
    """The neighbour of `current` that best keeps to the straight line leaving
    `start` at `degrees`: walking east alternates north-east and south-east
    steps and stays on course."""
    origin = cell_position(start)
    direction = unit(degrees)

    def score(cell: Hex) -> tuple[float, float]:
        x, y = cell_position(cell)
        dx, dy = x - origin[0], y - origin[1]
        off_line = abs(dx * direction[1] - dy * direction[0])
        progress = dx * direction[0] + dy * direction[1]
        return (off_line, -progress)

    here = cell_position(current)
    ahead = [
        cell
        for cell in current.neighbors()
        if (cell_position(cell)[0] - here[0]) * direction[0] + (cell_position(cell)[1] - here[1]) * direction[1] > 0.3
    ]
    return min(ahead, key=score)
