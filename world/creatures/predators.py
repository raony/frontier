"""Wolves and bears: they come where there is big game, watch, and may attack.

Now and then something catches the scent of a person out in the land (`come_prowling`),
the likelier the more big game the region feeds, at night, and with blood or raw meat
about. It keeps its distance at first (`Prowl`, a look every PROWL_MINUTES). How bold it is
depends on whom it sees: someone asleep, bleeding or lame tempts it, while weapons, company,
a dog and above all a fire keep it off. Meat left lying away from people buys it off.
Bold enough, it comes closer, and then attacks round after round, until its prey gets away,
it has had enough (`courage`), or it is dead.

Whoever is attacked and awake fights back by instinct; `Fight`, `RunAway` and `scare_off`
are what they can choose to do.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from evennia import AttributeProperty, create_object, search_object

from world.actions import Action, ActionFailed
from world.actions.seek import practise, skill_value
from world.climate.seasons import season
from world.geography import proximity
from world.geography.lattice import region_of
from world.living import foods, waking
from world.living.metabolism import is_night
from world.living.selfcare import carried
from world.toolcare import use_tool
from world.utils import Possessive, narrate

from . import wildlife
from .base import Creature
from .behavior import AnimalBehaviourMixin

CATEGORY = "predator"
SKILL = "fighting"
SCENT_CHANCE = 0.0006
PROWL_MINUTES = 3
ROUND_SECONDS = 60
MOST_ROUNDS = 12
LEAVES = 0.3
KEPT_OFF_LEAVES = 0.4
BREAKS_OFF_AT_FIRE = 0.5
TAKES_BAIT = 0.5
HIT = 0.4
HIT_PER_SKILL = 0.12
BARE_HANDS = 0.15
STRIKE_WEARS = 15
SPEAR_KEEPS_OFF = 0.7
SCARED = 0.3
GETS_AWAY = 0.35
RUN_EXERTION = 2.0


@dataclass(frozen=True)
class Nature:
    """`pack` how many come, `bold` how ready to attack, `strikes` the chance to land a bite
    and `bites` how bad it is; `tough` the wounds it takes to kill it."""

    pack: tuple[int, int]
    bold: float
    strikes: float
    bites: tuple[float, float]
    tough: float
    winter: bool = True


class Predator(AnimalBehaviourMixin, Creature):
    """A wild animal that may take people for prey. The leader of a pack does the prowling
    and the rest go along with it."""

    body_plan = "quadruped"
    wild = True
    wanders = True
    cooling = 5.0
    sheds_water = 0.6
    weak_stomach = 0.1
    nature = Nature((1, 1), 0.2, 0.3, (0.1, 0.3), 1.0)
    pack_ids = AttributeProperty(default=list, category=CATEGORY)
    courage = AttributeProperty(default=1.0, category=CATEGORY)

    @property
    def pack(self) -> list:
        """The leader's pack in its area, itself first."""
        rest = [obj for obj in self.location.contents if obj.id in self.pack_ids] if self.location else []
        return [self, *rest]

    def keep_watch(self) -> bool:
        return False

    def at_behaviour_tick(self) -> None:
        """Onlookers may notice it; with nothing left to do here it goes its way."""
        if self.is_dead or not self.location:
            return
        proximity.get_noticed(self)
        if not self.actions.busy and not self.follows_a_leader:
            self.leave()

    @property
    def follows_a_leader(self) -> bool:
        return any(self.id in getattr(obj, "pack_ids", ()) for obj in self.location.contents if obj != self)

    def leave(self) -> None:
        """The whole pack goes off, out of the world."""
        for member in self.pack:
            for viewer in proximity.watchers(member):
                if proximity.can_look(viewer) and proximity.can_see(viewer, member):
                    viewer.msg(f"The {member.key} slips away.")
        for member in self.pack:
            proximity.leave_spot(member)
            member.delete()

    def at_struck_at(self, hunter) -> None:
        """A hunter who missed it, or was noticed too close, has it to deal with."""
        if random.random() < 0.5:
            self.flee()
        else:
            self.actions.start(Prowl, prey_id=hunter.id, attacking=True)

    def take_hit(self, severity: float) -> bool:
        """Wounded in a fight. Returns True if that killed it."""
        self.injuries.hurt("cut", severity)
        self.courage = self.courage - severity * 1.2 / self.nature.tough
        return sum(wound["severity"] for wound in self.injuries.wounds) >= self.nature.tough


