"""Better weapons, throwing at animals, hides and clothes, and cutting trees."""

from unittest.mock import patch

from evennia import create_object

from commands.hunting import CmdChop, CmdHunt, CmdMake, CmdTan
from world.creatures import hunting, wildlife
from world.creatures.predators import bring, predators_in
from world.equipment.commands.carry import CmdThrow
from world.geography import proximity
from world.geography.biomes import get_biome
from world.making import RECIPES, find_recipe

from .test_hunting import HuntingTestCase


class CraftsTestCase(HuntingTestCase):
    def lay(self, typeclass, key):
        obj = create_object(f"typeclasses.{typeclass}", key=key, location=self.plains)
        proximity.join([obj], self.char1)
        return obj

    def fire(self):
        self.lay("light.Campfire", "campfire").kindle(360000)

    def finish(self):
        with patch("world.health.accidents.random.random", return_value=0.99):
            self.char1.actions.current.finish_step()

    def make(self, name):
        self.call(CmdMake(), name, "You start making")
        self.finish()


class TestMaking(CraftsTestCase):
    def test_names_find_their_recipe(self):
        self.assertEqual(find_recipe("spear").key, "spear")
        self.assertEqual(find_recipe("arrows").key, "arrow")
        self.assertEqual(find_recipe("an arrow").key, "arrow")
        self.assertEqual(find_recipe("boots").key, "hide boots")
        self.assertEqual(find_recipe("stone-tipped spear").named, "a stone-tipped spear")
        self.assertEqual(RECIPES["hide boots"].named, "hide boots")
        self.assertIsNone(find_recipe(""))

    def test_an_axe_uses_up_all_its_materials(self):
        self.lay("tools.Stone", "stone")
        self.call(CmdMake(), "axe", "You need a stone, a piece of firewood, a cord to make a stone axe.")
        self.lay("light.Firewood", "firewood")
        self.lay("tools.Cord", "cord")
        self.make("axe")
        self.assertFalse(self.named("stone") + self.named("firewood") + self.named("cord"))
        self.assertIn("stone axe", [obj.key for obj in self.char1.contents])

    def test_a_better_spear_out_of_a_spear(self):
        self.lay("tools.Spear", "spear")
        self.fire()
        self.make("fire-hardened spear")
        spear = next(obj for obj in self.char1.contents if "spear" in obj.key)
        self.assertGreater(spear.hunting_power, 1.0)
        self.assertTrue(spear.fells_big_game)

    def test_four_arrows(self):
        self.give("tools.StoneKnife", "stone knife")
        self.lay("light.Firewood", "firewood")
        self.lay("tools.Stone", "stone")
        self.make("arrows")
        everywhere = [obj.key for obj in (*self.char1.contents, *self.plains.contents)]
        self.assertEqual(everywhere.count("arrow"), 4)


class TestHides(CraftsTestCase):
    def hide(self, units=5):
        hide = self.lay("hides.Hide", "deer hide")
        hide.units = units
        hide.weight.value = 4000
        return hide

    def test_tanning_needs_a_blade_and_a_fire(self):
        self.hide()
        self.call(CmdTan(), "deer hide", "You need something sharp")
        self.give("tools.StoneKnife", "stone knife")
        self.call(CmdTan(), "deer hide", "You need a fire")
        self.call(CmdTan(), "", "Tan what?")

    def test_a_raw_hide_makes_no_clothes_a_tanned_one_does(self):
        hide = self.hide()
        self.give("tools.StoneKnife", "stone knife")
        self.lay("tools.Cord", "cord")
        self.fire()
        self.call(CmdMake(), "boots", "You need tanned hide")
        self.call(CmdTan(), "deer hide", "You start tanning deer hide.")
        self.finish()
        self.assertEqual(hide.key, "tanned deer hide")
        self.call(CmdTan(), "tanned", "That hide is tanned already.")
        self.make("boots")
        self.assertEqual(hide.units, 3)
        self.assertAlmostEqual(hide.weight.value, 4000 * 0.6 * 3 / 5)
        boots = next(obj for obj in (*self.char1.contents, *self.plains.contents) if obj.key == "hide boots")
        before = self.char1.thermal.clothing
        boots.move_to(self.char1, quiet=True)
        self.char1.equipment.add(boots)
        self.assertGreater(self.char1.thermal.clothing, before)

    def test_every_piece_of_hide_clothing_can_be_worn(self):
        self.char1.move_to(self.room1, quiet=True)
        for name in ("mittens", "hood", "boots", "trousers", "coat"):
            recipe = find_recipe(name)
            item = create_object(recipe.typeclass, key=recipe.key, location=self.char1)
            self.char1.equipment.add(item)
        self.assertEqual(len(self.char1.equipment.all), 5)

    def test_butchering_gives_a_hide(self):
        self.give("tools.StoneKnife", "stone knife")
        carcass = self.lay("tools.Carcass", "dead deer")
        carcass.species = "deer"
        self.char1.actions.start(hunting.Butcher, carcass_id=carcass.id)
        self.finish()
        self.assertEqual(self.named("deer hide")[0].units, 5)


