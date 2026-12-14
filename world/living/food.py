from evennia.utils.utils import lazy_property

BITE_CALORIES = 7


class FoodHandler:
    """Handler for food objects."""

    def __init__(self, obj):
        self.obj = obj
        obj.tags.add("food", category="food")
        self._load()

    def _load(self):
        self._calories = self.obj.attributes.get("calories", default=10, category="food")
        self._total_calories = self.obj.attributes.get("total_calories", default=10, category="food")
        self._waste_proportion = self.obj.attributes.get("waste_proportion", default=0.1, category="food")

    def _save(self, attr=None):
        attrs = ["calories", "total_calories", "waste_proportion"] if attr is None else [attr]
        for attr in attrs:
            self.obj.attributes.add(f"{attr}", getattr(self, attr), category="food")
        self._load()

    @property
    def calories(self):
        return self._calories

    @calories.setter
    def calories(self, value):
        self._calories = value
        self._save("calories")

    @property
    def total_calories(self):
        return self._total_calories

    @total_calories.setter
    def total_calories(self, value):
        self._total_calories = value
        self._save("total_calories")

    @property
    def waste_proportion(self):
        return self._waste_proportion

    @waste_proportion.setter
    def waste_proportion(self, value):
        self._waste_proportion = value
        self._save("waste_proportion")

    @property
    def eaten_percentage(self):
        return 1 - (self.calories / self.total_calories)

    @property
    def is_last_bite(self) -> bool:
        return self.calories <= BITE_CALORIES

    def can_eat(self, eater):
        return True

    def eat(self, eater):
        if hasattr(eater, "eat"):
            calories = min(self.calories, BITE_CALORIES)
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
    @lazy_property
    def food(self) -> FoodHandler:
        return FoodHandler(self)

    def get_display_name(self, looker, **kwargs):
        name = super().get_display_name(looker, **kwargs)
        if self.food.eaten_percentage == 0:
            return name

        if self.food.eaten_percentage == 1:
            return f"rest of {name}"
        if self.food.eaten_percentage > 0.5:
            return f"partially eaten {name}"
        if self.food.eaten_percentage > 0:
            return f"bitten {name}"