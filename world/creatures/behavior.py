"""What animals do on their own."""

import random

from evennia import AttributeProperty
from evennia.scripts.scripts import DefaultScript
from evennia.utils import delay

from world.actions import ActionFailed, Walk
from world.creatures import upkeep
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
        self.obj.at_behaviour_tick()


class AnimalBehaviourMixin:
    """Bonds with whoever feeds it, follows its owner, wanders when left alone.

    `feeds_off_the_land` is how well it feeds itself outdoors (1.0 fills its stomach in
    `upkeep.FILL_IN_HOURS`); with `eats_found_food` it eats food lying by it."""

    follows_owner = False
    wanders = False
    fetches = False
    wild = False
    elusiveness = 0.1
    flee_verb = "bolt"
    feeds_off_the_land = 0.0
    eats_found_food = False
    stay_until = AttributeProperty(default=0, category="creature")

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

    def at_post_move(self, source_location, move_type="move", **kwargs):
        super().at_post_move(source_location, move_type=move_type, **kwargs)
        if self.wild and move_type != "unaware" and proximity.uses_spots(self.location):
            self.keep_watch()

    def start_metabolism(self, interval=None) -> None:
        """Wild animals live off the land they are found in: no hunger, thirst or chill."""
        if self.wild:
            return
        super().start_metabolism(interval)

    def metabolism_tick(self, hours: float) -> None:
        super().metabolism_tick(hours)
        upkeep.keep_up(self, hours)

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
        return proximity.notices(self, other, close=close)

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

    def at_struck_at(self, hunter) -> None:
        """A hunter missed it, or came too close unseen."""
        self.flee()

    def slip_out_of_sight(self, factor: float = 1.0) -> None:
        """Each onlooker who isn't right by it may lose sight of it: easily for small, wary
        animals and in cover, much more so when it runs (`factor`), less so for a keen eye."""
        location = self.location
        if location is None or not proximity.uses_spots(location):
            return
        for viewer in proximity.watchers(self):
            if proximity.together(viewer, self) or not proximity.can_see(viewer, self):
                continue
            perception = getattr(viewer, "perception", 1.0)
            chance = min(MAX_SLIP, self.elusiveness * proximity.cover(location) * factor / perception)
            if random.random() < chance:
                proximity.lose_sight_of(viewer, self)
                viewer.msg(f"You lose sight of {self.get_display_name(viewer, command_narration=True)}.")
        self.fade_if_unseen()

    def fade_if_unseen(self, excluding=None) -> bool:
        """A wild animal exists only while someone has it in sight. Returns True if gone."""
        from .wildlife import fade_if_unseen

        return fade_if_unseen(self, excluding=excluding)

    def at_behaviour_tick(self) -> None:
        """Every so often: onlookers may notice it, it looks about, it may wander."""
        if getattr(self, "is_dead", False) or not self.location:
            return
        proximity.get_noticed(self)
        if self.fade_if_unseen() or self.keep_watch():
            return
        if random.random() < WANDER_CHANCE:
            self.wander()

    def wander(self) -> bool:
        """Drift away from whoever it is by and maybe out of sight; once on its own, maybe
        wander off elsewhere (wild animals keep to their area and just slip away)."""
        if getattr(self, "is_dead", False) or self.is_minded or not self.location:
            return False
        if proximity.spot_of(self) is not None:
            proximity.step_away(self)
            self.location.msg_contents("$You() $conj(wander) off.", from_obj=self)
            self.slip_out_of_sight()
            return True
        if proximity.uses_spots(self.location) and (self.wild or random.random() < STAY_CHANCE):
            self.slip_out_of_sight()
            return True
        exits = [exit_obj for exit_obj in self.location.exits if exit_obj.access(self, "traverse")]
        if not exits:
            return False
        self.go_through(random.choice(exits))
        return True

    def go_through(self, exit_obj) -> None:
        """Cross an exit, taking the time it takes."""
        seconds = getattr(exit_obj, "travel_seconds", None)
        if seconds is None or not seconds(self):
            return exit_obj.at_traverse(self, exit_obj.destination)
        try:
            self.actions.start(Walk, exit_id=exit_obj.id)
        except ActionFailed:
            return
        self.location.msg_contents(f"$You() $conj(wander) off {exit_obj.key}.", from_obj=self)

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
        while food.food.calories > 0 and food.food.eat(self):
            pass
        food.delete()
        if self.owner_id is None:
            self.owner_id = giver.id
