"""
Room

Rooms are simple containers that has no location of their own.

"""

from evennia import AttributeProperty
from evennia.objects.objects import DefaultRoom
import evennia
from evennia.utils.utils import lazy_property
from world import gameclock, moon
from world.physical.liquid import LiquidContainerMixin

from .hextile import HexTile
from .objects import ObjectParent


class Room(LiquidContainerMixin, ObjectParent, DefaultRoom):
    """
    Rooms are like any Object, except their location is None
    (which is default). They also use basetype_setup() to
    add locks so they cannot be puppeted or picked up.
    (to change that, use at_object_creation instead)

    See mygame/typeclasses/objects.py for a list of
    properties and methods available on all Objects.
    """

    temperature = AttributeProperty(default=20.0, category="environment")

    @property
    def air(self) -> float:
        """The temperature of the air (C), fires aside."""
        return self.temperature

    @air.setter
    def air(self, celsius: float | None) -> None:
        self.temperature = 20.0 if celsius is None else celsius

    def describe_weather(self) -> str:
        """What the sky is doing, for places under it."""
        return ""

    def get_display_footer(self, looker, **kwargs):
        """The weather, and the air when it is anything but mild."""
        from world.temperature import air_around, describe_air

        word = describe_air(air_around(looker, self))
        air = "" if word == "mild" else f"It is {word} here."
        weather = " ".join(part for part in (self.describe_weather(), air) if part)
        return "\n".join(part for part in (super().get_display_footer(looker, **kwargs), weather) if part)

    def accepts(self, liquid) -> bool:
        """Spilled liquids of different kinds lie side by side on the floor."""
        return True

    def set_hex_by_coords(self, q: int, r: int, s: int):
        """Link this room to a hex tile identified by cube coords.

        Stores the `HexTile.id` in an Evennia Attribute `hex_id` (category
        "environment"). Creates the `HexTile` if it does not exist.
        """
        # q + r + s must be 0 for valid cube coords; enforce lightly here
        if (q + r + s) != 0:
            raise ValueError("Hex cube coords must satisfy q + r + s == 0")

        tile, _created = HexTile.get_or_create_by_coords(q, r, s, terrain="plain")
        self.attributes.add("hex_dbref", tile.dbref, category="environment")
        return tile

    def set_hex(self, tile: HexTile):
        """Link this room to an existing `HexTile` instance."""
        if not isinstance(tile, HexTile):
            raise TypeError("tile must be a HexTile instance")
        self.attributes.add("hex_dbref", tile.dbref, category="environment")
        return tile

    def get_hex_tile(self) -> HexTile | None:
        """Return the linked `HexTile` or None if not linked."""
        dbref = self.attributes.get("hex_dbref", category="environment", default=None)
        if not dbref:
            return None
        objs = evennia.search_object(dbref)
        return objs[0] if objs else None

    def get_hex_coords(self) -> tuple[int, int, int] | None:
        """Return (q, r, s) for the linked hex or None if not linked."""
        tile = self.get_hex_tile()
        if tile is None:
            return None
        return (int(tile.db.q or 0), int(tile.db.r or 0), int(tile.db.s or 0))


SUN_LOST_IN_CLOUDS = 0.3


class SkylightManager:
    """Read-only light source: the sun by day, the moon by night, dimmer under trees and
    clouds."""

    def __init__(self, room):
        self.room = room

    @property
    def level(self) -> int:
        weather = getattr(self.room, "weather", None)
        clouds = weather.clouds if weather is not None else 0.0
        sunlight = round(gameclock.sunlight_level() * (1 - SUN_LOST_IN_CLOUDS * clouds))
        moonlight = round(moon.moonlight_level() * (1 - clouds))
        biome = getattr(self.room, "biome", None)
        if biome is not None and not biome.open_sight:
            moonlight = round(moonlight * moon.UNDER_TREES)
        return max(sunlight, moonlight)


class ExternalRoom(Room):
    """Outdoor room lit by the sun and the moon."""

    @lazy_property
    def light(self) -> SkylightManager:
        return SkylightManager(self)

    def at_object_creation(self):
        super().at_object_creation()
        self.tags.add("external", category="environment")
