from django.conf import settings
from evennia import TICKER_HANDLER, AttributeProperty
from evennia.utils.utils import lazy_property
from world.utils import null_func

GRAMS_PER_THIRST_POINT = 50
TICK_GAME_MINUTES = 10
TICKER_ID = "metabolism"


class MetabolismHandler:
    """One need (hunger, thirst, tiredness) from 0 to 100; at 100 the creature dies.

    Creatures tune how fast a need grows with a `need_rates` mapping.
    """

    messages: tuple[str, ...] = ()
    labels: tuple[str, ...] = ()
    thresholds: tuple[int, ...] = (7, 30, 60)
    default_rate = 1.0

    def __init__(self, obj, attribute):
        self.obj = obj
        self.attribute = attribute
        self.db_attribute = f"db_{attribute}"
        self.increase_modifier = getattr(obj, "need_rates", {}).get(attribute, self.default_rate)

    @property
    def value(self):
        return self.obj.attributes.get(self.db_attribute, default=0.0, category="metabolism")

    @value.setter
    def value(self, value):
        before_level = self.level
        value = max(0, min(100, value))
        if value != self.value:
            self.obj.attributes.add(self.db_attribute, value, category="metabolism")
        if self.level > before_level:
            self.notify()
        if value >= 100:
            self.at_limit()

    @property
    def level(self):
        value = self.value or 0
        return sum(1 for threshold in self.thresholds if value >= threshold)

    def increase(self, amount=None):
        self.value += amount if amount else self.increase_modifier

    def decrease(self, amount):
        self.value -= amount

    def at_limit(self):
        """The need reached 100."""
        self.obj.die()

    def tick(self, hours=1.0):
        self.increase(self.increase_modifier * hours)

    def reset(self):
        if self.value > 0:
            self.obj.attributes.add(self.db_attribute, 0.0, category="metabolism")

    def notify(self):
        if 0 < self.level < len(self.messages):
            self.obj.msg(self.messages[self.level])

    def status(self):
        if 0 < self.level < len(self.labels):
            return self.labels[self.level]
        return None


class MetabolicNeed(MetabolismHandler):
    """A need that a faster metabolism burns through faster."""

    def tick(self, hours=1.0):
        self.increase(self.increase_modifier * self.obj.metabolism * hours)


class HungerManager(MetabolicNeed):
    default_rate = 0.3
    messages = ("", "You feel hungry.", "You're starving.", "You're gonna die.")
    labels = ("sated", "hungry", "starving", "starving to death")

    def __init__(self, obj):
        super().__init__(obj, "hunger")


class ThirstManager(MetabolicNeed):
    default_rate = 1.4
    messages = ("", "You feel thirsty.", "You're starving for water.", "You're gonna die of thirst.")
    labels = ("quenched", "thirsty", "parched", "dying of thirst")

    def __init__(self, obj):
        super().__init__(obj, "thirst")

class TirednessManager(MetabolismHandler):
    """Grows with effort; standing still recovers slowly, resting faster.

    At 100 the creature does not die: it collapses unconscious and sleeps
    until it has recovered to WAKE_BELOW.
    """

    messages = ("", "You feel tired.", "You are exhausted.", "You're about to collapse.")
    labels = ("rested", "tired", "exhausted", "about to collapse")
    idle_recovery = 0.5
    WAKE_BELOW = 50

    def __init__(self, obj):
        super().__init__(obj, "tiredness")

    def at_limit(self):
        self.obj.collapse_from_exhaustion()

    def tick(self, hours=1.0):
        effort = getattr(self.obj, "idle_effort", 0.0)
        if self.obj.is_resting:
            self.decrease((2 + self.value / 10) * hours)
            if self.obj.tags.has("unconscious", category="living_state") and self.value < self.WAKE_BELOW:
                self.obj.wake_up()
        elif self.obj.is_active:
            self.increase((1.0 + effort) * hours)
        else:
            self.value += (effort - self.idle_recovery) * hours


