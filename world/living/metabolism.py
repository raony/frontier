from django.conf import settings
from evennia import TICKER_HANDLER, AttributeProperty
from evennia.utils.utils import lazy_property

from world import gameclock
from world.actions.seek import skill_value
from world.climate.shelter import sleep_quality
from world.health.accidents import feel_the_frost
from world.health.illness import feel_the_cold
from world.living import waking
from world.living import conditions  # noqa: F401  (registers the needs' conditions)
from world.utils import null_func

TICK_GAME_MINUTES = 10
TICKER_ID = "metabolism"
NIGHT_FROM = 20
NIGHT_UNTIL = 6
STARVATION_KCAL_PER_KG = 1500
STARVATION_STAGES_PER_KG = (50, 250, 650, 1100)
PERSON_KG = 60
LETHAL_WATER_SHARE = 0.15
THIRST_SHARES = (0.01, 0.03, 0.06)
DEHYDRATION_SHARES = (0.02, 0.05, 0.10, 0.13)
EARLY_SHARE = 0.5


def is_night() -> bool:
    hour = gameclock.now().hour
    return hour >= NIGHT_FROM or hour < NIGHT_UNTIL


class MetabolismHandler:
    """One need, from 0 up to `maximum`, in the units its subclass says.

    `thresholds` are where the felt level goes up a band (labels and messages);
    `condition_at` are where the need's condition (`condition`) goes up a stage.
    At the maximum `at_limit` runs: death unless a subclass says otherwise.
    Creatures tune how fast a need grows with a `need_rates` mapping.
    """

    messages: tuple[str, ...] = ()
    labels: tuple[str, ...] = ()
    thresholds: tuple[float, ...] = (7, 30, 60)
    default_rate = 1.0
    lethal = True
    condition: str | None = None
    condition_at: tuple[float, ...] = ()

    def __init__(self, obj, attribute):
        self.obj = obj
        self.attribute = attribute
        self.db_attribute = f"db_{attribute}"
        self.increase_modifier = getattr(obj, "need_rates", {}).get(attribute, self.default_rate)

    @property
    def maximum(self) -> float:
        return 100

    @property
    def body_mass(self) -> float:
        """Kilograms of body, from the kind of creature."""
        return getattr(self.obj, "default_weight", 60000) / 1000

    @property
    def value(self):
        return self.obj.attributes.get(self.db_attribute, default=0.0, category="metabolism")

    @value.setter
    def value(self, value):
        before_level = self.level
        value = max(0, min(self.maximum, value))
        if value != self.value:
            self.obj.attributes.add(self.db_attribute, value, category="metabolism")
        self.after_change(before_level)

    def after_change(self, before_level: int) -> None:
        if self.level > before_level:
            self.notify()
        self.update_condition()
        if self.value >= self.maximum:
            self.at_limit()

    @property
    def felt(self) -> float:
        """How strongly the need is felt; by default, how far it has gone."""
        return self.value or 0

    @property
    def level(self):
        felt = self.felt
        return sum(1 for threshold in self.thresholds if felt >= threshold)

    @property
    def share(self) -> float:
        """How far the need has gone towards its maximum, 0 to 1."""
        return (self.value or 0) / self.maximum

    def increase(self, amount=None):
        self.value += amount if amount else self.increase_modifier

    def decrease(self, amount):
        self.value -= amount

    def at_limit(self):
        """The need reached its maximum."""
        self.obj.die()

    def tick(self, hours=1.0):
        self.increase(self.increase_modifier * hours)

    def reset(self):
        if self.value > 0:
            self.obj.attributes.add(self.db_attribute, 0.0, category="metabolism")
        self.update_condition()

    def notify(self):
        if 0 < self.level < len(self.messages) and not getattr(self.obj, "is_asleep", False):
            self.obj.msg(self.messages[self.level])

    def status(self):
        if 0 < self.level < len(self.labels):
            return self.labels[self.level]
        return None

    @property
    def label(self) -> str:
        return self.labels[min(self.level, len(self.labels) - 1)] if self.labels else ""

    def update_condition(self) -> None:
        health = getattr(self.obj, "health", None)
        if not self.condition or health is None:
            return
        reached = sum(1 for threshold in self.condition_at if self.value >= threshold)
        health.set_stage(self.condition, reached - 1 if reached else None)


