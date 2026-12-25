"""Biomes: what a region is like, and what walking through it means.

`temperature` is the mean of its air over the year (C), `season_swing` how much warmer
summer and colder winter are, `day_swing` afternoon and night (`world.climate`). `rain`
multiplies how much of the time it rains and `wind` how hard it blows; `canopy` is how
much of the rain the trees catch, `wading` how wet walking there gets your legs. `by_season` multiplies the forage from spring to winter. `forage` (0 to 3) is how much the land yields, which also feeds game;
`small_game` and `big_game` name the wild animals that can turn up there and
`predators` those that hunt people;
`forage_yields` what foraging turns up. `wood` (0 to 3) is how much
deadwood lies about for firewood (driftwood on a beach), `trees` (0 to 3) how many there
are to cut (under 1 only brush) and `woods` which kinds, with how common each is. `water` (0 to 3) is
how readily fresh water is found, and `water_sources` what it is found as. `pace`
multiplies the time to cross a mile and `effort` is the tiredness an hour of walking
there costs (`mile_effort` what crossing a mile does). `names`, `scenes` and `details` feed the template
generator; `places` are smaller places that can hide inside an area, and others `inside` them.
"""

from __future__ import annotations

from dataclasses import dataclass, field


WALKING_MINUTES = 24


@dataclass(frozen=True)
class LocalPlaceKind:
    key: str
    name: str
    desc: str
    chance: float
    outdoor: bool = True
    temperature: float | None = None
    rain: float = 1.0
    wind: float = 1.0
    inside: tuple[LocalPlaceKind, ...] = ()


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
    predators: tuple[str, ...] = ()
    forage_yields: tuple[str, ...] = ()
    wood: float = 0.0
    trees: float = 0.0
    woods: tuple[tuple[str, float], ...] = ()
    water: float = 0.0
    water_sources: tuple[str, ...] = ()
    season_swing: float = 9.0
    day_swing: float = 5.0
    rain: float = 1.0
    wind: float = 1.0
    canopy: float = 0.0
    wading: float = 0.0
    by_season: tuple[float, float, float, float] = (0.8, 1.0, 1.2, 0.4)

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
    trees=0.5,
    woods=(("hazel", 2), ("willow", 1)),
    predators=("wolf",),
    water=1.0,
    water_sources=("a creek",),
    wood=1.0,
    forage_yields=("wild berries", "wild onions", "wild greens", "bird eggs", "burdock roots"),
    forage=2.0,
    small_game=("hare",),
    big_game=("deer",),
    plural="the plains",
    aliases=("plain", "grassland", "grasslands", "meadows"),
    temperature=12,
    season_swing=10,
    rain=0.9,
    wind=1.1,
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
    places=(LocalPlaceKind("hollow", "a grassy hollow", "A shallow hollow shelters you from the wind; the grass here is lush and soft.", 0.2, wind=0.3),),
))

register(Biome(
    key="forest",
    trees=3.0,
    woods=(("oak", 4), ("birch", 3), ("ash", 2), ("hazel", 2), ("linden", 1), ("elm", 1), ("yew", 0.4)),
    predators=("wolf", "bear"),
    water=2.0,
    water_sources=("a brook", "a spring"),
    wood=3.0,
    forage_yields=("hazelnuts", "mushrooms", "wild berries", "wild garlic", "bird eggs", "beech nuts"),
    forage=3.0,
    small_game=("hare",),
    big_game=("deer",),
    plural="the forest",
    aliases=("forests", "woods", "wood", "trees"),
    temperature=11,
    day_swing=3.5,
    rain=1.1,
    wind=0.45,
    canopy=0.4,
    pace=2.0,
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
    places=(LocalPlaceKind("thicket", "a dense thicket", "Brambles and young trees close in around a small, hidden clearing.", 0.3, rain=0.6, wind=0.2),),
))

register(Biome(
    key="hills",
    trees=1.5,
    woods=(("ash", 2), ("birch", 2), ("hazel", 2), ("pine", 1), ("yew", 0.7)),
    predators=("wolf", "bear"),
    water=1.5,
    water_sources=("a spring",),
    wood=1.5,
    forage_yields=("wild berries", "sorrel leaves", "wild greens", "rose hips"),
    forage=2.0,
    small_game=("hare",),
    big_game=("deer",),
    plural="the hills",
    aliases=("hill", "highlands", "downs"),
    temperature=9,
    rain=1.1,
    wind=1.4,
    pace=2.0,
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
    places=(LocalPlaceKind("overhang", "a rock overhang", "A ledge of rock juts out from the hillside, leaving a dry, sheltered hollow beneath.", 0.25, rain=0.0, wind=0.4),),
))

register(Biome(
    key="mountains",
    trees=1.0,
    woods=(("pine", 5), ("birch", 1), ("yew", 0.5)),
    predators=("wolf", "bear"),
    water=2.0,
    water_sources=("a mountain stream",),
    wood=1.0,
    forage_yields=("pine nuts", "wild greens"),
    forage=1.0,
    small_game=("hare",),
    big_game=(),
    plural="the mountains",
    aliases=("mountain", "peaks", "peak"),
    temperature=1,
    rain=1.4,
    wind=1.6,
    pace=4.2,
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
    places=(LocalPlaceKind("cave", "a cave", "A cave opens into the mountainside. The air inside is still and cool, and the light fades quickly toward the back.", 0.35, outdoor=False, temperature=10, inside=(
        LocalPlaceKind("passage", "a low passage", "You have to stoop. The rock is damp to the touch and every sound comes back to you.", 0.6, outdoor=False, temperature=9, inside=(
            LocalPlaceKind("chamber", "a hidden chamber", "The passage opens into a chamber hung with pale stone teeth. Water drips somewhere, slow and even.", 0.7, outdoor=False, temperature=9),
        )),
    )),),
))

register(Biome(
    key="marsh",
    trees=1.0,
    woods=(("willow", 3), ("alder", 3)),
    water=3.0,
    water_sources=("a pool of dark water",),
    wood=0.5,
    by_season=(0.9, 1.0, 1.0, 0.8),
    forage_yields=("cattail roots", "bird eggs"),
    forage=2.0,
    small_game=(),
    big_game=(),
    plural="the marsh",
    aliases=("marshes", "swamp", "bog", "wetlands"),
    temperature=12,
    day_swing=4,
    wading=0.5,
    rain=1.1,
    pace=4.2,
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
    by_season=(1.0, 1.0, 1.0, 1.0),
    forage_yields=("mussels", "bird eggs"),
    forage=0.5,
    small_game=(),
    big_game=(),
    plural="the coast",
    aliases=("coast", "shore", "beaches", "sand"),
    temperature=13,
    season_swing=7,
    day_swing=3,
    wind=1.4,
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
    temperature=12,
    season_swing=6,
    day_swing=1,
    wind=1.6,
    pace=1.0,
    effort=0,
    horizon="the sea glitters",
    view="open water stretches to the horizon",
    passable=False,
))
