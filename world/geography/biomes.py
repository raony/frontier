"""Biomes: what a region is like, and what walking through it means.

`temperature` is the static air temperature of its outdoor areas (no climate
yet). `forage` (0 to 3) is how much the land yields, which also feeds game;
`small_game` and `big_game` name the wild animals that can turn up there;
`forage_yields` what foraging turns up. `wood` (0 to 3) is how much
deadwood lies about for firewood (driftwood on a beach). `water` (0 to 3) is
how readily fresh water is found, and `water_sources` what it is found as. `pace`
multiplies the time to cross a mile and `effort` is the tiredness an hour of walking
there costs (`mile_effort` what crossing a mile does). `names`, `scenes` and `details` feed the template
generator; `places` are smaller places that can hide inside an area.
"""

from __future__ import annotations

from dataclasses import dataclass, field


WALKING_MINUTES = 20


@dataclass(frozen=True)
class LocalPlaceKind:
    key: str
    name: str
    desc: str
    chance: float
    outdoor: bool = True
    temperature: float | None = None


@dataclass(frozen=True)
class Biome:
    key: str
    plural: str
    aliases: tuple[str, ...]
    temperature: float
    pace: float
    effort: float
    names: tuple[str, ...] = ()
    scenes: tuple[str, ...] = ()
    details: tuple[str, ...] = ()
    horizon: str = ""
    view: str = ""
    open_sight: bool = True
    places: tuple[LocalPlaceKind, ...] = field(default_factory=tuple)
    passable: bool = True
    forage: float = 0.0
    small_game: tuple[str, ...] = ()
    big_game: tuple[str, ...] = ()
    forage_yields: tuple[str, ...] = ()
    wood: float = 0.0
    water: float = 0.0
    water_sources: tuple[str, ...] = ()

    @property
    def mile_minutes(self) -> float:
        return WALKING_MINUTES * self.pace

    @property
    def mile_effort(self) -> float:
        return self.effort * self.mile_minutes / 60


BIOMES: dict[str, Biome] = {}


def register(biome: Biome) -> Biome:
    BIOMES[biome.key] = biome
    return biome


def get_biome(key: str | None) -> Biome | None:
    return BIOMES.get(key or "")


def biome_named(word: str) -> Biome | None:
    word = word.strip().lower()
    return next((biome for biome in BIOMES.values() if word == biome.key or word in biome.aliases), None)


register(Biome(
    key="plains",
    water=1.0,
    water_sources=("a creek",),
    wood=1.0,
    forage_yields=("wild berries", "wild onions"),
    forage=2.0,
    small_game=("hare",),
    big_game=("deer",),
    plural="the plains",
    aliases=("plain", "grassland", "grasslands", "meadows"),
    temperature=18,
    pace=1.0,
    effort=6,
    names=("Open Grassland", "Rolling Plain", "Tall Grass", "Windswept Meadow", "Wildflower Field"),
    scenes=(
        "Grass runs knee-high in every direction, rippling under the wind.",
        "A wide, gently rolling plain opens under a huge sky.",
        "Tall grasses and scattered wildflowers cover the low swells of the land.",
    ),
    details=(
        "Grasshoppers leap away from every step.",
        "A hawk circles high overhead.",
        "A faint game trail winds through the grass.",
        "Here and there a thornbush breaks the sea of grass.",
    ),
    horizon="open grassland stretches away",
    view="the grass runs on, open and rolling",
    places=(LocalPlaceKind("hollow", "a grassy hollow", "A shallow hollow shelters you from the wind; the grass here is lush and soft.", 0.2),),
))

register(Biome(
    key="forest",
    water=2.0,
    water_sources=("a brook", "a spring"),
    wood=3.0,
    forage_yields=("hazelnuts", "mushrooms", "wild berries"),
    forage=3.0,
    small_game=("hare",),
    big_game=("deer",),
    plural="the forest",
    aliases=("forests", "woods", "wood", "trees"),
    temperature=15,
    pace=1.5,
    effort=7,
    names=("Deep Woods", "Old Oak Wood", "Shadowed Forest", "Birch Stand", "Mossy Woodland"),
    scenes=(
        "Old trees stand close together, their canopy turning the light green and dim.",
        "A mixed wood of oak and birch, the ground soft with fallen leaves.",
        "Mossy trunks and tangled undergrowth crowd around a narrow way through.",
    ),
    details=(
        "Somewhere a woodpecker drums.",
        "The air smells of damp earth and mushrooms.",
        "A fallen trunk lies across the way, furred with moss.",
        "Squirrels scold from the branches above.",
    ),
    horizon="the dark line of a forest rises",
    view="trees stand close together, dark under the canopy",
    open_sight=False,
    places=(LocalPlaceKind("thicket", "a dense thicket", "Brambles and young trees close in around a small, hidden clearing.", 0.3),),
))