class MetabolicNeed(MetabolismHandler):
    """A need that a faster metabolism burns through faster, and work faster still:
    `active_per_kg` more an hour for each kilogram of body walking over open plains, and
    in proportion to the exertion of whatever it is doing."""

    active_per_kg = 0.0

    def tick(self, hours=1.0):
        rate = self.increase_modifier * self.obj.metabolism
        rate += self.active_per_kg * self.body_mass * self.obj.exertion
        self.increase(rate * hours)


class IntakeNeed(MetabolicNeed):
    """A need met by swallowing something, in two layers.

    The body's deficit is the need's value. What is swallowed waits in the gut
    (up to `capacity`) and is absorbed at `absorb_per_hour`, making up the deficit
    little by little. The label is only the feeling: `sated_by` in the gut stills
    it however short the body is, and it comes back as the gut empties. How far the
    body has gone shows in the condition the need drives, not in the label.
    """

    capacity = 1000.0
    absorb_per_hour = 500.0
    sated_by = 500.0
    early_sign = ""

    @property
    def sign(self) -> str:
        """What someone who knows the body (`healing`) notices before the need is felt."""
        if self.level or self.felt < EARLY_SHARE * self.thresholds[0]:
            return ""
        return self.early_sign if skill_value(self.obj, "healing") >= 1 else ""

    def __init__(self, obj, attribute):
        super().__init__(obj, attribute)
        size = self.body_mass / PERSON_KG
        self.capacity = type(self).capacity * size
        self.absorb_per_hour = type(self).absorb_per_hour * size
        self.sated_by = type(self).sated_by * size

    @property
    def db_gut(self) -> str:
        return f"{self.db_attribute}_gut"

    @property
    def gut(self) -> float:
        return self.obj.attributes.get(self.db_gut, default=0.0, category="metabolism")

    @gut.setter
    def gut(self, amount: float) -> None:
        self.obj.attributes.add(self.db_gut, max(0.0, min(self.capacity, amount)), category="metabolism")

    @property
    def room(self) -> float:
        return max(0.0, self.capacity - self.gut)

    @property
    def wanted(self) -> float:
        """What would make up the whole deficit, beyond what already waits in the gut."""
        return max(0.0, (self.value or 0) - self.gut)

    @property
    def felt(self) -> float:
        return self.wanted * max(0.0, 1.0 - self.gut / self.sated_by)

    def take_in(self, amount: float) -> float:
        """Swallow `amount`; return how much fitted in the gut."""
        taken = min(amount, self.room)
        if taken > 0:
            self.gut = self.gut + taken
        return taken

    def digest(self, hours: float) -> None:
        absorbed = min(self.gut, self.absorb_per_hour * hours)
        if absorbed <= 0:
            return
        self.gut = self.gut - absorbed
        self.decrease(absorbed)

    def tick(self, hours=1.0):
        self.digest(hours)
        super().tick(hours)

    def reset(self):
        if self.gut:
            self.gut = 0.0
        super().reset()


class HungerManager(IntakeNeed):
    """Kilocalories the body is short of: ~2000 a day at rest, far more at work.

    Food fills the stomach and is digested over hours; starving sets in as the
    deficit grows (weak after a day or so, gaunt after a week) and kills when the
    body's reserves (STARVATION_KCAL_PER_KG) are gone.
    """

    default_rate = 85
    active_per_kg = 4.5
    capacity = 2500
    absorb_per_hour = 500
    sated_by = 1000
    thresholds = (300, 1500, 4000)
    messages = ("", "You feel hungry.", "Your stomach growls; you are very hungry.", "You are starving.")
    labels = ("sated", "hungry", "very hungry", "starving")
    condition = "starvation"
    early_sign = "your stomach is getting light"

    def __init__(self, obj):
        super().__init__(obj, "hunger")
        self.thresholds = tuple(kcal * self.body_mass / PERSON_KG for kcal in type(self).thresholds)

    @property
    def maximum(self) -> float:
        return STARVATION_KCAL_PER_KG * self.body_mass

    @property
    def condition_at(self) -> tuple[float, ...]:
        return tuple(per_kg * self.body_mass for per_kg in STARVATION_STAGES_PER_KG)


