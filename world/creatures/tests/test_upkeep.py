"""Tame animals feed and water themselves off the land."""

from evennia import create_object
from evennia.utils.test_resources import EvenniaTest

from world.geography.lattice import Hex, region_center
from world.geography.places import ensure_area
from world.geography.worldmap import seed_starter_map

BEACH = Hex(-1, 1)


class TestUpkeep(EvenniaTest):
    def setUp(self):
        super().setUp()
        seed_starter_map()
        self.plains = ensure_area(region_center(Hex(0, 0)))

    def animal(self, kind, location):
        animal = create_object(f"world.creatures.animals.{kind}", key=kind.lower(), location=location)
        animal.stop_metabolism()
        return animal

    def days(self, animal, days):
        for _ in range(int(days * 24)):
            animal.metabolism_tick(1)

    def test_a_horse_on_the_plains_thrives(self):
        horse = self.animal("Horse", self.plains)
        self.days(horse, 6)
        self.assertFalse(horse.is_dead)
        self.assertLess(horse.hunger.share, 0.05)
        self.assertLess(horse.thirst.share, 0.2)

    def test_a_dog_gets_by(self):
        dog = self.animal("Dog", self.plains)
        self.days(dog, 6)
        self.assertFalse(dog.is_dead)
        self.assertLess(dog.hunger.share, 0.1)

    def test_a_dry_shore_offers_no_water(self):
        shore = ensure_area(region_center(BEACH))
        horse = self.animal("Horse", shore)
        self.days(horse, 2)
        self.assertGreater(horse.thirst.share, 0.4)

    def test_stabled_it_depends_on_what_it_is_given(self):
        horse = self.animal("Horse", self.room1)
        self.days(horse, 2)
        thirsty = horse.thirst.value
        self.assertGreater(thirsty, 0)
        create_object("world.physical.liquid.WaterSource", key="trough", location=self.room1)
        self.days(horse, 1)
        self.assertLess(horse.thirst.value, thirsty)

    def test_a_dog_eats_food_lying_by_it(self):
        dog = self.animal("Dog", self.room1)
        meat = create_object("typeclasses.objects.Food", key="meat", location=self.room1)
        meat.food.set_calories(1000)
        dog.hunger.value = dog.hunger.maximum / 4
        dog.metabolism_tick(0.1)
        self.assertLess(meat.food.calories, 1000)
