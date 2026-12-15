"""What animals do on their own."""

import random

from evennia.scripts.scripts import DefaultScript
from evennia.utils import delay

from world.geography import proximity
from world.utils import DisplayNameWrapper, Possessive

WANDER_INTERVAL = 120
WANDER_CHANCE = 0.25
STAY_CHANCE = 0.75
MAX_SLIP = 0.95
FETCH_DELAY = 2


class WanderScript(DefaultScript):
    """Now and then, an animal nobody is minding wanders off through an exit."""

    def at_script_creation(self):
        self.key = "wander"
        self.persistent = True
        self.start_delay = True
        self.interval = WANDER_INTERVAL

    def at_repeat(self):
        if self.obj.keep_watch():
            return
        if random.random() < WANDER_CHANCE:
            self.obj.wander()


class AnimalBehaviourMixin:
    """Bonds with whoever feeds it, follows its owner, wanders when left alone."""

    follows_owner = False
    wanders = False
    fetches = False
    wild = False
    elusiveness = 0.1
    alertness = 0.0
    flee_verb = "bolt"

    @property
    def owner_id(self):
        return self.attributes.get("owner_id", category="creature")

    @owner_id.setter
    def owner_id(self, value):
        self.attributes.add("owner_id", value, category="creature")

    @property
    def is_minded(self) -> bool:
        """Led, ridden, or with its owner close by."""
        if self.leader or self.rider:
            return True
        return bool(
            self.location
            and any(obj.id == self.owner_id and proximity.together(self, obj) for obj in self.location.contents)
        )

    def at_object_creation(self):
        super().at_object_creation()
        if self.wanders:
            self.scripts.add(WanderScript)

    @property
    def is_alert(self) -> bool:
        return not (getattr(self, "is_dead", False) or getattr(self, "is_unconscious", False))

    def notices(self, other, close: bool = False) -> bool:
        """Whether this wild animal spots `other`, a person in the same area: easily when
        close by (or coming close), less so far off and in cover, hardly at all if they
        keep hidden (`concealment`)."""
        if not self.wild or not self.is_alert or not getattr(other, "frightens_wildlife", False):
            return False
        if other.location != self.location or self.location is None:
            return False
        near = close or proximity.together(self, other)
        distance = 1.0 if near else proximity.sight(self.location)
        chance = self.alertness * distance * getattr(other, "concealment", 1.0)
        return random.random() < chance

    def notices_close(self, other) -> bool:
        return self.notices(other, close=True)

    def keep_watch(self) -> bool:
        """A wild animal looks about; if it spots someone, it runs. Returns True if it fled."""
        if not self.wild or not self.location:
            return False
        for other in proximity.observers(self):
            if self.notices(other):
                self.flee()
                return True
        return False

    def flee(self) -> None:
        from .flee import Flee

        if isinstance(self.actions.current, Flee):
            return
        self.actions.start(Flee)

    def slip_out_of_sight(self, factor: float = 1.0) -> None:
        """Each onlooker who isn't right by it may lose sight of it: easily for small, wary
        animals and in cover, much more so when it runs (`factor`)."""
        location = self.location
        if location is None or not proximity.uses_spots(location):
            return
        chance = min(MAX_SLIP, self.elusiveness * proximity.cover(location) * factor)
        for viewer in proximity.observers(self):
            if proximity.together(viewer, self) or not proximity.can_see(viewer, self):
                continue
            if random.random() < chance:
                proximity.lose_sight_of(viewer, self)
                viewer.msg(f"You lose sight of {self.get_display_name(viewer, command_narration=True)}.")

    def wander(self) -> bool:
        """Drift away from whoever it is by and maybe out of sight; once on its own, maybe
        wander off elsewhere."""
        if getattr(self, "is_dead", False) or self.is_minded or not self.location:
            return False
        if proximity.spot_of(self) is not None:
            proximity.step_away(self)
            self.location.msg_contents("$You() $conj(wander) off.", from_obj=self)
            self.slip_out_of_sight()
            return True
        if proximity.uses_spots(self.location) and random.random() < STAY_CHANCE:
            self.slip_out_of_sight()
            return True
        exits = [exit_obj for exit_obj in self.location.exits if exit_obj.access(self, "traverse")]
        if not exits:
            return False
        exit_obj = random.choice(exits)
        exit_obj.at_traverse(self, exit_obj.destination)
        return True

    def at_thrown_nearby(self, item, thrower, exit_obj=None):
        """Someone threw `item` (through `exit_obj`, if any). Fetching animals chase it for their owner."""
        if not self.fetches or thrower.id != self.owner_id or getattr(self, "is_dead", False):
            return
        if self.held_items.available_slots == [] or self.leader:
            return
        delay(FETCH_DELAY, self.fetch, item, thrower, exit_obj)

    def fetch(self, item, thrower, exit_obj=None):
        if not item.pk or not self.location:
            return
        home = self.location
        if exit_obj:
            exit_obj.at_traverse(self, exit_obj.destination)
        if item.location != self.location:
            return
        try:
            slots = self.held_items.choose_slots(item)
        except Exception:
            return
        item.move_to(self, quiet=True, move_type="hold")
        self.held_items.add(item, slots)
        self.location.msg_contents(
            "$You() $conj(grab) $obj(item).", from_obj=self, mapping={"item": DisplayNameWrapper(item, command_narration=True)}
        )
        if self.location != home:
            back = next((obj for obj in self.location.exits if obj.destination == home), None)
            if back:
                back.at_traverse(self, home)
        if thrower.location == self.location:
            delay(FETCH_DELAY, self.drop_at_feet, item, thrower)

    def drop_at_feet(self, item, thrower):
        if item.location != self or thrower.location != self.location:
            return
        proximity.approach(self, thrower)
        item.move_to(self.location, quiet=True, move_type="drop")
        self.location.msg_contents(
            "$You() $conj(drop) $obj(item) at $obj(thrower) feet.",
            from_obj=self,
            mapping={"item": DisplayNameWrapper(item, command_narration=True), "thrower": Possessive(thrower, named=True)},
        )

    def at_fed(self, food, giver):
        """Called when someone gives this animal food: it eats and bonds."""
        delay(0, self._eat_from_hand, food, giver)

    def _eat_from_hand(self, food, giver):
        if not food.pk or food.location != self:
            return
        self.location.msg_contents(
            "$You() $conj(wolf) down the $obj(food).",
            from_obj=self,
            mapping={"food": DisplayNameWrapper(food, command_narration=True)},
        )
        while food.food.calories > 0:
            food.food.eat(self)
        food.delete()
        if self.owner_id is None:
            self.owner_id = giver.id
