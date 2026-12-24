"""The base for every living, embodied creature: people, dogs, horses."""

from evennia import AttributeProperty
from evennia.objects.objects import DefaultCharacter

from typeclasses.objects import ObjectParent
from world.actions import ActorMixin
from world.body import BodyMixin
from world.equipment import BurdenMixin, HolderMixin, WearerMixin
from world.geography import proximity
from world.geography.pace import pace_of
from world.health import HealthMixin, IllnessMixin, InjuryMixin
from world.living.abilities import AbilitiesMixin
from world.living.base import LivingMixin
from world.temperature import ThermalMixin
from world.utils import DisplayNameWrapper

HOLD_PER_STRENGTH = 10000
CARRY_PER_STRENGTH = 20000
RIDING_EFFORT = 0.2
RIDING_PACE = 0.75
GAIT_VERBS = {"walk": "walks", "limp": "limps", "crawl": "crawls"}


class Creature(
    ActorMixin,
    AbilitiesMixin,
    LivingMixin,
    HealthMixin,
    IllnessMixin,
    InjuryMixin,
    ThermalMixin,
    BodyMixin,
    ObjectParent,
    HolderMixin,
    WearerMixin,
    BurdenMixin,
    DefaultCharacter,
):
    """A living body that can hold, wear and carry things.

    Subclasses pick a `body_plan` and tune the class-level defaults: weight,
    `base_abilities` (strength sets what it can hold and carry, endurance how
    moving tires it), `grip`, `need_rates` (kcal and grams of water an hour at rest, tiredness) and body
    heat (`natural_insulation`, `cooling`).
    """

    possessive_pronoun = AttributeProperty(default="its")
    led_by_id = AttributeProperty(default=None, category="creature")
    ridden_by_id = AttributeProperty(default=None, category="creature")
    rideable = False
    grip = 1.0

    @property
    def holding_strength(self) -> float:
        """Grams one grasp can hold."""
        return HOLD_PER_STRENGTH * self.grip * self.health.factor("grip") * self.strength

    @property
    def carry_capacity(self) -> float:
        """Grams it can carry on its body before the load slows it down."""
        return CARRY_PER_STRENGTH * self.strength

    @property
    def rider(self):
        if self.ridden_by_id is None:
            return None
        rider = self.leader
        return rider if rider and rider.id == self.ridden_by_id else None

    @property
    def mount(self):
        """The creature this one is riding, if any."""
        return self.mount_in(self.location)

    def mount_in(self, location):
        if location is None:
            return None
        return next((obj for obj in location.contents if getattr(obj, "ridden_by_id", None) == self.id), None)

    def start_riding(self, mount) -> None:
        mount.led_by_id = self.id
        mount.ridden_by_id = self.id

    def stop_riding(self) -> None:
        mount = self.mount
        if mount:
            mount.led_by_id = None
            mount.ridden_by_id = None

    def movement_cost(self, base: float) -> float:
        if self.mount:
            return base * RIDING_EFFORT * pace_of(self).strain
        return super().movement_cost(base) * self.health.movement_factor / self.endurance * pace_of(self).strain

    def at_action_start(self, action) -> None:
        """Busy with something that takes time, it stops keeping an eye on what it threw."""
        proximity.stop_watching(self, keep=action.keeps_in_sight())

    def movement_time(self, minutes: float) -> float:
        """How long a crossing that takes `minutes` at a walk takes this creature: slower
        when limping or crawling, quicker on horseback."""
        mount = self.mount
        if mount:
            return mount.movement_time(minutes) * RIDING_PACE * pace_of(self).minutes
        return minutes * self.body.movement_factor * self.health.factor("slowness") * pace_of(self).minutes

    def at_pre_move(self, destination, move_type="move", **kwargs):
        if move_type == "traverse" and self.is_unconscious:
            self.msg("You are out cold.")
            return False
        if move_type == "traverse" and self.is_resting:
            self.stop_resting()
            if self.location:
                self.location.msg_contents("$You() $conj(stand) up.", from_obj=self)
        mount = self.mount
        if move_type == "traverse" and mount and mount.body.gait == "immobile":
            self.msg(f"{mount.get_display_name(self, command_narration=True)} can't move.")
            return False
        if move_type != "traverse" and mount:
            self.stop_riding()
        return super().at_pre_move(destination, move_type=move_type, **kwargs)

    def movement_verb(self, mount=None) -> str:
        if mount:
            return "rides"
        return GAIT_VERBS.get(self.body.gait, "walks")

    def announce_move_from(self, destination, msg=None, mapping=None, move_type="move", **kwargs):
        if move_type == "traverse" and self.ridden_by_id is not None:
            return
        if msg is None:
            verb = self.movement_verb(self.mount)
            msg = f"{{object}} {verb} away, heading for {{destination}}."
        self.announce_move(self.location, msg, self.location, destination, move_type)

    def announce_move_to(self, source_location, msg=None, mapping=None, move_type="move", **kwargs):
        if move_type == "traverse" and self.ridden_by_id is not None:
            return
        if msg is None:
            if source_location is None:
                msg = "{object} arrives."
            else:
                verb = self.movement_verb(self.mount_in(source_location))
                msg = f"{{object}} {verb} in from {{origin}}."
        self.announce_move(self.location, msg, source_location, self.location, move_type)

    def announce_move(self, location, msg, origin, destination, move_type):
        """Tell the others in `location`, naming everyone without state suffixes."""
        if not location:
            return

        def name(obj, capitalize=False):
            return DisplayNameWrapper(obj, capitalize=capitalize, command_narration=True) if obj else "nowhere"

        location.msg_contents(
            (msg, {"type": move_type}),
            exclude=(self,),
            from_obj=self,
            mapping={"object": name(self, capitalize=True), "origin": name(origin), "destination": name(destination)},
        )

    def reset_survival_stats(self):
        super().reset_survival_stats()
        self.health.clear()
        self.illness.reset()
        self.injuries.reset()
        self.thermal.reset()

    def die(self):
        self.stop_riding()
        rider = self.rider
        if rider:
            rider.stop_riding()
        super().die()

    @property
    def leader(self):
        """The creature leading this one, if it stands in the same place."""
        if self.led_by_id is None or not self.location:
            return None
        return next((obj for obj in self.location.contents if obj.id == self.led_by_id), None)

    def followers_in(self, location) -> list:
        """Creatures led by this one, and pets that follow it as their owner."""
        if location is None:
            return []
        return [
            obj
            for obj in location.contents
            if obj != self
            and (
                getattr(obj, "led_by_id", None) == self.id
                or (
                    getattr(obj, "follows_owner", False)
                    and getattr(obj, "owner_id", None) == self.id
                    and getattr(obj, "led_by_id", None) is None
                )
            )
        ]

    def get_display_states(self, looker, **kwargs) -> list[str]:
        states = super().get_display_states(looker, **kwargs)
        rider = self.rider
        mount = self.mount
        leader = self.leader
        if rider:
            states.append("ridden by you" if rider == looker else f"ridden by {rider.get_display_name(looker, command_narration=True)}")
        elif mount:
            states.append(f"riding {mount.get_display_name(looker, command_narration=True)}")
        if leader and not rider:
            states.append("led by you" if leader == looker else f"led by {leader.get_display_name(looker, command_narration=True)}")
        return states

    def at_post_move(self, source_location, move_type="move", **kwargs):
        """Whatever this creature leads follows it through the same exit."""
        super().at_post_move(source_location, move_type=move_type, **kwargs)
        exit_obj = kwargs.get("exit_obj")
        if move_type != "traverse" or not exit_obj:
            return
        for follower in self.followers_in(source_location):
            exit_obj.at_traverse(follower, exit_obj.destination)
