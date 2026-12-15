"""Room generation for areas met while travelling.

A generator turns an `AreaContext` (where the area lies, its biome, what
surrounds it) into an `AreaDraft` (name, description, smaller places inside).
`TemplateGenerator` builds drafts from the biome tables, seeded by the cell
so an area always comes out the same. A local LLM can replace it later by
implementing `draft(context)`; nothing else needs to change.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from .biomes import Biome, LocalPlaceKind
from .lattice import Hex, bearing, cell_position, compass_word, region_center, region_of, region_position
from .worldmap import region_biome, region_feature

WORLD_SEED = "frontier"


@dataclass(frozen=True)
class Horizon:
    direction: str
    biome: Biome


@dataclass(frozen=True)
class AreaContext:
    cell: Hex
    region: Hex
    biome: Biome
    feature: str | None
    horizons: tuple[Horizon, ...]


@dataclass
class LocalPlaceDraft:
    kind: LocalPlaceKind
    name: str
    desc: str


@dataclass
class AreaDraft:
    name: str
    desc: str
    places: list[LocalPlaceDraft] = field(default_factory=list)


def build_context(cell: Hex) -> AreaContext | None:
    """What a generator needs to know about the area at `cell`, or None off the map."""
    region = region_of(cell)
    biome = region_biome(region)
    if biome is None:
        return None
    here = cell_position(cell)
    horizons = {}
    for neighbor in region.neighbors():
        other = region_biome(neighbor)
        if other is None or other.key == biome.key:
            continue
        x, y = region_position(neighbor)
        distance = ((x - here[0]) ** 2 + (y - here[1]) ** 2) ** 0.5
        if other.key not in horizons or distance < horizons[other.key][0]:
            horizons[other.key] = (distance, Horizon(compass_word(bearing(here, (x, y))), other))
    feature = region_feature(region) if cell == region_center(region) else None
    ordered = tuple(horizon for _distance, horizon in sorted(horizons.values(), key=lambda item: item[0]))
    return AreaContext(cell=cell, region=region, biome=biome, feature=feature, horizons=ordered)


class TemplateGenerator:
    def draft(self, context: AreaContext) -> AreaDraft:
        rng = random.Random(f"{WORLD_SEED}:{context.cell.key()}")
        biome = context.biome
        if context.feature:
            name = context.feature[0].upper() + context.feature[1:]
            name = name.split(" ", 1)[1].capitalize() if name.lower().startswith(("a ", "an ", "the ")) else name
        else:
            name = rng.choice(biome.names) if biome.names else biome.key.capitalize()

        sentences = [rng.choice(biome.scenes)] if biome.scenes else []
        if context.feature:
            sentences.append(f"Close by you see {context.feature}.")
        if biome.details:
            sentences.append(rng.choice(biome.details))
        for horizon in context.horizons[:2]:
            sentences.append(self.horizon_sentence(horizon))

        places = []
        for kind in biome.places:
            if rng.random() < kind.chance:
                places.append(LocalPlaceDraft(kind=kind, name=kind.name, desc=kind.desc))
        return AreaDraft(name=name, desc=" ".join(sentences), places=places)

    @staticmethod
    def horizon_sentence(horizon: Horizon) -> str:
        text = f"To the {horizon.direction}, {horizon.biome.horizon or horizon.biome.plural}."
        return text[0].upper() + text[1:]


GENERATOR = TemplateGenerator()