class Wolf(Predator):
    """Hunts in a pack, wary of fire and of people who stand their ground."""

    base_abilities = {"strength": 0.8, "endurance": 3.0, "agility": 1.8, "perception": 1.6}
    natural_insulation = 3.0
    elusiveness = 0.5
    default_weight = 40000
    need_rates = {"hunger": 70, "thirst": 60, "tiredness": 0.5}
    nature = Nature((2, 4), 0.12, 0.22, (0.08, 0.35), 1.0)


class Bear(Predator):
    """Alone and mostly not interested, but terrible when it is. Sleeps through the winter."""

    base_abilities = {"strength": 5.0, "endurance": 3.0, "agility": 1.2, "perception": 1.3}
    natural_insulation = 3.5
    elusiveness = 0.25
    default_weight = 180000
    need_rates = {"hunger": 250, "thirst": 200, "tiredness": 0.5}
    nature = Nature((1, 1), 0.15, 0.4, (0.2, 0.7), 2.5, winter=False)


PREDATORS = {"wolf": Wolf, "bear": Bear}


def is_prey(obj) -> bool:
    return bool(getattr(obj, "frightens_wildlife", False)) and not getattr(obj, "is_dead", True)


def predators_in(location) -> list:
    return [obj for obj in location.contents if isinstance(obj, Predator) and not obj.is_dead]


def fire_by(prey) -> bool:
    from world.living.cooking import fire_by

    return fire_by(prey) is not None


def smells_of_meat(prey) -> bool:
    """Raw meat, a carcass or fresh blood on or about someone."""
    from typeclasses.tools import Carcass

    if prey.injuries.is_bleeding:
        return True
    return any(is_meat(obj) or isinstance(obj, Carcass) for obj in (*carried(prey), *prey.location.contents))


def is_meat(obj) -> bool:
    food = getattr(obj, "food", None)
    return hasattr(food, "kind") and food.kind.meat and food.state == foods.RAW and food.calories > 0


def scent_chance(person) -> float:
    """The chance that something comes after `person` in half an hour out in the land."""
    _small, big = wildlife.region_game(region_of(person.location.cell))
    chance = SCENT_CHANCE * big
    if is_night():
        chance *= 2
    if smells_of_meat(person):
        chance *= 2
    return chance * 0.3 if fire_by(person) else chance


def come_prowling(person):
    """Something may catch `person`'s scent. Returns the leader of what comes, if anything."""
    location = person.location
    biome = getattr(location, "biome", None)
    if getattr(location, "cell", None) is None or biome is None or not proximity.uses_spots(location):
        return None
    if not is_prey(person) or predators_in(location):
        return None
    kinds = [kind for kind in biome.predators if PREDATORS[kind].nature.winter or season() != "winter"]
    if not kinds or random.random() >= scent_chance(person):
        return None
    return bring(location, random.choice(kinds), person)


def bring(location, kind: str, prey, count: int | None = None) -> Predator:
    """A pack of `kind` turns up in `location` and starts prowling about `prey`."""
    typeclass = PREDATORS[kind]
    pack = [
        create_object(typeclass, key=kind, location=None) for _ in range(count or random.randint(*typeclass.nature.pack))
    ]
    leader = pack[0]
    leader.pack_ids = [member.id for member in pack[1:]]
    for member in pack:
        member.move_to(location, quiet=True, move_type="unaware")
        proximity.get_noticed(member)
    warn_of(leader, prey)
    leader.actions.start(Prowl, prey_id=prey.id)
    return leader


def dogs_of(person) -> list:
    """Dogs with their owner, awake and on their feet."""
    if person.location is None:
        return []
    return [
        obj
        for obj in person.location.contents
        if getattr(obj, "fetches", False) and getattr(obj, "owner_id", None) == person.id and obj.is_alert and not obj.is_asleep
    ]


