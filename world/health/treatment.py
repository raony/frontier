"""Looking after wounds: cleaning, bandaging, splinting, with herbs if there are any."""

from __future__ import annotations

from evennia import AttributeProperty, search_object

from typeclasses.objects import Item
from world.actions import Action, ActionFailed
from world.actions.seek import skill_value
from world.geography import proximity
from world.utils import Possessive, a

from .injuries import needs

CATEGORY = "healing"
SKILL = "healing"
MINUTES = {"clean": 10, "bandage": 5, "splint": 15}
WASH_GRAMS = 200
MISSING = {
    "clean": "clean water to wash it with",
    "bandage": "a bandage (cut one from a shirt, or use yarrow or moss)",
    "splint": "a stick and a cord for a splint",
}


class Dressing(Item):
    """Something to dress a wound with. `cleans` takes that much of the dirt away, and
    `soothes` that much of an infection."""

    default_weight = 40
    default_volume = 80
    cleans = 0.0
    soothes = 0.0


class Bandage(Dressing):
    """A strip of clean cloth."""


class Yarrow(Dressing):
    """Leaves that stop blood and keep a wound clean."""

    cleans = 0.6
    soothes = 0.2


class Moss(Dressing):
    """Dry bog moss, soaks up blood and keeps rot away."""

    cleans = 0.4
    soothes = 0.1


class WillowBark(Item):
    """Chewed, it eases fever and pain."""

    default_weight = 30
    default_volume = 60


def reachable(healer) -> list:
    from world.living.cooking import in_reach

    return in_reach(healer)


def water_for_washing(healer):
    """The cleanest water in reach."""
    from world.physical.liquid import Liquid, LiquidContainer

    found = []
    for obj in reachable(healer):
        liquid = obj.liquid if isinstance(obj, LiquidContainer) else obj if isinstance(obj, Liquid) else None
        if liquid is not None and liquid.type == "water" and liquid.weight.value >= WASH_GRAMS:
            found.append(liquid)
    return min(found, key=lambda liquid: liquid.taint, default=None)


def dressing_in_reach(healer):
    found = [obj for obj in reachable(healer) if isinstance(obj, Dressing)]
    return max(found, key=lambda obj: (obj.cleans, obj.soothes), default=None)


def splint_in_reach(healer) -> tuple | None:
    things = reachable(healer)
    sticks = ("typeclasses.light.Firewood", "typeclasses.timber.Pole")
    stick = next((obj for obj in things if any(obj.is_typeclass(path, exact=False) for path in sticks)), None)
    cord = next((obj for obj in things if obj.is_typeclass("typeclasses.tools.Cord", exact=False)), None)
    return (stick, cord) if stick and cord else None


SUPPLIES = {"clean": water_for_washing, "bandage": dressing_in_reach, "splint": splint_in_reach}


class Treat(Action):
    """Do all that can be done for one wound with what is in reach, step after step."""

    noun = "tending wounds"
    strenuous = False
    patient_id = AttributeProperty(default=None)
    kind = AttributeProperty(default="")
    part = AttributeProperty(default="")
    done = AttributeProperty(default=list)

    def patient(self):
        found = search_object(f"#{self.patient_id}")
        if not found or not proximity.together(self.actor, found[0]):
            raise ActionFailed("You have to be right by them.")
        return found[0]

    def wound(self) -> dict:
        found = [w for w in self.patient().injuries.wounds if w["kind"] == self.kind and w["part"] == self.part]
        if not found:
            raise ActionFailed("There is no wound there any more.")
        return found[0]

    def next_step(self) -> str | None:
        """The next thing the wound needs that can be done and hasn't been yet; bleeding is
        stopped first."""
        wound = self.wound()
        wanted = [step for step in needs(wound) if step not in self.done]
        if wound["bleeding"] and "bandage" in wanted:
            wanted.sort(key=lambda step: step != "bandage")
        return next((step for step in wanted if SUPPLIES[step](self.actor)), None)

    def minutes(self, step: str) -> float:
        return MINUTES[step] / (1 + 0.25 * skill_value(self.actor, SKILL))

    def at_begin(self) -> float:
        wanted = needs(self.wound())
        if not wanted:
            raise ActionFailed("There is nothing more to do for it but rest.")
        step = self.next_step()
        if step is None:
            raise ActionFailed(f"You need {' and '.join(MISSING[need] for need in wanted)}.")
        return self.minutes(step) * 60

    def at_step(self) -> float | None:
        step = self.next_step()
        if step is not None:
            getattr(self, f"do_{step}")(self.wound())
            self.done = [*self.done, step]
            if hasattr(self.actor, "practise"):
                self.actor.practise(SKILL, 3 * MINUTES[step] / 60)
        following = self.next_step()
        if following is not None:
            return self.minutes(following) * 60
        left = needs(self.wound())
        if left:
            self.actor.msg(f"It still needs {' and '.join(MISSING[need] for need in left)}.")
        return None

    def tell(self, text: str) -> None:
        self.actor.location.msg_contents(
            text, from_obj=self.actor, mapping={"whose": Possessive(self.patient(), named=self.patient() != self.actor)}
        )

    def do_clean(self, wound: dict) -> None:
        water = water_for_washing(self.actor)
        taint = water.taint
        water.drain(WASH_GRAMS).delete()
        thorough = 0.75 + 0.08 * skill_value(self.actor, SKILL)
        self.patient().injuries.change(
            self.kind, self.part, dirt=wound["dirt"] * (1 - thorough) * (0.3 if taint < 0.05 else 1) + taint / 2
        )
        self.tell(f"$You() $conj(wash) the wound on $obj(whose) {self.part}.")

    def do_bandage(self, wound: dict) -> None:
        dressing = dressing_in_reach(self.actor)
        self.patient().injuries.change(
            self.kind,
            self.part,
            bandaged=True,
            dirt=wound["dirt"] * (1 - dressing.cleans),
            infection=max(0.0, wound["infection"] - dressing.soothes),
        )
        name = a(dressing).get_display_name(self.actor)
        dressing.delete()
        self.tell(f"$You() $conj(dress) $obj(whose) {self.part} with {name}.")

    def do_splint(self, wound: dict) -> None:
        for thing in splint_in_reach(self.actor):
            thing.delete()
        self.patient().injuries.change(self.kind, self.part, splinted=True)
        self.tell(f"$You() $conj(splint) $obj(whose) {self.part}.")

