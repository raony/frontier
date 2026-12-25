"""Food: what is left of it, whether it is raw, cooked or dried, and how far gone it is."""

from evennia.utils.utils import lazy_property

from world import gameclock
from world.equipment.stacking import renamed

from . import foods

BITE_CALORIES = 150
CATEGORY = "food"


class FoodHandler:
    """Kilocalories left in a piece of food, how much of its weight is waste, how it was
    prepared (`state`) and how far it has spoiled. What kind of food it is goes by its name
    (`foods.KINDS`)."""

    def __init__(self, obj):
        self.obj = obj

    def _get(self, key, default):
        return self.obj.attributes.get(key, default=default, category=CATEGORY)

    def _set(self, key, value):
        self.obj.attributes.add(key, value, category=CATEGORY)

    @property
    def calories(self):
        return self._get("calories", getattr(self.obj, "default_calories", 10))

    @calories.setter
    def calories(self, value):
        self._set("calories", value)

    @property
    def total_calories(self):
        return self._get("total_calories", getattr(self.obj, "default_calories", 10))

    @total_calories.setter
    def total_calories(self, value):
        self._set("total_calories", value)

    @property
    def waste_proportion(self):
        return self._get("waste_proportion", 0.1)

    @waste_proportion.setter
    def waste_proportion(self, value):
        self._set("waste_proportion", value)

    def set_calories(self, calories):
        """Make this a fresh piece of food worth `calories`."""
        self.total_calories = calories
        self.calories = calories

    @property
    def kind(self) -> foods.FoodKind:
        return foods.kind_named(self._get("kind", self.obj.key))

    @property
    def state(self) -> str:
        return self._get("state", foods.RAW)

    @property
    def keeps_days(self) -> float | None:
        kept = self.kind.keeps_days
        if kept is None or self.state == foods.RAW:
            return kept
        return foods.DRIED_KEEPS_DAYS if self.state == foods.DRIED else max(kept, foods.COOKED_KEEPS_DAYS)

    @property
    def spoiled(self) -> float:
        """0 when fresh, 1 when rotten: a day here takes it further the warmer it is."""
        from world.temperature.ambient import base_temperature

        days = self.keeps_days
        if days is None:
            return 0.0
        since = self._get("as_of", None)
        if since is None:
            return 0.0
        hours = max(0.0, gameclock.now_seconds() - since) / 3600
        speed = foods.spoiling_speed(base_temperature(self.obj.location))
        return self._get("spoiled", 0.0) + hours * speed / (24 * days)

    def settle(self) -> None:
        """Note how far it has spoiled by now, before the air around it changes."""
        self._set("spoiled", self.spoiled)
        self._set("as_of", gameclock.now_seconds())

    def spoil_to(self, share: float) -> None:
        self._set("spoiled", share)
        self._set("as_of", gameclock.now_seconds())

    @property
    def is_rotten(self) -> bool:
        return self.spoiled >= 1

    @property
    def is_going_bad(self) -> bool:
        return foods.GOING_BAD <= self.spoiled < 1

    @property
    def risk(self) -> float:
        """The chance that a portion of it makes whoever eats it sick."""
        risk = self.kind.raw_risk if self.state == foods.RAW else 0.0
        if self.is_rotten:
            return risk + foods.ROTTEN_RISK
        return risk + (foods.BAD_RISK if self.is_going_bad else 0.0)

    def prepare(self, state: str) -> None:
        """Roast, burn or dry it: renames it and changes what it is worth and how it keeps."""
        kind, name, before, spoiled = self.kind, self._get("kind", self.obj.key), self.state, self.spoiled
        self._set("kind", name)
        self._set("state", state)
        factor = foods.BURNT_KEEPS if state == foods.BURNT else (kind.cooked or 1.0) if before == foods.RAW else 1.0
        self.calories = round(self.calories * factor)
        self.total_calories = round(self.total_calories * factor)
        if state == foods.DRIED:
            self.obj.weight.value = self.obj.weight.value * foods.DRIED_WEIGHT
            self.obj.volume.value = self.obj.volume.value * foods.DRIED_WEIGHT
        self._set("spoiled", spoiled if spoiled >= foods.GOING_BAD else 0.0)
        self._set("as_of", gameclock.now_seconds())
        self.obj.key = foods.prepared_name(name, state)
        renamed(self.obj)

    @property
    def eaten_percentage(self):
        return 1 - (self.calories / self.total_calories)

    @property
    def is_last_bite(self) -> bool:
        return self.calories <= BITE_CALORIES

    def can_eat(self, eater):
        return True

    def eat(self, eater):
        """Take one bite (BITE_CALORIES at most, less if the stomach is nearly full);
        return the kilocalories eaten."""
        if hasattr(eater, "eat"):
            hunger = getattr(eater, "hunger", None)
            room = hunger.room if hunger is not None and hasattr(hunger, "room") else BITE_CALORIES
            calories = min(self.calories, BITE_CALORIES, room)
            if calories <= 0:
                return 0
            bite_size = calories / self.calories
            weight_eaten = (1 - self.waste_proportion) * bite_size
            eater.eat(self, calories=calories)
            if hasattr(eater, "illness"):
                eater.illness.risk("stomach sickness", self.risk * calories / foods.PORTION_KCAL * eater.weak_stomach)
            self.calories -= calories
            if hasattr(self.obj, "weight"):
                self.obj.weight.decrease(weight_eaten)
            self.waste_proportion = self.waste_proportion/(1 - weight_eaten)
            return calories
        return 0

    def reset(self):
        self.calories = self.total_calories
        self.waste_proportion = 0.1


class FoodMixin:
    default_calories = 100

    @lazy_property
    def food(self) -> FoodHandler:
        return FoodHandler(self)

    def at_object_creation(self):
        super().at_object_creation()
        self.tags.add("food", category=CATEGORY)
        self.food.settle()

    def at_pre_move(self, destination, move_type="move", **kwargs):
        self.food.settle()
        return super().at_pre_move(destination, move_type=move_type, **kwargs)

    def get_display_states(self, looker, **kwargs) -> list[str]:
        states = super().get_display_states(looker, **kwargs)
        if self.food.is_rotten:
            states.append("rotten")
        elif self.food.is_going_bad:
            states.append("going bad")
        return states

    def at_give(self, giver, getter, **kwargs):
        super().at_give(giver, getter, **kwargs)
        if hasattr(getter, "at_fed"):
            getter.at_fed(self, giver)

    def get_display_name(self, looker, **kwargs):
        name = super().get_display_name(looker, **kwargs)
        if self.food.eaten_percentage == 0:
            return name

        if self.food.eaten_percentage == 1:
            return f"leftover {name}"
        if self.food.eaten_percentage > 0.5:
            return f"partially eaten {name}"
        if self.food.eaten_percentage > 0:
            return f"bitten {name}"