def rouse(person, stimulus: float, why: str) -> None:
    """Noise or pain wakes a sleeper if it can get through."""
    if getattr(person, "is_asleep", False) and waking.can_wake(person, stimulus):
        person.wake()
        person.msg(why)


def warn_of(predator, prey) -> None:
    """A dog scents it before anyone sees it, and wakes its owner."""
    for dog in dogs_of(prey):
        rouse(prey, waking.SHAKEN, "Your dog's growling wakes you.")
        dog.location.msg_contents("$You() $conj(growl), hackles up, staring into the distance.", from_obj=dog)
        proximity.catch_sight_of(prey, predator)
        return


def boldness(leader, prey) -> float:
    """The chance, each time it looks, that a prowler comes on."""
    bold = leader.nature.bold + 0.06 * (len(leader.pack) - 1)
    if prey.is_unconscious or getattr(prey, "is_asleep", False):
        bold += 0.3
    if prey.injuries.is_bleeding:
        bold += 0.2
    if prey.health.factor("slowness") > 1.2 or prey.body.gait != "walk":
        bold += 0.15
    if smells_of_meat(prey):
        bold += 0.1
    if fighting_power(prey) > 0.5:
        bold -= 0.08
    company = [obj for obj in prey.location.contents if obj != prey and is_prey(obj) and proximity.together(prey, obj)]
    bold -= 0.1 * (len(company) + len(dogs_of(prey)))
    return max(0.02, min(0.9, bold * leader.courage))


def weapon_of(creature):
    held = getattr(creature, "held_items", None)
    sound = [item for item in (held.at_hand if held else []) if not getattr(item, "broken", False)]
    return max(sound, key=lambda item: getattr(item, "fighting_power", 0.0), default=None)


def fighting_power(creature) -> float:
    return max(BARE_HANDS, getattr(weapon_of(creature), "fighting_power", 0.0))


class Prowl(Action):
    """What the leader of a pack does about someone: watch, come closer, attack, leave."""

    noun = "prowling"
    strenuous = False
    concealment = 0.6
    prey_id = AttributeProperty(default=None)
    closing = AttributeProperty(default=False)
    attacking = AttributeProperty(default=False)
    rounds = AttributeProperty(default=0)

    def prey(self):
        found = search_object(f"#{self.prey_id}")
        if found and found[0].location == self.actor.location and is_prey(found[0]):
            return found[0]
        return next((obj for obj in self.actor.location.contents if is_prey(obj)), None)

    def show_progress(self) -> None:
        """Nobody watches a wolf's progress bar."""

    def needs_break(self) -> bool:
        return False

    def needs_sleep(self) -> bool:
        return False

    def at_begin(self) -> float:
        return ROUND_SECONDS if self.attacking else PROWL_MINUTES * 60

    def at_step(self) -> float | None:
        prey = self.prey()
        if prey is None:
            return self.go()
        return self.attack(prey) if self.attacking else self.watch(prey)

    def go(self) -> None:
        self.actor.leave()
        return None

    def tell(self, prey, text: str) -> None:
        """What the prey, if it can see at all, makes out."""
        if proximity.can_look(prey) and not prey.is_unconscious:
            for member in self.actor.pack:
                proximity.catch_sight_of(prey, member)
            prey.msg(text)

    def watch(self, prey) -> float | None:
        actor = self.actor
        name = actor.key if len(actor.pack) == 1 else f"{actor.key} pack"
        if fire_by(prey):
            self.closing = False
            if random.random() < KEPT_OFF_LEAVES:
                return self.go()
            if not prey.is_unconscious and not getattr(prey, "is_asleep", False):
                prey.msg("Eyes gleam just beyond the light of the fire.")
            return PROWL_MINUTES * 60
        if self.take_bait(prey):
            return self.go()
        if self.closing:
            self.attacking = True
            return self.attack(prey)
        if random.random() < boldness(actor, prey):
            self.closing = True
            rouse(prey, waking.DISCOMFORT, "A growl close by wakes you.")
            self.tell(prey, f"The {name} comes closer, heads low." if len(actor.pack) > 1 else f"The {name} comes closer, eyes on you.")
            return PROWL_MINUTES * 60
        if random.random() < LEAVES:
            return self.go()
        return PROWL_MINUTES * 60

    def take_bait(self, prey) -> bool:
        """Meat lying away from people is easier than a fight."""
        actor = self.actor
        bait = next((obj for obj in actor.location.contents if is_meat(obj) and not proximity.together(obj, prey)), None)
        if bait is None or random.random() >= TAKES_BAIT:
            return False
        self.tell(prey, f"The {actor.key} snatches up the {bait.key} and makes off with it.")
        bait.delete()
        return True

    def attack(self, prey) -> float | None:
        actor = self.actor
        self.rounds += 1
        if fire_by(prey) and random.random() < BREAKS_OFF_AT_FIRE:
            self.tell(prey, f"The {actor.key} shies away from the fire.")
            return self.go()
        for member in actor.pack:
            if not proximity.together(member, prey):
                proximity.approach(member, prey)
        if self.rounds == 1:
            self.tell(prey, f"The {actor.key} attacks!")
            if not isinstance(prey.actions.current, (Fight, RunAway)):
                prey.actions.interrupt(narrate=False)
        for member in actor.pack:
            if not prey.is_dead:
                bite(member, prey)
        for dog in dogs_of(prey):
            strike(dog, actor, 0.35, 1.0)
            if actor.pk is None:
                return None
        if prey.is_dead or self.rounds >= MOST_ROUNDS or random.random() > actor.courage:
            return self.go()
        fight_back(prey, actor)
        return ROUND_SECONDS


