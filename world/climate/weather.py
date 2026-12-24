"""The weather over each region: clouds, rain or snow, and wind.

It is worked out from the time and the place, never stored: smooth noise that drifts
across the map, so fronts travel, neighbouring regions share their weather and nothing is
lost in a reload. The season and the biome set how much of the time it rains (`rain_share`)
and how hard the wind blows. Builders can hold the weather still everywhere (`hold`).
"""

from __future__ import annotations

import math
import zlib
from dataclasses import dataclass, replace
from functools import lru_cache

from evennia.server.models import ServerConfig

from world import gameclock
from world.geography.biomes import Biome

from .seasons import AUTUMN, SPRING, SUMMER, WINTER, season, warmth

SEED = "frontier"
HELD = "weather_held"

REGIONS_ACROSS = 4.0
DRIFT_PER_HOUR = 0.35
SLOW_HOURS = 18.0
FAST_HOURS = 5.0
SLOW_SHARE = 0.75
NOISE_SPREAD = 0.13

RAINY = {SPRING: 0.16, SUMMER: 0.10, AUTUMN: 0.20, WINTER: 0.18}
CLOUDS_PER_RAIN = 2.5
LEAST_RAIN = 0.3
MOST_RAIN = 9.0
RAIN_COOLS = 2.0
SPELL_DEGREES = 5.0
SPELL_HOURS = 60.0
CLOUDS_EVEN_OUT = 0.6
WARMEST_HOUR = 15
SNOW_BELOW = 1.5
THUNDER_ABOVE = 14.0

DRIZZLE, RAIN, HEAVY = 0.2, 1.5, 5.0
BREEZY, WINDY, GALE = 5.0, 9.0, 14.0
CLOUDY, OVERCAST = 0.25, 0.7


@dataclass(frozen=True)
class Weather:
    """`clouds` cover 0 to 1 of the sky, `rain` falls in mm of water an hour (as snow if
    `snowing`), the `wind` blows in metres a second and the air is at `temperature` (C)."""

    clouds: float = 0.0
    rain: float = 0.0
    wind: float = 2.0
    temperature: float = 20.0

    @property
    def falling(self) -> bool:
        return self.rain >= DRIZZLE

    @property
    def snowing(self) -> bool:
        return self.falling and self.temperature < SNOW_BELOW

    @property
    def thunder(self) -> bool:
        return self.rain >= HEAVY and self.temperature >= THUNDER_ABOVE

    @property
    def overcast(self) -> bool:
        return self.clouds >= OVERCAST

    @property
    def humidity(self) -> float:
        """How full of water the air is, 0 to 1: about half on a clear day, nearly all in rain."""
        return min(0.95, 0.45 + 0.25 * self.clouds + 0.05 * min(5.0, self.rain))

    @property
    def strength(self) -> int:
        """0 dry, 1 light, 2 steady, 3 heavy."""
        return sum(1 for limit in (DRIZZLE, RAIN, HEAVY) if self.rain >= limit)

    @property
    def windiness(self) -> int:
        """0 calm, 1 breezy, 2 windy, 3 a gale."""
        return sum(1 for limit in (BREEZY, WINDY, GALE) if self.wind >= limit)


PRESETS = {
    "clear": {"clouds": 0.0, "rain": 0.0, "wind": 2.0},
    "cloudy": {"clouds": 0.9, "rain": 0.0, "wind": 3.0},
    "drizzle": {"clouds": 1.0, "rain": 0.8, "wind": 3.0},
    "rain": {"clouds": 1.0, "rain": 3.0, "wind": 5.0},
    "storm": {"clouds": 1.0, "rain": 8.0, "wind": 15.0},
    "windy": {"clouds": 0.3, "rain": 0.0, "wind": 11.0},
}


def hold(preset: str | None) -> None:
    """Keep the weather everywhere at one of PRESETS; None lets it change again."""
    if preset is not None and preset not in PRESETS:
        raise ValueError(f"Unknown weather '{preset}'.")
    if preset:
        ServerConfig.objects.conf(HELD, preset)
    else:
        ServerConfig.objects.conf(HELD, delete=True)


