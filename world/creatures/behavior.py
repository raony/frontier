"""What animals do on their own."""

import random

from evennia.scripts.scripts import DefaultScript
from evennia.utils import delay

from world.utils import DisplayNameWrapper

WANDER_INTERVAL = 120
WANDER_CHANCE = 0.25


class WanderScript(DefaultScript):
    """Now and then, an animal nobody is minding wanders off through an exit."""

    def at_script_creation(self):
        self.key = "wander"
        self.persistent = True
        self.start_delay = True
        self.interval = WANDER_INTERVAL

    def at_repeat(self):
        if random.random() < WANDER_CHANCE:
            self.obj.wander()


class AnimalBehaviourMixin:
    """Bonds with whoever feeds it, follows its owner, wanders when left alone."""

    follows_owner = False
    wanders = False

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
        return bool(self.location and any(obj.id == self.owner_id for obj in self.location.contents))

    def at_object_creation(self):
        super().at_object_creation()
        if self.wanders:
            self.scripts.add(WanderScript)

    def wander(self) -> bool:
        if getattr(self, "is_dead", False) or self.is_minded or not self.location:
            return False
        exits = [exit_obj for exit_obj in self.location.exits if exit_obj.access(self, "traverse")]
        if not exits:
            return False
        exit_obj = random.choice(exits)
        exit_obj.at_traverse(self, exit_obj.destination)
        return True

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