def bite(predator, prey) -> None:
    """One lunge at `prey`: harder to dodge asleep, easier with a spear to keep it off."""
    nature = predator.nature
    helpless = prey.is_unconscious or getattr(prey, "is_asleep", False)
    chance = 0.95 if helpless else nature.strikes / max(0.4, getattr(prey, "agility", 1.0))
    if not helpless and isinstance(prey.actions.current, Fight) and fighting_power(prey) >= 1:
        chance *= SPEAR_KEEPS_OFF
    if random.random() >= chance:
        return
    part = prey.injuries.random_part()
    prey.location.msg_contents(
        f"$You() $conj(sink) its teeth into $obj(whose) {part}!",
        from_obj=predator,
        mapping={"whose": Possessive(prey, named=True)},
        exclude=(prey,),
    )
    if not prey.is_unconscious:
        rouse(prey, waking.PAIN, "Pain tears you out of your sleep.")
        prey.msg(f"The {predator.key} bites your {part}!")
    prey.injuries.hurt("bite", random.uniform(*nature.bites), part)


def strike(attacker, target, power: float, skilled: float) -> bool:
    """`attacker` hits `target` or not. Returns True if it hit."""
    chance = min(0.9, HIT * skilled * getattr(attacker, "agility", 1.0))
    if random.random() >= chance:
        return False
    severity = random.uniform(0.2, 0.7) * power * getattr(attacker, "strength", 1.0) ** 0.5
    name = target.key
    narrate(attacker, f"$You() $conj(hit) the {name}.")
    if target.take_hit(min(1.0, severity)):
        fell(attacker, target)
    return True


def fell(attacker, target) -> None:
    """A predator dies; the rest of its pack takes flight."""
    from .hunting import make_carcass

    narrate(attacker, f"$You() $conj(kill) the {target.key}.")
    leader = next((obj for obj in predators_in(target.location) if target.id in obj.pack_ids), target)
    rest = [member for member in leader.pack if member != target]
    target.actions.interrupt(narrate=False)
    carcass = make_carcass(target)
    proximity.approach(attacker, carcass)
    for member in rest:
        member.actions.interrupt(narrate=False)
        member.pack_ids = []
        member.leave()


def fight_back(prey, attacker) -> None:
    """Whoever is attacked defends themselves without being told to."""
    if prey.is_dead or prey.is_unconscious or getattr(prey, "is_asleep", False) or prey.actions.busy:
        return
    try:
        prey.actions.start(Fight, foe_id=attacker.id)
    except ActionFailed:
        return
    narrate(prey, "$You() $conj(fight) back!")


