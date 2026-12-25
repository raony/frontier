"""Hunting: finding game, stalking it and bringing it down, then butchering it.

A round of a hunt is a look for tracks and signs (SEEK_MINUTES); with luck, skill and
game in the region it ends with an animal in sight, and the hunter creeps up on it
(STALK_MINUTES). It may notice them and bolt; if not, they strike with the best weapon
in hand. Every kill thins the game of the region, which grows back over weeks
(`wildlife.take_game`).
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from evennia import AttributeProperty, create_object, search_object

from world.actions import Action, ActionFailed, RoundFailed
from world.actions.seek import Seek, practise, skill_value
from world.geography import proximity
from world.geography.approach import Approach
from world.geography.lattice import region_of
from world.health.accidents import may_slip
from world.toolcare import hone_first, use_tool
from world.utils import narrate

from . import wildlife

SKILL = "hunting"
SEEK_MINUTES = 20
STALK_MINUTES = 9
SMALL_CHANCE = 0.12
BIG_CHANCE = 0.05
HIT_CHANCE = 0.15
HIT_PER_SKILL = 0.15
STALKING_CONCEALMENT = 0.6
CONCEALED_PER_SKILL = 0.2
MEAT_KCAL_PER_GRAM = 1.2
SHOT_IS_LOST = 0.35
FROM_AFAR = 0.5
SHOT_FROM_AFAR = 0.8
SHOOT_SECONDS = 60
STRIKE_WEARS = 15


@dataclass(frozen=True)
class Game:
    """What an animal is worth: how hard it is to hit and what butchering it gives."""

    size: str
    meat: str
    pieces: int
    piece_grams: int
    hide: str
    hide_grams: int
    minutes: int
    target: float
    hide_units: int = 1


GAME = {
    "hare": Game(wildlife.SMALL, "raw hare meat", 3, 500, "hare skin", 200, 15, 0.8),
    "deer": Game(wildlife.BIG, "raw venison", 14, 2000, "deer hide", 4000, 90, 1.0, 5),
    "wolf": Game(wildlife.BIG, "raw wolf meat", 6, 2000, "wolf pelt", 3000, 60, 0.6, 3),
    "bear": Game(wildlife.BIG, "raw bear meat", 30, 2000, "bear hide", 12000, 150, 0.35, 10),
}


def stalking_concealment(creature) -> float:
    """How visible someone creeping along is next to someone just walking."""
    return STALKING_CONCEALMENT * (1 - CONCEALED_PER_SKILL * skill_value(creature, SKILL))


def weapon_in_hand(creature):
    held = getattr(creature, "held_items", None)
    armed = [item for item in (held.at_hand if held else []) if hasattr(item, "is_ready") and item.is_ready(creature)]
    return max(armed, key=lambda item: (item.fells_big_game, item.hunting_power * item.force), default=None)


def ranged_weapon(creature):
    """The bow or sling in hand, if there is something to shoot with it."""
    held = getattr(creature, "held_items", None)
    ready = [item for item in (held.at_hand if held else []) if getattr(item, "ammunition", None) and item.is_ready(creature)]
    return max(ready, key=lambda item: item.hunting_power, default=None)


def out_of_shots(creature) -> str:
    """What to tell someone who holds a bow or a sling and has nothing to shoot with it."""
    held = getattr(creature, "held_items", None)
    empty = next((item for item in (held.all if held else []) if getattr(item, "ammunition", None)), None)
    return f"You have no {empty.shots} for your {empty.key}." if empty and not empty.is_ready(creature) else ""


def hit_chance(hunter, weapon, game: Game) -> float:
    skill = HIT_CHANCE + HIT_PER_SKILL * skill_value(hunter, SKILL)
    return min(0.95, skill * weapon.hunting_power * weapon.force * game.target * getattr(hunter, "agility", 1.0))


class Stalk(Approach):
    """Come up to an animal without being noticed: slower than walking up to it."""

    noun = "stalking"
    minutes = STALK_MINUTES
    exertion = 0.4

    @property
    def concealment(self) -> float:
        return stalking_concealment(self.actor)

    def progress_label(self) -> str:
        return "Stalking"

    def at_step(self) -> None:
        practise(self.actor, SKILL, self.minutes)
        return super().at_step()


class Hunt(Seek):
    """Look for game, stalk it, strike. Given a `quarry_id` it starts from the stalk."""

    noun = "hunting"
    minutes = SEEK_MINUTES
    effort = 1.0
    exertion = 0.6
    skill = SKILL
    nothing_found = "You find no game this time."
    quarry_id = AttributeProperty(default=None)
    carried_off = AttributeProperty(default=True)

    @property
    def concealment(self) -> float:
        return stalking_concealment(self.actor)

    @property
    def quarry(self):
        found = search_object(f"#{self.quarry_id}") if self.quarry_id else []
        return found[0] if found else None

    def keeps_in_sight(self) -> tuple:
        return (self.quarry_id,)

    def progress_label(self) -> str:
        return "Stalking" if self.quarry_id else "Hunting"

    def wants_more(self) -> bool:
        """A kill too big to carry off ends the hunt: there is butchering to do."""
        return self.carried_off

    def ensure_possible(self) -> None:
        actor = self.actor
        location = actor.location
        if getattr(location, "cell", None) is None or not proximity.uses_spots(location):
            raise ActionFailed("There is no game to hunt here.")
        if not proximity.can_look(actor):
            raise ActionFailed("It's too dark to hunt.")
        if weapon_in_hand(actor) is None:
            raise ActionFailed(
                out_of_shots(actor) or "You need something to hunt with in hand: a spear, or a stone for small game."
            )

    def at_begin(self) -> float:
        self.ensure_possible()
        return (STALK_MINUTES if self.quarry_id else SEEK_MINUTES) * 60

    def at_step(self) -> float | None:
        return self.strike() if self.quarry_id else super().at_step()

    def candidates(self) -> list:
        location = self.actor.location
        species = list(location.biome.small_game)
        if weapon_in_hand(self.actor).fells_big_game:
            species = [*location.biome.big_game, *species]
        return [name for name in species if name in GAME]

    def chance(self, species: str) -> float:
        actor = self.actor
        small, big = wildlife.region_game(region_of(actor.location.cell))
        density = small * SMALL_CHANCE if GAME[species].size == wildlife.SMALL else big * BIG_CHANCE
        return density * getattr(actor, "perception", 1.0) * (1 + 0.5 * skill_value(actor, SKILL))

    def at_found(self, species: str) -> float:
        animal = wildlife.spawn(self.actor.location, species, self.actor, wary=False)
        self.quarry_id = animal.id
        return STALK_MINUTES * 60

    def strike(self) -> None:
        actor, quarry = self.actor, self.quarry
        self.quarry_id = None
        self.ensure_possible()
        if quarry is None or quarry.location != actor.location or not proximity.can_see(actor, quarry):
            raise RoundFailed("Your quarry has slipped away.")
        practise(actor, SKILL, STALK_MINUTES)
        name = quarry.get_display_name(actor, command_narration=True)
        weapon = weapon_in_hand(actor)
        if quarry.notices(actor, close=weapon.ammunition is None):
            quarry.at_struck_at(actor)
            raise RoundFailed(f"The {name} noticed you before you got close enough.")
        game = GAME.get(quarry.key)
        if game is None or (game.size == wildlife.BIG and not weapon.fells_big_game):
            raise ActionFailed(f"You can't bring down the {name} with what you hold.")
        chance = hit_chance(actor, weapon, game)
        spend_ammunition(actor, weapon)
        use_tool(actor, weapon, STRIKE_WEARS)
        if random.random() >= chance:
            quarry.at_struck_at(actor)
            raise RoundFailed(f"You strike at the {name} and miss.")
        self.bring_down(quarry)
        return None

    def bring_down(self, quarry) -> None:
        actor = self.actor
        carcass = bring_down(actor, quarry)
        proximity.approach(actor, carcass)
        self.carried_off = self.on_stint and self.pick_up(carcass)

    def pick_up(self, carcass) -> bool:
        from world.equipment.commands.carry import stow

        actor = self.actor
        held = getattr(actor, "held_items", None)
        if GAME[carcass.species].size != wildlife.SMALL or held is None or not held.available_slots:
            return False
        if not carcass.move_to(actor, quiet=True) or carcass.location != actor:
            return False
        return stow(actor, carcass) is not None


def spend_ammunition(shooter, weapon) -> None:
    """An arrow or a stone shot off may break or be lost; otherwise it is picked up again."""
    shot = weapon.ammunition_of(shooter)
    if shot is not None and random.random() < SHOT_IS_LOST:
        shot.delete()


def bring_down(killer, quarry):
    """Kill a wild animal, thinning the game of its region. Returns the carcass."""
    location = quarry.location
    narrate(killer, "$You() $conj(bring) down $you(quarry).", quarry=quarry)
    if getattr(location, "cell", None) is not None:
        wildlife.take_game(region_of(location.cell), GAME[quarry.key].size)
    return make_carcass(quarry)


def hurl_at(thrower, weapon, quarry) -> bool:
    """Throw what one holds at a wild animal, or shoot at it, from wherever one stands. Whether
    or not it hits, the animal won't wait for more. Returns True if it hit."""
    from .predators import Predator, fell

    game = GAME.get(quarry.key)
    near = proximity.together(thrower, quarry)
    shot = getattr(weapon, "ammunition", None) is not None
    ready = not shot or (weapon.location == thrower and weapon.is_ready(thrower))
    power = getattr(weapon, "hunting_power", 0.0) * getattr(weapon, "force", 1.0) if ready else 0.0
    big = getattr(weapon, "fells_big_game", False)
    if shot and ready:
        spend_ammunition(thrower, weapon)
    use_tool(thrower, weapon, STRIKE_WEARS)
    skill = HIT_CHANCE + HIT_PER_SKILL * skill_value(thrower, SKILL)
    chance = skill * getattr(thrower, "agility", 1.0) * (1.0 if near else SHOT_FROM_AFAR if shot else FROM_AFAR)
    practise(thrower, SKILL, STALK_MINUTES)
    if game is None or random.random() >= min(0.95, chance):
        quarry.at_struck_at(thrower)
        return False
    if isinstance(quarry, Predator):
        narrate(thrower, "$You() $conj(hit) $you(quarry).", quarry=quarry)
        if quarry.take_hit(min(1.0, 0.6 * power)):
            fell(thrower, quarry)
        else:
            quarry.at_struck_at(thrower)
        return True
    if power <= 0 or (game.size == wildlife.BIG and not big):
        narrate(thrower, "$You() $conj(hit) $you(quarry), but it is hardly hurt.", quarry=quarry)
        quarry.at_struck_at(thrower)
        return True
    bring_down(thrower, quarry)
    return True