register(Biome(
    key="hills",
    water=1.5,
    water_sources=("a spring",),
    wood=1.5,
    forage_yields=("wild berries", "sorrel leaves"),
    forage=2.0,
    small_game=("hare",),
    big_game=("deer",),
    plural="the hills",
    aliases=("hill", "highlands", "downs"),
    temperature=13,
    pace=1.5,
    effort=9,
    names=("Rolling Hills", "Stony Rise", "Heather Slope", "Windy Hilltop"),
    scenes=(
        "Rounded hills fold into one another, their slopes covered in heather and stone.",
        "The ground rises and falls in long, tiring swells.",
    ),
    details=(
        "Loose stones shift underfoot.",
        "Sheep-cropped turf gives way to bare rock on the crests.",
        "The wind is stronger up here.",
    ),
    horizon="hills roll away",
    view="the ground rises and falls in grassy hills",
    places=(LocalPlaceKind("overhang", "a rock overhang", "A ledge of rock juts out from the hillside, leaving a dry, sheltered hollow beneath.", 0.25),),
))

register(Biome(
    key="mountains",
    water=2.0,
    water_sources=("a mountain stream",),
    wood=1.0,
    forage_yields=("pine nuts",),
    forage=1.0,
    small_game=("hare",),
    big_game=(),
    plural="the mountains",
    aliases=("mountain", "peaks", "peak"),
    temperature=4,
    pace=2.5,
    effort=11,
    names=("Rocky Slope", "Mountainside", "Scree Field", "High Pass", "Steep Ravine"),
    scenes=(
        "The slope climbs steeply among boulders and twisted pines.",
        "Grey rock rises on every side, streaked with old snow in the shadows.",
        "A narrow way picks between cliffs and fields of loose scree.",
    ),
    details=(
        "The air is thin and cold.",
        "Far below, the lowlands spread out like a map.",
        "A marmot whistles a warning from the rocks.",
        "Meltwater trickles over the stones.",
    ),
    horizon="mountains rise",
    view="the ground climbs to bare rock and scree",
    places=(LocalPlaceKind("cave", "a cave", "A cave opens into the mountainside. The air inside is still and cool, and the light fades quickly toward the back.", 0.35, outdoor=False, temperature=10),),
))

register(Biome(
    key="marsh",
    water=3.0,
    water_sources=("a pool of dark water",),
    wood=0.5,
    forage_yields=("cattail roots",),
    forage=2.0,
    small_game=(),
    big_game=(),
    plural="the marsh",
    aliases=("marshes", "swamp", "bog", "wetlands"),
    temperature=19,
    pace=2.0,
    effort=10,
    names=("Reedy Marsh", "Sedge Bog", "Still Pools"),
    scenes=(
        "Reeds stand head-high around dark, still water.",
        "The ground squelches and gives way between tussocks of sedge.",
    ),
    details=("Frogs fall silent as you approach.", "Midges hang in clouds over the water.", "The air smells of rot and mint."),
    horizon="flat marshland spreads",
    view="reeds and still pools spread out, flat and wet",
))

register(Biome(
    key="beach",
    water=0.3,
    water_sources=("a freshwater seep",),
    wood=1.0,
    forage_yields=("mussels",),
    forage=0.5,
    small_game=(),
    big_game=(),
    plural="the coast",
    aliases=("coast", "shore", "beaches", "sand"),
    temperature=20,
    pace=1.2,
    effort=7,
    names=("Sandy Shore", "Dune Grass", "Pebble Beach", "Tide Line"),
    scenes=(
        "Pale sand slopes down to the breaking waves.",
        "Dunes tufted with grass run along the edge of the sea.",
    ),
    details=("Gulls wheel and cry overhead.", "The wind tastes of salt.", "Driftwood lies bleached along the tide line."),
    horizon="the land falls away to the coast",
    view="the land drops to sand and shingle",
    places=(LocalPlaceKind("pools", "the tide pools", "Rock pools left by the tide hold crabs, weed and tiny darting fish.", 0.3),),
))

register(Biome(
    key="sea",
    water=0.0,
    water_sources=(),
    wood=0.0,
    forage_yields=(),
    forage=0.0,
    small_game=(),
    big_game=(),
    plural="the sea",
    aliases=("ocean", "water"),
    temperature=14,
    pace=1.0,
    effort=0,
    horizon="the sea glitters",
    view="open water stretches to the horizon",
    passable=False,
))
