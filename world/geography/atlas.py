"""The known world: every region of the map, with its biome and its feature.

Drawn by hand around the starting plains: mountains to the north, forest to the east,
the sea to the west and south-west, and a river that comes down from the waterfall
through the ford and the fallen tree to the marshes and the southern shore. Neighbouring
regions make sense next to each other. Builders change regions in play with `@region`.
"""

from __future__ import annotations

SEA = ("sea", "open water")

ATLAS: dict[tuple[int, int], tuple[str, str]] = {
    (0, -5): ("mountains", "a glacier's blue tongue"),
    (1, -5): ("mountains", "a pass between two horns of rock"),
    (2, -5): ("mountains", "a frozen tarn"),
    (3, -5): ("hills", "a tumbled stone tower no one remembers building"),
    (4, -5): ("hills", "a scree slope that sings in the wind"),
    (5, -5): ("forest", "a grove of white birches"),
    (-1, -4): ("mountains", "a peak shaped like a broken tooth"),
    (0, -4): ("mountains", "a hanging valley full of flowers"),
    (1, -4): ("mountains", "an eagle's cliff"),
    (2, -4): ("hills", "a spring that steams in the cold"),
    (3, -4): ("hills", "a ridge of black rock"),
    (4, -4): ("forest", "a larch split down the middle and still green"),
    (5, -4): ("forest", "a stream under arched roots"),
    (-2, -3): ("mountains", "a knife-edged ridge"),
    (-1, -3): ("mountains", "a lake as round as a coin"),
    (0, -3): ("mountains", "a natural arch of rock"),
    (1, -3): ("hills", "a hill with a flat top"),
    (2, -3): ("hills", "a rowan growing out of a boulder"),
    (3, -3): ("forest", "a stand of pines without undergrowth"),
    (4, -3): ("forest", "a beaver dam across a stream"),
    (5, -3): ("forest", "a hill crowned with yews"),
    (-3, -2): ("hills", "a line of standing slabs along a crest"),
    (-2, -2): ("mountains", "a gorge with a roaring stream"),
    (-1, -2): ("mountains", "a cave mouth hung with icicles"),
    (0, -2): ("mountains", "a twin-peaked summit"),
    (1, -2): ("hills", "a standing stone on a bare crest"),
    (2, -2): ("forest", "a moss-covered boulder the size of a house"),
    (3, -2): ("forest", "a clearing ringed with foxgloves"),
    (4, -2): ("plains", "a mound with a lone hawthorn"),
    (5, -2): ("plains", "a dry riverbed of white pebbles"),
    (-4, -1): ("hills", "a chalk scar seen for miles"),
    (-3, -1): ("hills", "a tarn among the heather"),
    (-2, -1): ("hills", "a crag where ravens nest"),
    (-1, -1): ("mountains", "a cliff riddled with caves"),
    (0, -1): ("mountains", "a waterfall spilling over a granite lip"),
    (1, -1): ("forest", "a giant hollow oak"),
    (2, -1): ("forest", "a forest pool fed by a spring"),
    (3, -1): ("forest", "a fallen beech bridging a gully"),
    (4, -1): ("plains", "a wallow trodden by great beasts"),
    (5, -1): ("plains", "a pair of leaning poplars"),
    (-5, 0): ("beach", "a natural arch in the sea cliff"),
    (-4, 0): ("plains", "a spring under an old willow"),
    (-3, 0): ("hills", "a grassy ringfort"),
    (-2, 0): ("hills", "a cairn of lichen-covered stones"),
    (-1, 0): ("plains", "a gravel ford across a clear creek"),
    (0, 0): ("plains", "a lone oak on a low rise"),
    (1, 0): ("plains", "a lightning-struck pine"),
    (2, 0): ("forest", "a creek running through a ravine"),
    (3, 0): ("forest", "a lime tree humming with bees"),
    (4, 0): ("plains", "a sea of blue flax"),
    (5, 0): ("hills", "a red sandstone bluff"),
    (-5, 1): SEA,
    (-4, 1): ("beach", "a stream running out over black sand"),
    (-3, 1): ("beach", "a whale's skeleton half buried in the sand"),
    (-2, 1): SEA,
    (-1, 1): ("beach", "a sea stack offshore"),
    (0, 1): ("plains", "a river crossing at a fallen tree"),
    (1, 1): ("plains", "a ring of old standing stones"),
    (2, 1): ("forest", "an alder wood along a brook"),
    (3, 1): ("forest", "a sunken lane between old banks"),
    (4, 1): ("plains", "a boulder split clean in two"),
    (-5, 2): SEA,
    (-4, 2): SEA,
    (-3, 2): SEA,
    (-2, 2): SEA,
    (-1, 2): ("beach", "the ribs of a wrecked boat"),
    (0, 2): ("marsh", "a heron rookery in dead trees"),
    (1, 2): ("plains", "a slow creek lined with willows"),
    (2, 2): ("plains", "a wild pear tree"),
    (3, 2): ("forest", "a hazel grove older than any path"),
    (-5, 3): SEA,
    (-4, 3): SEA,
    (-3, 3): SEA,
    (-2, 3): SEA,
    (-1, 3): ("beach", "a river mouth among sandbars"),
    (0, 3): ("marsh", "an island of alders in the reeds"),
    (1, 3): ("plains", "a pool where the herds drink"),
    (2, 3): ("plains", "a stump as wide as a house"),
    (-5, 4): SEA,
    (-4, 4): SEA,
    (-3, 4): SEA,
    (-2, 4): SEA,
    (-1, 4): SEA,
    (0, 4): ("beach", "a spit of shingle reaching into the sea"),
    (1, 4): ("plains", "a bare knoll above the shore"),
    (-5, 5): SEA,
    (-4, 5): SEA,
    (-3, 5): SEA,
    (-2, 5): SEA,
    (-1, 5): SEA,
    (0, 5): ("beach", "a cliff white with seabirds"),
}

STARTER_RADIUS = 2


def distance(q: int, r: int) -> int:
    return max(abs(q), abs(r), abs(q + r))


STARTER_MAP = {place: region for place, region in ATLAS.items() if distance(*place) <= STARTER_RADIUS}
