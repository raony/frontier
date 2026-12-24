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

    def get_display_footer(self, looker, **kwargs):
        """Mention the air when it is anything but mild."""
        from world.temperature import ambient_temperature, describe_air

        footer = super().get_display_footer(looker, **kwargs)
        word = describe_air(ambient_temperature(self))
        if word == "mild":
            return footer
        air = f"It is {word} here."
        return f"{footer}\n{air}" if footer else air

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

    def get_hex_weather(self) -> str:
        """Return current macro weather from the linked hex.

        Placeholder: Until a dedicated weather system is added on `HexTile`,
        this uses a simple mapping from terrain to a representative weather.
        """
        tile = self.get_hex_tile()
        if tile is None:
            return "clear"
        terrain = (getattr(tile.db, "terrain", "") or "").lower()
        terrain_to_weather = {
            "plain": "clear",
            "plains": "clear",
            "forest": "overcast",
            "mountain": "windy",
            "hills": "breezy",
            "swamp": "humid",
            "desert": "dry",
            "tundra": "snow",
            "coast": "breezy",
            "ocean": "stormy",
        }
        return terrain_to_weather.get(terrain, "clear")


class SkylightManager:
    """Read-only light source: the sun by day, the moon by night, dimmer under trees."""

    def __init__(self, room):
        self.room = room

    @property
    def level(self) -> int:
        moonlight = moon.moonlight_level()
        biome = getattr(self.room, "biome", None)
        if biome is not None and not biome.open_sight:
            moonlight = round(moonlight * moon.UNDER_TREES)
        return max(gameclock.sunlight_level(), moonlight)


class ExternalRoom(Room):
    """Outdoor room lit by the sun and the moon."""

    @lazy_property
    def light(self) -> SkylightManager:
        return SkylightManager(self)

    def at_object_creation(self):
        super().at_object_creation()
        self.tags.add("external", category="environment")
