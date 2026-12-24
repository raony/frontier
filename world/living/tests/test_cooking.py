"""Food that spoils, cooking it, and foul water."""

from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaCommandTest, EvenniaTest

from commands.cooking import CmdBoil, CmdCook, CmdDry
from typeclasses.characters import Character
from world.actions import ActionFailed
from world.living import foods, selfcare
from world.living.commands.eat import CmdEat
from world.living.cooking import Boil, Cook, Meal
from world.making import Make

HOUR = 3600


class KitchenTestCase(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.seconds = 1000.0
        clock = patch("world.gameclock.now_seconds", side_effect=lambda: self.seconds)
        clock.start()
        self.addCleanup(clock.stop)
        self.room1.temperature = 15
        self.cook = create_object("world.living.people.Person", key="cook", location=self.room1)

    def food(self, key="raw venison", kcal=600, location=None):
        food = create_object("typeclasses.objects.Food", key=key, location=location or self.cook)
        food.food.set_calories(kcal)
        food.weight.value = 500
        return food

    def fire(self, hours=10):
        fire = create_object("typeclasses.light.Campfire", key="campfire", location=self.room1)
        fire.kindle(hours * HOUR)
        return fire

    def act(self, action_class, **attributes):
        action = self.cook.actions.start(action_class, **attributes)
        for _ in range(20):
            if action.pk is None:
                return
            action.finish_step()


class TestSpoiling(KitchenTestCase):
    def test_meat_goes_bad_then_rots(self):
        meat = self.food()
        self.assertEqual(meat.food.risk, meat.food.kind.raw_risk)
        self.seconds += 1.5 * 24 * HOUR
        self.assertTrue(meat.food.is_going_bad)
        self.assertIn("(going bad)", meat.get_display_name(self.cook))
        self.seconds += 24 * HOUR
        self.assertTrue(meat.food.is_rotten)
        self.assertGreater(meat.food.risk, 0.5)

    def test_warmth_spoils_and_frost_keeps(self):
        self.assertAlmostEqual(foods.spoiling_speed(25), 2)
        meat = self.food()
        self.room1.temperature = -5
        self.seconds += 10 * 24 * HOUR
        self.assertFalse(meat.food.is_going_bad)

    def test_what_has_no_kind_keeps(self):
        bread = self.food("bread")
        self.seconds += 1000 * 24 * HOUR
        self.assertEqual(bread.food.spoiled, 0)
        self.assertEqual(bread.food.risk, 0)

    def test_an_old_carcass_gives_old_meat(self):
        carcass = create_object("typeclasses.tools.Carcass", key="dead hare", location=self.room1)
        self.seconds += 4 * 24 * HOUR
        self.assertGreaterEqual(carcass.spoiled, 1)


class TestCooking(KitchenTestCase):
    def roast(self, luck=0.99, **attributes):
        with patch("world.living.cooking.random.random", return_value=luck):
            self.act(Cook, food_key="raw venison", **attributes)

    def test_roasting_every_piece(self):
        pieces = [self.food() for _ in range(6)]
        self.fire()
        self.roast()
        self.assertEqual({piece.key for piece in pieces}, {"roasted venison"})
        self.assertEqual(pieces[0].food.calories, 720)
        self.assertEqual(pieces[0].food.risk, 0)
        self.assertGreater(self.cook.get_skill_value("cooking"), 0)

    def test_burnt_by_the_unskilled(self):
        meat = self.food()
        self.fire()
        self.roast(luck=0.15)
        self.assertEqual(meat.key, "burnt venison")
        self.assertEqual(meat.food.calories, 360)
        meat = self.food()
        self.cook.set_skill_value("cooking", 2)
        self.roast(luck=0.15)
        self.assertEqual(meat.key, "roasted venison")

    def test_needs_a_fire(self):
        self.food()
        with self.assertRaisesRegex(ActionFailed, "need a fire"):
            self.cook.actions.start(Cook, food_key="raw venison")

    def test_dried_meat_is_light_and_keeps(self):
        meat = self.food()
        self.fire()
        self.act(Cook, food_key="raw venison", state=foods.DRIED)
        self.assertEqual(meat.key, "dried venison")
        self.assertAlmostEqual(meat.weight.value, 175)
        self.seconds += 60 * 24 * HOUR
        self.assertFalse(meat.food.is_going_bad)

    def test_the_cook_keeps_the_fire_going(self):
        self.food()
        fire = self.fire(hours=0.1)
        wood = create_object("typeclasses.light.Firewood", key="firewood", location=self.room1)
        self.cook.actions.start(Cook, food_key="raw venison")
        self.assertIsNone(wood.pk)
        self.assertGreater(fire.light.fuel, 1800)


class TestWater(KitchenTestCase):
    def pool(self, key="pool of dark water"):
        return create_object("world.physical.liquid.WaterSource", key=key, location=self.room1)

    def skin(self, source=None):
        skin = create_object("world.physical.liquid.Waterskin", key="waterskin", location=self.cook)
        if source:
            skin.fill(source)
        return skin

    def test_what_a_source_is_called_tells_how_clean_it_is(self):
        self.assertTrue(self.pool().is_murky)
        self.assertFalse(self.pool("creek").is_murky)
        self.assertEqual(self.pool("spring").taint, 0)

    def test_murky_water_stays_murky_in_the_skin_until_boiled(self):
        skin = self.skin(self.pool())
        self.assertTrue(skin.liquid.is_murky)
        self.assertIn("murky", skin.get_display_desc(self.cook))
        self.fire()
        with self.assertRaisesRegex(ActionFailed, "With a stone"):
            self.cook.actions.start(Boil, vessel_id=skin.id)
        create_object("typeclasses.tools.Stone", key="stone", location=self.cook)
        self.act(Boil, vessel_id=skin.id)
        self.assertEqual(skin.liquid.taint, 0)

    def test_a_clay_pot_goes_on_the_fire(self):
        create_object("typeclasses.tools.Clay", key="lump of clay", location=self.cook)
        with self.assertRaisesRegex(ActionFailed, "need a fire"):
            self.cook.actions.start(Make, recipe_key="clay pot")
        self.fire()
        self.act(Make, recipe_key="clay pot")
        pot = next(obj for obj in self.cook.contents if obj.key == "clay pot")
        pot.fill(self.pool())
        self.act(Boil, vessel_id=pot.id)
        self.assertFalse(pot.liquid.is_murky)

    def test_mixing_averages(self):
        skin = self.skin(self.pool("spring"))
        skin.liquid.weight.value = 500
        skin.fill(self.pool())
        self.assertAlmostEqual(skin.liquid.taint, 0.125)

    def test_foul_water_can_make_you_sick(self):
        self.cook.thirst.value = 2000
        with patch("world.health.illness.random.random", return_value=0.1):
            self.cook.drink(self.pool("creek").drain(800))
            self.assertEqual(self.cook.illness.caught, [])
            self.cook.drink(self.pool().drain(800))
        self.assertEqual(self.cook.illness.caught, ["stomach sickness"])


class TestLookingAfterYourself(KitchenTestCase):
    def test_murky_water_only_when_desperate(self):
        create_object("world.physical.liquid.WaterSource", key="pool", location=self.room1)
        self.cook.thirst.value = 900
        self.assertFalse(selfcare.drink_from_what_is_at_hand(self.cook))
        self.cook.thirst.value = 2500
        self.assertTrue(selfcare.drink_from_what_is_at_hand(self.cook))

    def test_safe_food_first_raw_meat_only_when_starving(self):
        meat, berries = self.food(), self.food("wild berries", 30)
        self.cook.hunger.value = 400
        selfcare.eat_from_what_you_carry(self.cook)
        self.assertEqual(berries.food.calories, 0)
        self.assertEqual(meat.food.calories, 600)
        self.cook.hunger.value = 2500
        selfcare.eat_from_what_you_carry(self.cook)
        self.assertLess(meat.food.calories, 600)


class TestMeal(KitchenTestCase):
    def test_eats_piece_after_piece_until_full(self):
        for _ in range(6):
            self.food("bread", 300)
        self.cook.hunger.value = 1000
        self.act(Meal, food_key="bread")
        self.assertAlmostEqual(self.cook.hunger.gut, 1050)


class TestCommands(EvenniaCommandTest):
    character_typeclass = Character

    def test_refusals(self):
        self.call(CmdCook(), "", "Cook what?")
        self.call(CmdDry(), "", "Dry what?")
        self.call(CmdBoil(), "", "Boil what?")
        bread = create_object("typeclasses.objects.Food", key="bread", location=self.char1)
        self.call(CmdCook(), "bread", "That doesn't need cooking.")
        self.call(CmdDry(), "bread", "Only meat can be dried.")
        self.call(CmdBoil(), "bread", "There is no water in it.")
        bread.food.set_calories(300)
        self.call(CmdEat(), "all bread", "You sit down to eat.")
        self.assertTrue(self.char1.actions.busy)
