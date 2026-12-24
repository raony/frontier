from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaTest

from commands.forage import Forage
from world.geography import forage
from world.geography.lattice import Hex, region_center
from world.geography.places import ensure_area
from world.geography.tests.daylight import keep_daylight
from world.geography.worldmap import region_tile, seed_starter_map

PLAINS = Hex(0, 0)
FOREST = Hex(1, -1)
MOUNTAINS = Hex(0, -1)
BEACH = Hex(-1, 1)


class LandForageTestCase(EvenniaTest):
    def setUp(self):
        super().setUp()
        keep_daylight(self)
        seed_starter_map()
        self.clock = 0.0
        patcher = patch("world.geography.forage.game_seconds", side_effect=lambda: self.clock)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.plains = ensure_area(region_center(PLAINS))
        self.alice = create_object("world.living.people.Person", key="alice", location=self.plains)

    def land(self, region):
        return ensure_area(region_center(region)).land_forage

    def forage(self, roll=0.0):
        action = self.alice.actions.start(Forage)
        with patch("world.actions.seek.random", return_value=roll), patch.object(self.alice, "msg") as msg:
            action.finish_step()
        return " ".join(str(call.args[0] if call.args else call.kwargs.get("text")) for call in msg.call_args_list)


class TestLandForage(LandForageTestCase):
    def test_richness_follows_the_region(self):
        self.assertEqual(self.land(FOREST).quality, 3)
        self.assertEqual(self.land(PLAINS).quality, 2)
        self.assertEqual(self.land(MOUNTAINS).quality, 1)
        self.assertGreater(self.land(FOREST).capacity, self.land(MOUNTAINS).capacity)

    def test_a_region_can_be_made_richer_or_barren(self):
        region_tile(PLAINS).db.forage_quality = 3.0
        self.assertEqual(self.land(PLAINS).quality, 3)
        region_tile(PLAINS).db.forage_quality = 0.0
        self.assertFalse(self.land(PLAINS).edible)

    def test_taking_wears_it_down_and_it_grows_back(self):
        land = self.land(PLAINS)
        full = land.left
        land.take()
        land.take()
        self.assertEqual(land.left, full - 2)
        self.clock = forage.REGROWTH_GAME_HOURS * 3600
        self.assertEqual(land.left, full)

    def test_picked_clean(self):
        land = self.land(MOUNTAINS)
        for _ in range(int(land.capacity)):
            land.take()
        self.assertTrue(land.is_depleted)


class TestForagingTheLand(LandForageTestCase):
    def test_finds_what_the_land_yields(self):
        told = self.forage()
        self.assertRegex(told, r"You find (wild berries|wild onions|wild greens)")
        food = self.alice.contents[0]
        self.assertIn(food.key, ("wild berries", "wild onions", "wild greens"))
        self.assertEqual(self.plains.land_forage.used, 1)

    def test_bad_luck(self):
        self.assertIn("You search around but find nothing this time.", self.forage(roll=0.99))
        self.assertEqual(self.plains.land_forage.used, 0)

    def test_barren_land(self):
        region_tile(PLAINS).db.forage_quality = 0.0
        self.assertIn("You find nothing edible here.", self.forage())

    def test_picked_clean_until_it_grows_back(self):
        land = self.plains.land_forage
        for _ in range(int(land.capacity)):
            land.take()
        self.assertIn("The area has been picked clean; give it time to grow back.", self.forage())
        self.clock = forage.REGROWTH_GAME_HOURS * 3600
        self.assertIn("You find", self.forage())

    def test_a_placed_resource_comes_first(self):
        bush = create_object("typeclasses.resources.Resource", key="bush", location=self.plains)
        bush.db.yields = "blackberries"
        self.assertIn("You find blackberries", self.forage())
        self.assertEqual(self.plains.land_forage.used, 0)