class TestShooting(CraftsTestCase):
    def test_a_bow_is_no_use_without_arrows(self):
        self.give("tools.Bow", "bow")
        self.call(CmdHunt(), "", "You need something to hunt with")
        self.give("tools.Arrow", "arrow")
        self.assertEqual(hunting.weapon_in_hand(self.char1).key, "bow")

    def test_arrows_get_lost(self):
        bow, arrow = self.give("tools.Bow", "bow"), self.give("tools.Arrow", "arrow")
        with patch("world.creatures.hunting.random.random", return_value=0.9):
            hunting.spend_ammunition(self.char1, bow)
        self.assertIsNotNone(arrow.pk)
        with patch("world.creatures.hunting.random.random", return_value=0.1):
            hunting.spend_ammunition(self.char1, bow)
        self.assertIsNone(arrow.pk)

    def throw(self, args, luck):
        with patch("world.creatures.hunting.random.random", return_value=luck):
            return self.call(CmdThrow(), args)

    def test_throwing_a_spear_at_a_deer(self):
        self.give("tools.Spear", "spear")
        wildlife.spawn(self.plains, "deer", self.char1, wary=False)
        told = self.throw("spear at deer", 0.0)
        self.assertIn("You throw a spear at deer.", told)
        self.assertIn("You bring down deer.", told)
        self.assertTrue(self.named("dead deer"))
        self.assertTrue(self.named("spear"))

    def test_a_miss_scares_it_off(self):
        self.give("tools.Spear", "spear")
        deer = wildlife.spawn(self.plains, "deer", self.char1, wary=False)
        self.assertIn("You miss.", self.throw("spear at deer", 0.99))
        self.assertTrue(deer.actions.busy)

    def test_a_stone_hardly_hurts_a_deer(self):
        self.give("tools.Stone", "stone")
        wildlife.spawn(self.plains, "deer", self.char1, wary=False)
        self.assertIn("hardly hurt", self.throw("stone at deer", 0.0))

    def test_not_at_people(self):
        self.give("tools.Stone", "stone")
        self.char2.move_to(self.plains, quiet=True)
        self.assertIn("You wouldn't throw things at that.", self.throw("stone at Char2", 0.0))

    def test_at_a_wolf(self):
        self.give("tools.Spear", "spear")
        wolf = bring(self.plains, "wolf", self.char1, count=1)
        proximity.catch_sight_of(self.char1, wolf)
        self.throw("spear at wolf", 0.0)
        self.assertTrue(not predators_in(self.plains) or wolf.injuries.is_hurt)


class TestChopping(CraftsTestCase):
    def test_needs_trees_and_an_axe(self):
        self.call(CmdChop(), "", "There are no trees here to cut.")
        with patch.object(type(self.plains), "biome", get_biome("forest")):
            self.call(CmdChop(), "", "You need an axe")
            self.give("tools.StoneAxe", "stone axe")
            self.call(CmdChop(), "", "You start chopping wood.")
            self.finish()
        self.assertEqual(len(self.named("firewood")), 6)