class Shoot(Action):
    """Draw, aim and let fly at an animal in sight."""

    noun = "taking aim"
    exertion = 0.6
    concealment = 0.8
    quarry_id = AttributeProperty(default=None)

    def aim(self) -> tuple:
        actor = self.actor
        weapon = ranged_weapon(actor)
        if weapon is None:
            raise ActionFailed(out_of_shots(actor) or "You need a bow or a sling in hand to shoot.")
        found = search_object(f"#{self.quarry_id}")
        if not found or found[0].location != actor.location or not proximity.can_see(actor, found[0]):
            raise ActionFailed("Your target is gone.")
        if not proximity.can_look(actor):
            raise ActionFailed("It's too dark to shoot.")
        return weapon, found[0]

    def keeps_in_sight(self) -> tuple:
        return (self.quarry_id,)

    def at_begin(self) -> float:
        self.aim()
        return SHOOT_SECONDS

    def at_step(self) -> None:
        shoot(self.actor, *self.aim())
        return None


def shoot(shooter, weapon, quarry) -> bool:
    narrate(shooter, "$You() $conj(shoot) at $you(quarry).", quarry=quarry)
    hit = hurl_at(shooter, weapon, quarry)
    if not hit:
        shooter.msg("You miss.")
    return hit


def make_carcass(animal):
    """Turn a killed animal into its carcass."""
    carcass = create_object("typeclasses.tools.Carcass", key=f"dead {animal.key}", location=None)
    carcass.species = animal.key
    carcass.weight.value = animal.weight.value
    carcass.volume.value = animal.weight.value
    location = animal.location
    animal.delete()
    carcass.move_to(location, quiet=True)
    return carcass


