"""What the weather is like in a particular place, and for someone standing there."""

from __future__ import annotations

from dataclasses import replace

from evennia import AttributeProperty

from world import gameclock

from .weather import Weather, describe_sky, describe_snow, snow_depth, weather_over

SUN_WARMTH = 5.0


class UnderTheSkyMixin:
    """A place out in the land, whose air follows the season, the hour and the weather.

    `fixed_air` (set by builders with `@temperature`) holds its temperature still.
    Subclasses say where they lie with `climate_area`, and how much of the rain and
    the wind gets in with `let_in`.
    """

    fixed_air = AttributeProperty(default=None, category="environment")

    @property
    def climate_area(self):
        """The area of the map whose weather this place has."""
        return self

    @property
    def let_in(self) -> tuple[float, float]:
        """The shares of the rain and the wind that get in."""
        return 1.0, 1.0

    @property
    def weather(self) -> Weather | None:
        from world.geography.lattice import region_of

        area = self.climate_area
        cell, biome = getattr(area, "cell", None), getattr(area, "biome", None)
        if cell is None or biome is None:
            return None
        rain, wind = self.let_in
        over = weather_over(region_of(cell), biome)
        return replace(over, rain=over.rain * rain * (1 - biome.canopy), wind=over.wind * wind)

    @property
    def snow(self) -> float:
        """Centimetres of snow on the ground."""
        from world.geography.lattice import region_of

        area = self.climate_area
        cell, biome = getattr(area, "cell", None), getattr(area, "biome", None)
        if cell is None or biome is None:
            return 0.0
        return snow_depth(region_of(cell), biome) * self.let_in[0]

    @property
    def air(self) -> float:
        if self.fixed_air is not None:
            return self.fixed_air
        weather = self.weather
        return weather.temperature if weather is not None else self.temperature

    @air.setter
    def air(self, celsius: float | None) -> None:
        self.fixed_air = celsius

    def describe_weather(self) -> str:
        """The sky, the wind and the snow, as seen from here."""
        weather = self.weather
        if weather is None:
            return ""
        return " ".join(part for part in (describe_sky(weather), describe_snow(self.snow)) if part)


def weather_at(location) -> Weather | None:
    """The weather that gets to `location`; None indoors and anywhere off the map."""
    return getattr(location, "weather", None)


def reaching(obj) -> Weather | None:
    """The weather that gets to `obj` where it is, past the shelters it is by (things with
    `lets_in`, the shares of rain and wind they let through)."""
    from world.geography import proximity

    ground = proximity.on_the_ground(obj)
    weather = weather_at(ground.location)
    if weather is None:
        return None
    for other in ground.location.contents:
        shares = getattr(other, "lets_in", None)
        if shares and proximity.together(ground, other):
            weather = replace(weather, rain=weather.rain * shares[0], wind=weather.wind * shares[1])
    return weather


def sun_warmth(location) -> float:
    """Degrees the sun adds to how warm it feels to stand in it."""
    weather = weather_at(location)
    if weather is None:
        return 0.0
    canopy = location.climate_area.biome.canopy
    return SUN_WARMTH * gameclock.sunlight_level() / 100 * (1 - weather.clouds) * (1 - canopy)
