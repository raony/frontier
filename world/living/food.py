from evennia.utils.utils import lazy_property

BITE_CALORIES = 150
CATEGORY = "food"


class FoodHandler:
    """Kilocalories left in a piece of food and how much of its weight is waste."""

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