class ThirstManager(IntakeNeed):
    """Grams of water the body is short of: ~2 litres a day at rest, a little more for
    the breath of hard work; sweat comes on top (`world.temperature.thermal`).

    Thirst is felt past ~1% of body weight; dehydration weakens from 2%, knocks out
    at 13% and kills at LETHAL_WATER_SHARE. The gut takes in under a litre an hour.
    """

    default_rate = 80
    active_per_kg = 1
    capacity = 1200
    absorb_per_hour = 800
    sated_by = 600
    messages = ("", "You feel thirsty.", "Your mouth is dry and sticky; you need water.", "You are desperate for water.")
    labels = ("quenched", "thirsty", "very thirsty", "desperately thirsty")
    condition = "dehydration"
    early_sign = "your lips are a little dry"

    def __init__(self, obj):
        super().__init__(obj, "thirst")

    @property
    def maximum(self) -> float:
        return LETHAL_WATER_SHARE * self.body_mass * 1000

    @property
    def thresholds(self) -> tuple[float, ...]:
        return tuple(share * self.body_mass * 1000 for share in THIRST_SHARES)

    @property
    def condition_at(self) -> tuple[float, ...]:
        return tuple(share * self.body_mass * 1000 for share in DEHYDRATION_SHARES)


class TirednessManager(MetabolismHandler):
    """The strain of effort: builds with walking and work, eases with a pause.

    Standing still recovers slowly, resting (or sleeping) much faster. At the
    maximum the creature does not die: it collapses unconscious and stays out
    until it has recovered to WAKE_BELOW.
    """

    thresholds = (10, 25, 45, 70, 90)
    messages = (
        "",
        "You feel a bit tired.",
        "You feel tired.",
        "You feel very tired.",
        "You are exhausted.",
        "You're about to collapse.",
    )
    labels = ("fresh", "a bit tired", "tired", "very tired", "exhausted", "about to collapse")
    lethal = False
    condition = "exhaustion"
    condition_at = (45, 70)
    idle_recovery = 3.0
    rest_recovery = 8.0
    WAKE_BELOW = 50

    def __init__(self, obj):
        super().__init__(obj, "tiredness")

    def at_limit(self):
        self.obj.collapse_from_exhaustion()

    def tick(self, hours=1.0):
        effort = getattr(self.obj, "idle_effort", 0.0)
        if self.obj.is_resting:
            self.decrease((self.rest_recovery + self.value / 5) * hours)
            if self.obj.tags.has("unconscious", category="living_state") and self.value < self.WAKE_BELOW:
                self.obj.wake_up()
        elif self.obj.is_active:
            self.increase((1.0 + effort) * hours)
        else:
            self.value += (effort - self.idle_recovery) * hours


class SleepManager(MetabolismHandler):
    """Sleep owed, in hours of being awake: only sleeping pays it back.

    It grows an hour an hour awake, more on a day of hard work. Sleep is deep at
    night (NIGHT_SLEEP an hour) and shallow by day, worse on bare ground or in the rain, when you wake early (below
    LIGHT_SLEEP). Kept awake to the maximum, you fall asleep on the spot.
    """

    thresholds = (16, 24, 36, 48)
    messages = (
        "",
        "You feel drowsy.",
        "You feel sleepy; your eyelids are heavy.",
        "You are very sleepy; your thoughts keep drifting.",
        "You can barely keep your eyes open.",
    )
    labels = ("rested", "drowsy", "sleepy", "very sleepy", "barely awake")
    lethal = False
    condition = "sleep loss"
    condition_at = (24, 36, 48)
    awake_rate = 1.0
    active_rate = 0.5
    NIGHT_SLEEP = 2.5
    DAY_SLEEP = 2.0
    LIGHT_SLEEP = 8
    CAN_SLEEP_FROM = 6

    def __init__(self, obj):
        super().__init__(obj, "sleep")

    @property
    def maximum(self) -> float:
        return 72

    def at_limit(self):
        self.obj.fall_asleep(overcome=True)

    def tick(self, hours=1.0):
        if self.obj.is_asleep:
            night = is_night()
            self.decrease((self.NIGHT_SLEEP if night else self.DAY_SLEEP) * sleep_quality(self.obj) * hours)
            if self.value <= 0 or (not night and self.value < self.LIGHT_SLEEP):
                self.obj.wake()
            return
        rate = self.awake_rate + (self.active_rate if self.obj.is_active else 0.0)
        self.increase(rate * hours)


