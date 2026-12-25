from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaCommandTest, EvenniaTest

from world.equipment.stacking import unpacked
from world.geography import proximity
from world.geography.commands import CmdSearch
from world.geography.finds import FirewoodFind, WaterFind, water_sources_in
from world.geography.lattice import Hex, region_center
from world.geography.places import ensure_area
from world.geography.search import Search
from world.geography.tests.daylight import keep_daylight
from world.geography.worldmap import region_tile, seed_starter_map, water_quality

PLAINS = Hex(0, 0)
FORD = Hex(-1, 0)
FOREST = Hex(1, -1)
BEACH = Hex(-1, 1)


class FindsTestCase(EvenniaTest):
    def setUp(self):
        super().setUp()
        keep_daylight(self)
        seed_starter_map()
        self.plains = ensure_area(region_center(PLAINS))
        self.alice = create_object("world.living.people.Person", key="alice", location=self.plains)

    def search(self, looking_for, roll=0.0, choice=None):
        action = self.alice.actions.start(Search, looking_for=looking_for)
        patches = [patch("world.actions.seek.random", return_value=roll), patch.object(self.alice, "msg")]
        if choice is not None:
            patches.append(patch("world.geography.finds.random.randint", return_value=choice))
        with patches[0], patches[1] as msg:
            if choice is not None:
                with patches[2]:
                    action.finish_step()
            else:
                action.finish_step()
        return " ".join(str(call.args[0] if call.args else call.kwargs.get("text")) for call in msg.call_args_list)

    def firewood(self, where=None):
        where = where or self.alice
        return [obj for obj in unpacked(where.contents) if obj.tags.has("firewood", category="light")]


class TestFirewood(FindsTestCase):
    def test_gathering_firewood(self):
        told = self.search("firewood", choice=1)
        self.assertIn("You gather a piece of firewood.", told)
        self.assertEqual(len(self.firewood()), 1)
        self.assertAlmostEqual(self.plains.land_wood.used, 1, places=3)

    def test_an_armful_fills_the_hands_and_the_rest_goes_at_your_feet(self):
        self.plains.attributes.remove("used", category="wood")
        region_tile(PLAINS).db.wood_quality = 3.0
        self.alice.grasp_volume = 2500
        told = self.search("wood", choice=3)
        self.assertIn("You gather 3 pieces of firewood.", told)
        self.assertIn("pile the rest at your feet", told)
        self.assertEqual(len(self.firewood()), 2)
        on_ground = self.firewood(self.plains)
        self.assertEqual(len(on_ground), 1)
        self.assertTrue(proximity.together(self.alice, on_ground[0]))

    def test_richer_woods_are_easier(self):
        forest = ensure_area(region_center(FOREST))
        self.assertGreater(FirewoodFind(forest).chance(self.alice), FirewoodFind(self.plains).chance(self.alice))

    def test_picked_clean(self):
        land = self.plains.land_wood
        land.take(land.capacity)
        self.assertIn("There's no deadwood left lying about here; give it time.", self.search("firewood"))

    def test_can_be_felt_for_in_the_dark_but_harder(self):
        self.assertEqual(FirewoodFind(self.plains).chance(self.alice, dark=True), FirewoodFind(self.plains).chance(self.alice) / 2)
        self.alice.vision.disable()
        self.assertIn("You gather", self.search("firewood", choice=1))

    def test_lost_things_need_light(self):
        self.alice.vision.disable()
        with self.assertRaises(Exception) as raised:
            self.alice.actions.start(Search, looking_for="stick")
        self.assertIn("too dark", str(raised.exception))


class TestWater(FindsTestCase):
    def test_water_follows_the_land_and_its_feature(self):
        self.assertEqual(water_quality(PLAINS), 1.0)
        self.assertEqual(water_quality(FORD), 3.0)
        self.assertLess(water_quality(BEACH), 0.5)

    def test_finding_water_leaves_a_source_for_everyone(self):
        told = self.search("water")
        self.assertIn("You find creek.", told)
        source = water_sources_in(self.plains)[0]
        self.assertTrue(proximity.together(self.alice, source))
        bob = create_object("world.living.people.Person", key="bob", location=self.plains)
        self.assertTrue(source.access(bob, "view"))

    def test_a_source_never_runs_dry(self):
        self.search("water")
        source = water_sources_in(self.plains)[0]
        self.alice.thirst.value = 80
        before = source.weight.value
        drunk = source.drain(4000)
        self.assertEqual(drunk.weight.value, 4000)
        self.assertEqual(source.weight.value, before)
        self.assertIsNot(drunk, source)

    def test_no_fresh_water_on_a_beach(self):
        beach = ensure_area(region_center(BEACH))
        self.alice.move_to(beach, quiet=True)
        self.assertIn("There's no fresh water to be found here.", self.search("water"))

    def test_harder_where_water_is_scarce(self):
        ford = ensure_area(region_center(FORD))
        self.assertGreater(WaterFind(ford).chance(self.alice), WaterFind(self.plains).chance(self.alice))


class TestSearchCommandFinds(EvenniaCommandTest):
    character_typeclass = "world.living.people.Person"

    def setUp(self):
        super().setUp()
        keep_daylight(self)
        seed_starter_map()
        self.area = ensure_area(region_center(PLAINS))
        self.char1.move_to(self.area, quiet=True)

    def test_firewood_in_hand_does_not_stop_you_gathering_more(self):
        create_object("typeclasses.light.Firewood", key="firewood", location=self.char1)
        self.call(CmdSearch(), "for firewood", "You start searching the area for firewood.")

    def test_water_already_found_is_in_sight(self):
        create_object("world.physical.liquid.WaterSource", key="creek", aliases=["water"], location=self.area)
        self.call(CmdSearch(), "for water", "You can see creek from here.")


class TestSearchingForAWhile(EvenniaCommandTest):
    character_typeclass = "typeclasses.characters.Character"

    def setUp(self):
        super().setUp()
        keep_daylight(self)
        seed_starter_map()
        self.forest = ensure_area(region_center(FOREST))
        self.char1.move_to(self.forest, quiet=True, move_type="teleport")
        self.char1.stop_metabolism()
        clock = patch("world.gameclock.now_seconds", return_value=0.0)
        self.now = clock.start()
        self.addCleanup(clock.stop)

    def round(self):
        self.now.return_value += 600
        with patch("world.actions.seek.random", return_value=0.0), patch("world.geography.finds.random.randint", return_value=2):
            self.char1.actions.current.finish_step()

    def test_firewood_piles_up_at_your_feet(self):
        for key in ("stick", "stone"):
            create_object("typeclasses.objects.Item", key=key, location=None).move_to(self.char1, quiet=True)
        self.call(CmdSearch(), "for firewood 20m", "You start searching the area for firewood.|You mean to keep at it")
        self.round()
        self.round()
        self.assertIsNone(self.char1.actions.current)
        pile = [obj for obj in self.forest.contents if obj.tags.has("firewood", category="light")]
        self.assertEqual(len(pile), 4)
        self.assertTrue(all(proximity.together(self.char1, wood) for wood in pile))

    def test_water_found_ends_the_search(self):
        self.call(CmdSearch(), "for water 4h", "You start searching the area for water.")
        self.round()
        self.assertEqual(len(water_sources_in(self.forest)), 1)
        self.assertIsNone(self.char1.actions.current)