def sharp_tool(creature):
    """The keenest blade the creature carries, the lightest of those as good."""
    from typeclasses.tools import is_sharp

    from world.living.selfcare import carried

    blades = [item for item in carried(creature) if is_sharp(item)]
    return max(blades, key=lambda item: (round(item.keenness, 1), -item.weight.value), default=None)


class Butcher(Action):
    """Skin and cut up a carcass by you into meat and hide."""

    noun = "butchering"
    exertion = 0.4
    carcass_id = AttributeProperty(default=None)

    def reachable_carcass(self):
        found = search_object(f"#{self.carcass_id}")
        if not found or not proximity.together(self.actor, found[0]):
            raise ActionFailed("The carcass isn't here any more.")
        return found[0]

    def at_begin(self) -> float:
        carcass = self.reachable_carcass()
        if sharp_tool(self.actor) is None:
            raise ActionFailed("You need something sharp to butcher it with.")
        blade = sharp_tool(self.actor)
        minutes = GAME[carcass.species].minutes + hone_first(self.actor, blade)
        return minutes * 60 / blade.keenness / (1 + 0.25 * skill_value(self.actor, SKILL))

    def at_step(self) -> None:
        actor = self.actor
        carcass = self.reachable_carcass()
        game = GAME[carcass.species]
        practise(actor, SKILL, game.minutes)
        use_tool(actor, sharp_tool(actor), game.minutes)
        may_slip(actor, game.minutes, SKILL)
        pieces = [create_object("typeclasses.objects.Food", key=game.meat, location=None) for _ in range(game.pieces)]
        for piece in pieces:
            piece.weight.value = piece.volume.value = game.piece_grams
            piece.food.set_calories(round(game.piece_grams * MEAT_KCAL_PER_GRAM))
            piece.food.spoil_to(carcass.spoiled)
        hide = create_object("typeclasses.hides.Hide", key=game.hide, location=None)
        hide.units = game.hide_units
        hide.weight.value = hide.volume.value = game.hide_grams
        narrate(actor, "$You() $conj(butcher) $you(carcass).", carcass=carcass)
        location = actor.location
        carcass.delete()
        for obj in (*pieces, hide):
            obj.move_to(location, quiet=True)
            if proximity.uses_spots(location):
                proximity.join([obj], actor)
        actor.msg(f"You lay {game.pieces} pieces of {game.meat} and a {game.hide} by your side.")
        return None
