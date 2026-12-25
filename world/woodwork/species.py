"""Kinds of tree and what the wood of each is good for.

`shaft` and `bow` multiply how well a spear or a bow made of it works, `burns` how long a
piece feeds a fire and `lasts` how long what is built of it stands. `density` is next to an
average wood. Only some kinds split cleanly into planks (`splits`) and only some have inner
bark that comes off in long strips to make fibres of (`bast`). A `shrub` gives poles, never
logs. Which kinds grow where is up to the biome (`Biome.woods`, with how common each is); an
area has a few of them (`growing_in`).
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass

MOST_KINDS = 4
FEWEST_KINDS = 2
BEST = 1.05


@dataclass(frozen=True)
class Species:
    key: str
    density: float = 1.0
    shaft: float = 0.85
    bow: float = 0.6
    burns: float = 1.0
    lasts: float = 1.0
    splits: bool = False
    bast: bool = False
    shrub: bool = False

    def uses(self) -> list[str]:
        """What a woodworker would say it is good for."""
        found = []
        if self.bow >= BEST:
            found.append("the best bows" if self.bow >= 1.2 else "good bows")
        if self.shaft >= BEST:
            found.append("strong spears")
        if self.splits:
            found.append("planks")
        if self.bast:
            found.append("bark for fibres")
        if self.lasts >= 2:
            found.append("buildings that last")
        if self.burns >= 1.2:
            found.append("slow-burning firewood")
        if self.shrub:
            found.append("poles, but no logs")
        return found


SPECIES = {
    species.key: species
    for species in (
        Species("oak", density=1.2, shaft=0.9, bow=0.7, burns=1.3, lasts=3.0, splits=True),
        Species("ash", density=1.1, shaft=1.2, bow=0.95, burns=1.25, splits=True),
        Species("birch", shaft=0.95, bow=0.75, lasts=0.5),
        Species("elm", density=1.05, shaft=0.95, bow=1.1, burns=0.9, bast=True),
        Species("linden", density=0.8, shaft=0.7, bow=0.5, burns=0.7, lasts=0.5, bast=True),
        Species("yew", density=1.1, shaft=1.05, bow=1.3, burns=1.1, lasts=3.0),
        Species("hazel", shaft=1.05, bow=0.9, burns=0.9, lasts=0.6, shrub=True),
        Species("pine", density=0.85, shaft=0.9, bow=0.65, burns=0.8, lasts=1.2, splits=True),
        Species("alder", density=0.85, shaft=0.8, bow=0.55, burns=0.7, lasts=0.8),
        Species("willow", density=0.75, shaft=0.7, bow=0.5, burns=0.7, lasts=0.4, bast=True),
    )
}


def species_of(obj) -> Species | None:
    """The kind of wood `obj` is of, if it is known."""
    return SPECIES.get(getattr(obj, "wood", None) or "")


def split_species(text: str) -> tuple[Species | None, str]:
    """Take the name of a kind of wood out of `text`: 'yew bow' gives (yew, 'bow')."""
    words = text.lower().split()
    for index, word in enumerate(words):
        species = SPECIES.get(word) or SPECIES.get(word.removesuffix("s"))
        if species:
            return species, " ".join(words[:index] + words[index + 1 :])
    return None, " ".join(words)


def named_in(area) -> list[str]:
    """Kinds of tree that the area's own name and description speak of."""
    text = f"{area.plain_name} {(area.db.desc or '').replace(area.feature or '', '')}".lower()
    return [key for key in SPECIES if re.search(rf"\b{key}s?\b", text)]


def growing_in(area) -> tuple[Species, ...]:
    """The kinds that grow in an area, the commonest of its biome likeliest; always the same.
    The commonest come first: that is what one cuts without being choosy."""
    biome = getattr(area, "biome", None)
    if biome is None or not biome.woods or getattr(area, "cell", None) is None:
        return ()
    chance = random.Random(f"trees:{area.cell_key}")
    left = dict(biome.woods)
    chosen = [key for key in named_in(area) if key in left][:MOST_KINDS]
    for key in chosen:
        left.pop(key)
    wanted = chance.randint(min(FEWEST_KINDS, len(biome.woods)), min(MOST_KINDS, len(biome.woods)))
    while left and len(chosen) < wanted:
        key = chance.choices(list(left), weights=list(left.values()))[0]
        left.pop(key)
        chosen.append(key)
    common = dict(biome.woods)
    return tuple(SPECIES[key] for key in sorted(chosen, key=lambda key: -common[key]))
