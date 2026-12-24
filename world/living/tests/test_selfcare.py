from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaTest

from world.living import selfcare


class TestSelfCare(EvenniaTest):
    """A person drinks, eats and rests on their own from what they carry."""

    def setUp(self):
        super().setUp()
        self.person = create_object("world.living.people.Person", key="hiker", location=self.room1)
        self.person.stop_metabolism()
        self.backpack = create_object("typeclasses.objects.Backpack", key="backpack", location=self.person)
        self.person.equipment.add(self.backpack)

    def water(self, grams, where):
        skin = create_object("world.physical.liquid.Waterskin", key="waterskin", location=where)
        water = create_object("world.physical.liquid.Water", key="water", location=skin)
        water.weight.value = grams
        return skin

    def food(self, kcal, where, key="hazelnuts"):
        food = create_object("typeclasses.objects.Food", key=key, location=where)
        food.food.set_calories(kcal)
        return food

    def test_thirsty_drinks_from_a_skin_in_the_pack(self):
        skin = self.water(800, self.backpack)
        self.person.thirst.value = 1000
        self.assertTrue(selfcare.drink_from_what_is_at_hand(self.person))
        self.assertEqual(self.person.thirst.gut, 800)
        self.assertEqual(self.person.thirst.label, "quenched")
        self.assertIsNone(skin.liquid)

    def test_not_thirsty_saves_the_water(self):
        self.water(800, self.backpack)
        self.person.thirst.value = 300
        self.assertFalse(selfcare.drink_from_what_is_at_hand(self.person))

    def test_hungry_eats_until_the_hunger_passes(self):
        nuts = self.food(1500, self.backpack)
        self.person.hunger.value = 2000
        self.assertTrue(selfcare.eat_from_what_you_carry(self.person))
        self.assertEqual(self.person.hunger.label, "sated")
        self.assertGreater(nuts.food.calories, 0)

    def test_nothing_to_eat(self):
        self.person.hunger.value = 2000
        self.assertFalse(selfcare.eat_from_what_you_carry(self.person))

    def test_tired_and_idle_sits_down_to_rest(self):
        self.person.tiredness.value = 30
        self.assertTrue(selfcare.rest_if_tired(self.person))
        self.assertTrue(self.person.is_resting)

    def test_a_player_at_the_keyboard_is_left_alone(self):
        self.person.tiredness.value = 30
        with patch.object(type(self.person), "idle_time", 10):
            self.assertFalse(selfcare.rest_if_tired(self.person))

    def test_asleep_does_nothing(self):
        self.water(800, self.backpack)
        self.person.thirst.value = 1000
        self.person.sleep.value = 20
        self.person.fall_asleep()
        selfcare.look_after(self.person)
        self.assertEqual(self.person.thirst.gut, 0)

    def test_on_every_metabolism_tick(self):
        self.water(800, self.backpack)
        self.person.thirst.value = 1000
        self.person.metabolism_tick(0.01)
        self.assertGreater(self.person.thirst.gut, 0)