class Fight(Action):
    """Trade blows with a predator, a round a minute, until it is dead or gone. While it
    keeps its distance, someone with a bow or a sling shoots."""

    noun = "fighting"
    exertion = 2.0
    foe_id = AttributeProperty(default=None)

    def needs_break(self) -> bool:
        return False

    def needs_sleep(self) -> bool:
        return False

    def foe(self):
        """Whom to hit next: the one chosen, else any that has come close."""
        actor = self.actor
        near = [obj for obj in predators_in(actor.location) if proximity.together(actor, obj)]
        return next((obj for obj in near if obj.id == self.foe_id), near[0] if near else None)

    def at_begin(self) -> float:
        if not predators_in(self.actor.location):
            raise ActionFailed("There is nothing to fight here.")
        return ROUND_SECONDS

    def at_step(self) -> float | None:
        actor, foe = self.actor, self.foe()
        practise(actor, SKILL, 10)
        if foe is not None:
            weapon = weapon_of(actor)
            power = fighting_power(actor) * getattr(weapon, "force", 1.0)
            hit = strike(actor, foe, power, 1 + HIT_PER_SKILL * skill_value(actor, SKILL) / HIT)
            if not hit:
                actor.msg(f"You strike at the {foe.key} and miss.")
            use_tool(actor, weapon, STRIKE_WEARS)
        else:
            self.shoot_from_afar()
        return ROUND_SECONDS if predators_in(actor.location) else None

    def shoot_from_afar(self) -> None:
        from .hunting import ranged_weapon, shoot

        actor = self.actor
        weapon = ranged_weapon(actor)
        seen = [obj for obj in predators_in(actor.location) if proximity.can_see(actor, obj)]
        if weapon is None or not seen or not proximity.can_look(actor):
            return
        shoot(actor, weapon, next((obj for obj in seen if obj.id == self.foe_id), seen[0]))


class RunAway(Action):
    """Run for it through the nearest way out. A wolf is faster than a person."""

    noun = "running away"
    exertion = RUN_EXERTION

    def ways_out(self) -> list:
        return [way for way in self.actor.location.exits if way.access(self.actor, "traverse")]

    def needs_break(self) -> bool:
        return False

    def at_begin(self) -> float:
        actor = self.actor
        if not predators_in(actor.location):
            raise ActionFailed("There is nothing here to run from.")
        if not self.ways_out():
            raise ActionFailed("There is nowhere to run.")
        if actor.body.gait == "immobile":
            raise ActionFailed("You can't move.")
        return ROUND_SECONDS

    def at_step(self) -> float | None:
        actor = self.actor
        hunters = predators_in(actor.location)
        if not hunters:
            return None
        chasing = any(isinstance(obj.actions.current, Prowl) and obj.actions.current.attacking for obj in hunters)
        slowed = actor.health.factor("slowness")
        if chasing and random.random() >= GETS_AWAY * getattr(actor, "agility", 1.0) / slowed:
            actor.msg(f"The {hunters[0].key} keeps up with you.")
            return ROUND_SECONDS
        proximity.step_away(actor)
        way = random.choice(self.ways_out())
        self.traverse(way, way.destination)
        actor.msg("You run until you can run no more.")
        return None


def scare_off(person) -> list:
    """Shout and make yourself big. Returns the predators that think better of it."""
    leaders = [obj for obj in predators_in(person.location) if isinstance(obj.actions.current, Prowl)]
    gone = []
    for leader in leaders:
        chance = SCARED + 0.05 * skill_value(person, SKILL) + 0.1 * len(dogs_of(person))
        chance += 0.15 if fighting_power(person) >= 0.5 else 0
        chance *= 0.4 if leader.actions.current.attacking else 1.0
        if random.random() < min(0.8, chance / max(0.3, leader.courage)):
            gone.append(leader)
    for leader in gone:
        leader.actions.interrupt(narrate=False)
        leader.leave()
    return gone

