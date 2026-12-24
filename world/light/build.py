"""Building a campfire: laying the wood, striking a spark, coaxing the flames."""

from __future__ import annotations

from evennia import create_object

from world.actions import Action, ActionFailed
from world.climate.watch import drowns
from world.geography import proximity

BUILD_MINUTES = 10


class BuildFire(Action):
    noun = "building a fire"
    exertion = 0.4

    def firewood(self):
        """The wood to build with. Raises ActionFailed when a fire can't be built here."""
        from .commands import find_firewood, has_fire

        actor = self.actor
        if any(obj.is_typeclass("typeclasses.light.Campfire", exact=False) for obj in actor.location.contents):
            raise ActionFailed("There is already a fire here.")
        wood = find_firewood(actor)
        if not wood:
            raise ActionFailed("You need firewood.")
        if not has_fire(actor):
            raise ActionFailed("You have nothing to light it with.")
        if drowns(actor, embers=True):
            raise ActionFailed("The rain drowns every spark; you need somewhere dry.")
        return wood

    def at_begin(self) -> float:
        self.firewood()
        return BUILD_MINUTES * 60

    def at_step(self) -> None:
        actor = self.actor
        wood = self.firewood()
        fire = create_object("typeclasses.light.Campfire", key="campfire", location=actor.location)
        proximity.join([fire], actor)
        fire.kindle(wood.fuel_value)
        wood.delete()
        actor.location.msg_contents("$You() $conj(build) a campfire and $conj(light) it.", from_obj=actor)