class MetabolismMixin:
    """Mixin for managing metabolism of a living object. `weak_stomach` multiplies the
    risk of getting sick from what it eats and drinks."""

    metabolism = AttributeProperty(default=1.0, category="metabolism")
    weak_stomach = 1.0

    @lazy_property
    def hunger(self):
        return HungerManager(self)

    @lazy_property
    def thirst(self):
        return ThirstManager(self)

    @lazy_property
    def tiredness(self):
        return TirednessManager(self)

    @lazy_property
    def sleep(self):
        return SleepManager(self)

    @property
    def metabolism_handlers(self):
        return [self.hunger, self.thirst, self.tiredness, self.sleep]

    @property
    def is_resting(self) -> bool:
        return self.tags.has("resting", category="living_state")

    @property
    def is_asleep(self) -> bool:
        return self.tags.has("asleep", category="living_state")

    def fall_asleep(self, overcome: bool = False) -> None:
        """Lie down and sleep; `overcome` when it is not a choice."""
        if self.is_asleep:
            return
        self.start_resting()
        self.tags.add("asleep", category="living_state")
        waking.note_discomforts(self)
        self.update_awareness()
        if not self.location:
            return
        if overcome:
            self.msg("You can't keep your eyes open any longer.")
            self.location.msg_contents("$You() $conj(fall) asleep where $pron(you) $conj(are).", from_obj=self)
        else:
            self.location.msg_contents("$You() $conj(lie) down and $conj(fall) asleep.", from_obj=self)

    def wake(self) -> None:
        """Wake up, still lying down."""
        if not self.is_asleep:
            return
        self.tags.remove("asleep", category="living_state")
        self.update_awareness()
        if self.location:
            self.location.msg_contents("$You() $conj(wake) up.", from_obj=self)
        health = getattr(self, "health", None)
        for ailment in health.labels() if health is not None and not self.is_dead else ():
            self.msg(ailment)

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

    @property
    def exertion(self) -> float:
        return 1.0 if self.is_active else 0.0

    def collapse_from_exhaustion(self):
        if self.is_unconscious:
            return
        self.tags.add("unconscious", category="living_state")
        self.start_resting()
        self.update_awareness()
        if self.location:
            self.location.msg_contents("$You() $conj(collapse) from exhaustion and $conj(fall) asleep.", from_obj=self)

    def wake_up(self):
        self.tags.remove("unconscious", category="living_state")
        self.update_awareness()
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
        illness = getattr(self, "illness", None)
        if illness is not None:
            feel_the_cold(self, hours)
            feel_the_frost(self, hours)
            illness.tick(hours)
            self.injuries.tick(hours)
        health = getattr(self, "health", None)
        if health is not None:
            health.tick(hours)
        self.attributes.add("moved_since_tick", False, category="metabolism")
        if self.is_dead or self.is_unconscious:
            return
        if self.is_asleep:
            waking.stir(self)
        self.get_up_in_time()

    def update_awareness(self) -> None:
        """Overridden by living beings that carry commands (LivingMixin)."""

    def lie_until(self, moment: float) -> None:
        """Get up by yourself at `moment` (absolute game seconds)."""
        self.attributes.add("lie_until", moment, category="metabolism")

    def get_up_in_time(self) -> None:
        """Get up when the time you meant to rest or sleep is over."""
        moment = self.attributes.get("lie_until", category="metabolism")
        if moment is None or gameclock.now_seconds() < moment or self.is_unconscious:
            return
        if self.is_asleep and not waking.can_wake(self):
            return
        self.stop_resting()
        if self.location:
            self.location.msg_contents("$You() $conj(stand) up.", from_obj=self)

    def stop_resting(self):
        self.attributes.remove("lie_until", category="metabolism")
        waking.forget_broken_sleep(self)
        self.wake()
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
        if any(handler.lethal and handler.value >= handler.maximum for handler in self.metabolism_handlers):
            self.die()

    def eat(self, food, calories):
        """Swallow `calories` kilocalories of `food` into the stomach."""
        self.hunger.take_in(calories)

    def drink(self, liquid):
        """Swallow all of `liquid` (grams of water) into the stomach."""
        grams = liquid.weight.value
        taint = getattr(liquid, "taint", 0.0) or 0.0
        liquid.delete()
        if hasattr(self, "illness"):
            self.illness.risk("stomach sickness", taint * grams / 1000 * self.weak_stomach)
        self.thirst.take_in(grams)