class MetabolismMixin:
    """Mixin for managing metabolism of a living object."""

    metabolism = AttributeProperty(default=1.0, category="metabolism")

    @lazy_property
    def hunger(self):
        return HungerManager(self)

    @lazy_property
    def thirst(self):
        return ThirstManager(self)

    @lazy_property
    def tiredness(self):
        return TirednessManager(self)

    @property
    def metabolism_handlers(self):
        return [self.hunger, self.thirst, self.tiredness]

    @property
    def is_resting(self) -> bool:
        return self.tags.has("resting", category="living_state")

    @property
    def is_unconscious(self) -> bool:
        """Knocked out by exhaustion, or by a condition (severe hypothermia...)."""
        if self.tags.has("unconscious", category="living_state"):
            return True
        health = getattr(self, "health", None)
        return bool(health and health.has_effect("unconscious"))

    @property
    def is_active(self) -> bool:
        """Walked somewhere since the last metabolism tick."""
        return self.attributes.get("moved_since_tick", default=False, category="metabolism")

    def collapse_from_exhaustion(self):
        if self.is_unconscious:
            return
        self.tags.add("unconscious", category="living_state")
        self.start_resting()
        if self.location:
            self.location.msg_contents("$You() $conj(collapse) from exhaustion and $conj(fall) asleep.", from_obj=self)

    def wake_up(self):
        self.tags.remove("unconscious", category="living_state")
        self.msg("You wake up, still tired.")

    def at_post_move(self, source_location, move_type="move", **kwargs):
        super().at_post_move(source_location, move_type=move_type, **kwargs)
        if move_type == "traverse":
            self.attributes.add("moved_since_tick", True, category="metabolism")

    @property
    def metabolism_interval(self) -> int:
        """Real seconds between ticks: TICK_GAME_MINUTES of game time."""
        return max(1, int(TICK_GAME_MINUTES * 60 / settings.TIME_FACTOR))

    def metabolism_tick(self, hours: float) -> None:
        """Everything a living body does over `hours` of game time."""
        for handler in self.metabolism_handlers:
            handler.tick(hours)
        thermal = getattr(self, "thermal", None)
        if thermal is not None:
            thermal.tick(hours)
        health = getattr(self, "health", None)
        if health is not None:
            health.tick(hours)
        self.attributes.add("moved_since_tick", False, category="metabolism")

    def stop_resting(self):
        self.tags.remove("resting", category="living_state")

    def start_resting(self):
        self.tags.add("resting", category="living_state")

    def reset_survival_stats(self):
        for handler in self.metabolism_handlers:
            handler.reset()
        self.tags.remove("unconscious", category="living_state")
        self.stop_resting()

    def start_metabolism(self, interval: int | None = None) -> None:
        """Subscribe to the shared metabolism ticker (every `interval` real seconds)."""
        self.stop_metabolism()
        interval = interval or self.metabolism_interval
        TICKER_HANDLER.add(interval, self.at_metabolism_tick, idstring=TICKER_ID, seconds=interval)
        self.attributes.add("ticker_interval", interval, category="metabolism")

    def stop_metabolism(self) -> None:
        interval = self.attributes.get("ticker_interval", category="metabolism")
        if not interval:
            return
        try:
            TICKER_HANDLER.remove(interval, self.at_metabolism_tick, idstring=TICKER_ID)
        except KeyError:
            pass
        self.attributes.remove("ticker_interval", category="metabolism")

    @property
    def metabolism_running(self) -> bool:
        return bool(self.attributes.get("ticker_interval", category="metabolism"))

    def at_metabolism_tick(self, seconds: int, **kwargs) -> None:
        """Called by the ticker: `seconds` of real time have passed."""
        if self.is_dead:
            return
        self.metabolism_tick(seconds * settings.TIME_FACTOR / 3600)

    def at_object_creation(self):
        super().at_object_creation()
        self.start_metabolism()

    def die(self):
        getattr(super(), "die", null_func)()
        self.stop_resting()
        self.stop_metabolism()

    def revive(self):
        getattr(super(), "revive", null_func)()
        self.start_metabolism()

    def update_living_status(self):
        if any(handler.value >= 100 for handler in self.metabolism_handlers):
            self.die()

    def eat(self, food, calories):
        self.hunger.decrease(calories)

    def drink(self, liquid):
        hydration = liquid.weight.value / GRAMS_PER_THIRST_POINT
        liquid.delete()
        self.thirst.decrease(hydration)
