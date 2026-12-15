from evennia import AttributeProperty
from evennia.utils.utils import lazy_property
from evennia.scripts.scripts import DefaultScript
from world.utils import null_func

GRAMS_PER_THIRST_POINT = 50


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

    def tick(self):
        self.increase()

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


class HungerManager(MetabolismHandler):
    default_rate = 0.3
    messages = ("", "You feel hungry.", "You're starving.", "You're gonna die.")
    labels = ("sated", "hungry", "starving", "starving to death")

    def __init__(self, obj):
        super().__init__(obj, "hunger")


class ThirstManager(MetabolismHandler):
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

    def tick(self):
        effort = getattr(self.obj, "idle_effort", 0.0)
        if self.obj.is_resting:
            self.decrease(2 + self.value / 10)
            if self.obj.is_unconscious and self.value < self.WAKE_BELOW:
                self.obj.wake_up()
        elif self.obj.attributes.get("moved_since_tick", default=False, category="metabolism"):
            self.increase(1.0 + effort)
        else:
            self.value += effort - self.idle_recovery
        self.obj.attributes.add("moved_since_tick", False, category="metabolism")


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
        return self.tags.has("unconscious", category="living_state")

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
        return int(600 / self.metabolism)

    def stop_resting(self):
        self.tags.remove("resting", category="living_state")

    def start_resting(self):
        self.tags.add("resting", category="living_state")

    def reset_survival_stats(self):
        for handler in self.metabolism_handlers:
            handler.reset()
        self.tags.remove("unconscious", category="living_state")
        self.stop_resting()

    def start_metabolism_script(self) -> None:
        existing = self.scripts.get("metabolism_script")
        if existing:
            script = existing[0]
            if not script.is_active:
                script.start()
            return
        else:
            script = self.scripts.add(
                "world.living.metabolism.MetabolismScript",
                key="metabolism_script",
            )

    def stop_metabolism_script(self) -> None:
        for script in self.scripts.get("metabolism_script"):
            script.stop()

    def at_init(self):
        super().at_init()
        self.start_metabolism_script()

    def die(self):
        getattr(super(), "die", null_func)()
        self.stop_resting()
        self.stop_metabolism_script()

    def revive(self):
        getattr(super(), "revive", null_func)()
        self.start_metabolism_script()

    def update_living_status(self):
        if any(handler.value >= 100 for handler in self.metabolism_handlers):
            self.die()

    def eat(self, food, calories):
        self.hunger.decrease(calories)

    def drink(self, liquid):
        hydration = liquid.weight.value / GRAMS_PER_THIRST_POINT
        liquid.delete()
        self.thirst.decrease(hydration)

class MetabolismScript(DefaultScript):
    """Regularly increase hunger, thirst and tiredness on a living object."""

    def at_script_creation(self):
        """Called once when first created."""
        self.key = "metabolism_script"
        self.persistent = True
        self.start_delay = True
        self.interval = self.obj.metabolism_interval

    def at_repeat(self):
        """Increase hunger, thirst and tiredness each tick."""
        if self.obj.is_dead:
            return
        for handler in self.obj.metabolism_handlers:
            handler.tick()
        self.interval = self.obj.metabolism_interval
