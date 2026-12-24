"""Looking for game, stalking, striking, butchering, and the tools for it."""

from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaCommandTest

from commands.hunting import CmdButcher, CmdHunt, CmdMake, CmdSetSnare, CmdStalk
from world import gameclock
from world.creatures import hunting, snares, wildlife
from world.geography import proximity
from world.geography.lattice import Hex, region_center
from world.geography.places import ensure_area
from world.geography.tests.daylight import keep_daylight
from world.geography.worldmap import region_tile, seed_starter_map

REGION = Hex(0, 0)


class HuntingTestCase(EvenniaCommandTest):
    character_typeclass = "typeclasses.characters.Character"

    def setUp(self):
        super().setUp()
        keep_daylight(self)
        seed_starter_map()
        self.plains = ensure_area(region_center(REGION))
        self.char1.stop_metabolism()
        self.char1.move_to(self.plains, quiet=True)

    def give(self, typeclass, key):
        obj = create_object(f"typeclasses.{typeclass}", key=key, location=self.plains)
        obj.move_to(self.char1, quiet=True)
        return obj

    def named(self, key):
        return [obj for obj in self.plains.contents if obj.key == key]

    def step(self, find=0.0, notice=0.99, strike=0.0):
        """Finish the current step with loaded dice; return what the hunter was told."""
        with (
            patch("world.actions.seek.random", return_value=find),
            patch("world.geography.proximity.random.random", return_value=notice),
            patch("world.creatures.hunting.random.random", side_effect=[notice, strike, strike, strike]),
            patch.object(self.char1, "msg") as msg,
        ):
            self.char1.actions.current.finish_step()
        return " ".join(str(call.args[0] if call.args else call.kwargs.get("text")) for call in msg.call_args_list)


class TestHunt(HuntingTestCase):
    def test_needs_a_weapon(self):
        self.call(CmdHunt(), "", "You need something to hunt with")

    def test_needs_light(self):
        self.give("tools.Spear", "spear")
        with patch("world.geography.proximity.can_look", return_value=False):
            self.call(CmdHunt(), "", "It's too dark to hunt.")

    def test_not_indoors(self):
        self.give("tools.Spear", "spear")
        self.char1.move_to(self.room1, quiet=True)
        self.call(CmdHunt(), "", "There is no game to hunt here.")

    def test_a_spear_brings_down_a_deer(self):
        self.give("tools.Spear", "spear")
        self.call(CmdHunt(), "")
        self.step()
        action = self.char1.actions.current
        self.assertEqual(action.quarry.key, "deer")
        told = self.step()
        self.assertIn("You bring down deer.", told)
        carcass = self.named("dead deer")[0]
        self.assertTrue(proximity.together(self.char1, carcass))
        self.assertEqual(carcass.weight.value, 70000)
        self.assertFalse(self.named("deer"))
        self.assertIsNone(self.char1.actions.current)
        self.assertGreater(self.char1.get_skill_value("hunting"), 0)

    def test_a_stone_is_only_good_for_small_game(self):
        self.give("tools.Stone", "stone")
        self.call(CmdHunt(), "")
        self.step()
        self.assertEqual(self.char1.actions.current.quarry.key, "hare")

    def test_a_miss_scares_it_away(self):
        self.give("tools.Spear", "spear")
        self.call(CmdHunt(), "")
        self.step()
        told = self.step(strike=0.99)
        self.assertIn("miss", told)
        self.assertFalse(self.named("dead deer"))

    def test_it_may_notice_the_hunter(self):
        self.give("tools.Spear", "spear")
        self.call(CmdHunt(), "")
        self.step()
        self.assertIn("noticed you", self.step(notice=0.0))

    def test_hunting_on_packs_small_game_and_stops_at_a_big_kill(self):
        pack = self.give("objects.Backpack", "backpack")
        self.char1.equipment.add(pack)
        self.give("tools.Stone", "stone")
        self.call(CmdHunt(), "4h")
        self.step()
        self.step()
        self.assertEqual([obj.key for obj in pack.contents], ["dead hare"])
        self.assertIsNotNone(self.char1.actions.current)
        self.give("tools.Spear", "spear")
        self.step()
        self.step()
        self.assertTrue(self.named("dead deer"))
        self.assertIsNone(self.char1.actions.current)

    def test_skill_and_care_hide_the_hunter(self):
        self.assertEqual(self.char1.concealment, 1.0)
        self.give("tools.Spear", "spear")
        self.call(CmdHunt(), "")
        clumsy = self.char1.concealment
        self.char1.set_skill_value("hunting", 3)
        self.assertLess(clumsy, 1.0)
        self.assertLess(self.char1.concealment, clumsy)

    def test_stalking_an_animal_in_sight(self):
        hare = create_object("world.creatures.animals.Hare", key="hare")
        hare.move_to(self.plains, quiet=True, move_type="unaware")
        proximity.catch_sight_of(self.char1, hare)
        self.call(CmdStalk(), "hare", "You start creeping up on hare.")
        self.step()
        self.assertTrue(proximity.together(self.char1, hare))