def held() -> str | None:
    return ServerConfig.objects.conf(HELD, default=None)


@lru_cache(maxsize=4096)
def _corner(name: str, x: int, y: int, t: int) -> float:
    return zlib.crc32(f"{SEED}:{name}:{x}:{y}:{t}".encode()) / 2**32


def _smooth(share: float) -> float:
    return share * share * (3 - 2 * share)


def _noise(name: str, x: float, y: float, t: float) -> float:
    """Smooth noise from 0 to 1, mostly near the middle."""
    x0, y0, t0 = math.floor(x), math.floor(y), math.floor(t)
    fx, fy, ft = _smooth(x - x0), _smooth(y - y0), _smooth(t - t0)
    total = 0.0
    for dx, wx in ((0, 1 - fx), (1, fx)):
        for dy, wy in ((0, 1 - fy), (1, fy)):
            for dt, wt in ((0, 1 - ft), (1, ft)):
                total += wx * wy * wt * _corner(name, x0 + dx, y0 + dy, t0 + dt)
    return total


def _rank(value: float) -> float:
    """Spread noise evenly, so that it is above 0.9 about a tenth of the time."""
    return 0.5 * (1 + math.erf((value - 0.5) / (NOISE_SPREAD * math.sqrt(2))))


def _field(name: str, region, hours: float) -> float:
    """How far one quantity is above its usual here and now, 0 to 1, evenly spread."""
    x = (region.q + region.r / 2 - DRIFT_PER_HOUR * hours) / REGIONS_ACROSS
    y = region.r * 0.866 / REGIONS_ACROSS
    slow = _noise(f"{name}-slow", x, y, hours / SLOW_HOURS)
    fast = _noise(f"{name}-fast", 2 * x, 2 * y, hours / FAST_HOURS)
    return _rank(SLOW_SHARE * slow + (1 - SLOW_SHARE) * fast)


def rain_share(biome: Biome, at: gameclock.GameDateTime) -> float:
    """The part of the time it rains there at this time of the year."""
    return RAINY[season(at)] * biome.rain


def natural_weather(region, biome: Biome, at: gameclock.GameDateTime) -> Weather:
    hours = at.to_seconds() / 3600
    share = rain_share(biome, at)
    wetness = _field("wet", region, hours)
    force = max(0.0, (wetness - (1 - share)) / share)
    clouds = min(1.0, max(0.0, (wetness - (1 - (1 + CLOUDS_PER_RAIN) * share)) / (CLOUDS_PER_RAIN * share)))
    rain = LEAST_RAIN + (MOST_RAIN - LEAST_RAIN) * force**2 if force > 0 else 0.0
    wind = biome.wind * (1.5 + 9 * _field("wind", region, hours) ** 3 + 4 * force)
    return _with_air(Weather(clouds, rain, wind), region, biome, at)


def _with_air(weather: Weather, region, biome: Biome, at: gameclock.GameDateTime) -> Weather:
    hours = at.to_seconds() / 3600
    spell = 2 * _rank(_noise("spell", region.q / 8, region.r / 8, hours / SPELL_HOURS)) - 1
    by_day = math.cos(2 * math.pi * (at.fractional_hour - WARMEST_HOUR) / 24)
    degrees = (
        biome.temperature
        + biome.season_swing * warmth(at)
        + SPELL_DEGREES * spell * abs(spell)
        + biome.day_swing * by_day * (1 - CLOUDS_EVEN_OUT * weather.clouds)
        - (RAIN_COOLS if weather.falling else 0.0)
    )
    return replace(weather, temperature=degrees)


def weather_over(region, biome: Biome, at: gameclock.GameDateTime | None = None) -> Weather:
    """The weather over open land in `region` now (or `at`)."""
    at = at or gameclock.now()
    preset = held()
    if preset:
        return _with_air(Weather(**PRESETS[preset]), region, biome, at)
    return natural_weather(region, biome, at)


