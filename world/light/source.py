"""Things that give light: torches, candles. They burn fuel while lit."""

from django.conf import settings
from evennia import AttributeProperty
from evennia.scripts.scripts import DefaultScript
from evennia.utils import gametime
from evennia.utils.utils import lazy_property

CATEGORY = "light"


class LightHandler:
    """Lit state and fuel of a light source. Fuel is counted in game seconds."""

    def __init__(self, obj):
        self.obj = obj

    @property
    def is_lit(self) -> bool:
        return self.obj.tags.has("lit", category=CATEGORY)

    @property
    def level(self) -> int:
        return self.obj.brightness if self.is_lit else 0

    @property
    def fuel(self) -> float:
        """Game seconds of burning left."""
        fuel = self.obj.attributes.get("fuel", default=self.obj.default_fuel, category=CATEGORY)
        if self.is_lit:
            lit_at = self.obj.attributes.get("lit_at", default=gametime.gametime(), category=CATEGORY)
            fuel -= gametime.gametime() - lit_at
        return max(0.0, fuel)

    def light(self) -> bool:
        if self.is_lit or self.fuel <= 0:
            return False
        self.obj.attributes.add("lit_at", gametime.gametime(), category=CATEGORY)
        self.obj.tags.add("lit", category=CATEGORY)
        self.obj.scripts.add(BurnScript, autostart=False).start(interval=max(1, self.fuel / settings.TIME_FACTOR))
        return True

    def extinguish(self) -> bool:
        if not self.is_lit:
            return False
        remaining = self.fuel
        self.obj.attributes.add("fuel", remaining, category=CATEGORY)
        self.obj.tags.remove("lit", category=CATEGORY)
        for script in self.obj.scripts.get("burn"):
            script.delete()
        return True


class LightSourceMixin:
    """A light source. Tune `brightness` (0-100) and `default_fuel` (game seconds)."""

    brightness = AttributeProperty(default=50, category=CATEGORY)
    default_fuel = 3600
    burn_out_message = "$Your() $obj(source) burns out."

    @lazy_property
    def light(self) -> LightHandler:
        return LightHandler(self)

    def get_display_states(self, looker, **kwargs) -> list[str]:
        states = super().get_display_states(looker, **kwargs)
        if self.light.is_lit:
            states.append("lit")
        return states

    def at_burn_out(self):
        self.light.extinguish()
        holder = self.location
        room = holder if holder and not holder.location else (holder.location if holder else None)
        if room:
            from world.utils import DisplayNameWrapper

            room.msg_contents(
                self.burn_out_message if holder is not room else "$obj(source) burns out.",
                from_obj=holder if holder is not room else None,
                mapping={"source": DisplayNameWrapper(self, command_narration=True)},
            )

    def at_pre_move(self, destination, move_type="move", **kwargs):
        """A flame goes out when it is put away in a container."""
        if self.light.is_lit and destination and destination.tags.has("container", category="container"):
            self.light.extinguish()
        return super().at_pre_move(destination, move_type=move_type, **kwargs)


class BurnScript(DefaultScript):
    """Fires once, when the light source runs out of fuel."""

    def at_script_creation(self):
        self.key = "burn"
        self.persistent = True
        self.start_delay = True
        self.repeats = 1

    def at_repeat(self):
        self.obj.at_burn_out()