class TestDepletion(HuntingTestCase):
    def test_kills_thin_the_game_and_it_grows_back(self):
        tile = region_tile(REGION)
        small, big = wildlife.region_game(REGION)
        for _ in range(5):
            wildlife.take_game(REGION, wildlife.SMALL)
        self.assertAlmostEqual(wildlife.region_game(REGION)[0], small * 0.75, places=2)
        self.assertEqual(wildlife.region_game(REGION)[1], big)
        later = gameclock.now_seconds() + 20 * 86400
        with patch("world.creatures.wildlife.gameclock.now_seconds", return_value=later):
            self.assertAlmostEqual(wildlife.region_game(REGION)[0], small, places=2)
        self.assertIsNotNone(tile)


class TestSnares(HuntingTestCase):
    def set_one(self):
        create_object("world.creatures.snares.Snare", key="snare", location=self.plains).move_to(self.char1, quiet=True)
        self.call(CmdSetSnare(), "", "You start setting a snare.", cmdstring="set snare")
        self.char1.actions.current.finish_step()
        return snares.snares_in(self.plains)[-1]

    def test_from_fibres_to_a_snare(self):
        self.give("tools.Fibres", "bundle of fibres")
        self.call(CmdMake(), "cord", "You start making a cord.")
        self.char1.actions.current.finish_step()
        self.call(CmdMake(), "snare", "You start making a snare.")
        self.char1.actions.current.finish_step()
        self.assertTrue(any(isinstance(item, snares.Snare) for item in self.char1.held_items.all))

    def test_nothing_to_set(self):
        self.call(CmdSetSnare(), "", "You have no snare to set.", cmdstring="set snare")

    def test_a_set_snare_catches_over_time(self):
        snare = self.set_one()
        self.assertTrue(snare.is_set)
        self.assertTrue(proximity.together(self.char1, snare))
        self.assertEqual(snares.catch_chance(snare, 0), 0)
        self.assertGreater(snares.catch_chance(snare, 48), snares.catch_chance(snare, 8))
        with patch("world.creatures.snares.random.random", return_value=0.99):
            self.call(CmdSetSnare(), "", "The snare is empty.", cmdstring="check snares")
        snare.set_at -= 24 * 3600
        with patch("world.creatures.snares.random.random", return_value=0.0):
            self.call(CmdSetSnare(), "", "You find dead hare in a snare.", cmdstring="check snares")
        self.assertTrue(proximity.together(self.char1, self.named("dead hare")[0]))
        self.assertTrue(snare.is_set)

    def test_skill_helps_and_crowding_does_not(self):
        snare = self.set_one()
        alone = snares.catch_chance(snare, 8)
        self.set_one()
        self.assertLess(snares.catch_chance(snare, 8), alone)
        snare.setter_skill = 3
        self.assertGreater(snares.catch_chance(snare, 8), alone)

    def test_picked_up_it_is_no_longer_set(self):
        snare = self.set_one()
        snare.move_to(self.char1, quiet=True)
        self.assertFalse(snare.is_set)

    def test_far_from_it(self):
        self.set_one()
        proximity.step_away(self.char1)
        self.call(CmdSetSnare(), "", "The snare is too far away.", cmdstring="check snares")


class TestButcherAndMake(HuntingTestCase):
    def carcass(self, species):
        animal = create_object(wildlife.GAME[species], key=species)
        animal.move_to(self.plains, quiet=True, move_type="unaware")
        carcass = hunting.make_carcass(animal)
        proximity.approach(self.char1, carcass)
        return carcass

    def test_butchering_needs_a_blade(self):
        self.carcass("hare")
        self.call(CmdButcher(), "hare", "You need something sharp")

    def test_a_hare_gives_meat_and_a_skin(self):
        self.carcass("hare")
        self.give("tools.StoneKnife", "stone knife")
        self.call(CmdButcher(), "hare", "You start butchering dead hare.")
        self.char1.actions.current.finish_step()
        meat = self.named("raw hare meat")
        self.assertEqual(len(meat), 3)
        self.assertEqual(meat[0].food.calories, 600)
        self.assertEqual(meat[0].weight.value, 500)
        self.assertTrue(proximity.together(self.char1, meat[0]))
        self.assertTrue(self.named("hare skin"))
        self.assertFalse(self.named("dead hare"))

    def test_from_a_stone_to_a_knife_to_a_spear(self):
        self.call(CmdMake(), "spear", "You need a piece of firewood to make a spear.")
        self.give("light.Firewood", "firewood")
        self.call(CmdMake(), "spear", "You need something sharp to make a spear.")
        stone = self.give("tools.Stone", "stone")
        self.call(CmdMake(), "knife", "You start making a stone knife.")
        self.char1.actions.current.finish_step()
        self.assertIsNone(stone.pk)
        self.call(CmdMake(), "a spear", "You start making a spear.")
        self.char1.actions.current.finish_step()
        self.assertIn("spear", [item.key for item in self.char1.held_items.all])

    def test_make_lists_what_can_be_made(self):
        shown = self.call(CmdMake(), "")
        self.assertIn("stone knife: a stone", shown)
        self.call(CmdMake(), "castle", "You don't know how to make that.")