SKY_WORDS = ("The sky is clear.", "Clouds drift across the sky.", "The sky is overcast.")
RAIN_WORDS = ("", "It is drizzling.", "It is raining.", "It is pouring with rain.")
SNOW_WORDS = ("", "A little snow is falling.", "It is snowing.", "Snow is falling thick and fast.")
WIND_WORDS = ("", "A breeze is blowing.", "It is windy.", "A gale is blowing.")


def describe_sky(weather: Weather) -> str:
    """What you see looking up: the clouds, or what falls from them, and the wind."""
    if weather.thunder:
        sky = "A thunderstorm rages."
    elif weather.falling:
        sky = (SNOW_WORDS if weather.snowing else RAIN_WORDS)[weather.strength]
    else:
        sky = SKY_WORDS[sum(1 for limit in (CLOUDY, OVERCAST) if weather.clouds >= limit)]
    return " ".join(part for part in (sky, WIND_WORDS[weather.windiness]) if part)


def describe_change(before: Weather, after: Weather) -> str | None:
    """What to tell someone outdoors when the weather turned from `before` into `after`."""
    said = [text for text in (_rain_change(before, after), _wind_change(before, after)) if text]
    return " ".join(said) or None


def _rain_change(before: Weather, after: Weather) -> str | None:
    if after.thunder and not before.thunder:
        return "Thunder rolls, and a storm breaks over the land."
    if not after.falling:
        return ("The snow stops." if before.snowing else "The rain stops.") if before.falling else None
    kind = "snow" if after.snowing else "rain"
    if not before.falling:
        return "It starts to drizzle." if after.strength == 1 and not after.snowing else f"It starts to {kind}."
    if after.snowing != before.snowing:
        return "The rain turns to snow." if after.snowing else "The snow turns to rain."
    if after.strength > before.strength:
        return f"The {kind} gets heavier."
    if after.strength < before.strength:
        return f"The {kind} eases."
    return None


def _wind_change(before: Weather, after: Weather) -> str | None:
    if after.windiness > max(1, before.windiness):
        return "The wind picks up." if after.windiness == 2 else "The wind rises to a gale."
    if before.windiness >= 2 > after.windiness:
        return "The wind drops."
    return None


SNOW_LOOK_BACK_DAYS = 12
SNOW_STEP_HOURS = 6
CM_PER_MM = 0.7
SETTLES = 0.95
DEEPEST_SNOW = 80.0
MELT_PER_DEGREE_HOUR = 0.07
DEPTHS = ((1.0, ""), (8.0, "A thin cover of snow lies on the ground."), (25.0, "Snow lies ankle-deep."))
DEEPEST = "Deep snow covers everything."


@lru_cache(maxsize=512)
def _snow_at(q: int, r: int, biome_key: str, step: int) -> float:
    from world.geography.biomes import get_biome
    from world.geography.lattice import Hex

    region, biome = Hex(q, r), get_biome(biome_key)
    depth = 0.0
    first = max(0, step - SNOW_LOOK_BACK_DAYS * 24 // SNOW_STEP_HOURS)
    for index in range(first, step + 1):
        at = gameclock.GameDateTime.from_seconds(index * SNOW_STEP_HOURS * 3600)
        weather = natural_weather(region, biome, at)
        if weather.snowing:
            depth = min(DEEPEST_SNOW, depth * SETTLES + weather.rain * CM_PER_MM * SNOW_STEP_HOURS)
        elif weather.temperature > 0:
            depth = max(0.0, depth - weather.temperature * MELT_PER_DEGREE_HOUR * SNOW_STEP_HOURS)
    return depth


def snow_depth(region, biome: Biome, at: gameclock.GameDateTime | None = None) -> float:
    """Centimetres of snow on the ground, from what has fallen and melted lately; none
    while the weather is held."""
    at = at or gameclock.now()
    if held() or (warmth(at) > 0.6 and biome.temperature > 5):
        return 0.0
    return _snow_at(region.q, region.r, biome.key, int(at.to_seconds() // (SNOW_STEP_HOURS * 3600)))


def describe_snow(depth: float) -> str:
    return next((words for limit, words in DEPTHS if depth < limit), DEEPEST)
