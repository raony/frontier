"""Remembering fresh water, and going for it when the skins run dry at a long task."""

from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaTest

from commands.forage import Forage
from world import gameclock
from world.geography import proximity
from world.geography.fetch_water import FetchWater
from world.geography.lattice import Hex
from world.geography.memory import known_water, nearest_water
from world.geography.places import connect, ensure_area
from world.geography.search import Search
from world.geography.tests.daylight import keep_daylight
from world.geography.worldmap import seed_starter_map
from world.living import selfcare


class FetchWaterCase(EvenniaTest):
    def setUp(self):
        super().setUp()
        keep_daylight(self)
        seed_starter_map()
        self.home = ensure_area(Hex(0, 0))
        self.north = ensure_area(Hex(0, -1))
        self.alice = create_object("world.living.people.Person", key="alice", location=self.home)
        self.alice.stop_metabolism()
        self.skin = create_object("world.physical.liquid.Waterskin", key="waterskin", location=self.alice)

    def spring(self, area):
        return create_object("world.physical.liquid.WaterSource", key="spring", location=area)

    def walk(self, destination):
        connect(self.alice.location, destination).at_traverse(self.alice, destination)

    def work(self, action=Forage, hours=10, **attributes):
        return self.alice.actions.start(action, until=gameclock.now_seconds() + hours * 3600, **attributes)

    def finish_trip(self, limit=12):
        for _ in range(limit):
            action = self.alice.actions.current
            if not isinstance(action, FetchWater):
                return action
            action.finish_step()
        self.fail("the trip never ended")


class TestKnownWater(FetchWaterCase):
    def test_walking_into_an_area_with_water_you_remember_it(self):
        spring = self.spring(self.north)
        self.assertIsNone(nearest_water(self.alice))
        self.walk(self.north)
        self.walk(self.home)
        source, path, minutes = nearest_water(self.alice)
        self.assertEqual((source, path), (spring, [self.north.id]))
        self.assertGreater(minutes, 0)

    def test_in_the_dark_you_miss_it(self):
        self.spring(self.north)
        with patch("world.gameclock.sunlight_level", return_value=0):
            self.walk(self.north)
        self.assertEqual(known_water(self.alice), {})

    def test_dried_up_water_is_no_use(self):
        spring = self.spring(self.north)
        self.walk(self.north)
        spring.delete()
        self.assertIsNone(nearest_water(self.alice))


class TestFetchingWater(FetchWaterCase):
    def setUp(self):
        super().setUp()
        self.water = self.spring(self.north)
        self.walk(self.north)
        self.walk(self.home)

    def test_there_and_back_then_on_with_the_work(self):
        until = self.work(Search, looking_for="firewood").until
        log = create_object("typeclasses.light.Firewood", key="firewood", location=self.home)
        proximity.join([log], self.alice)
        self.alice.thirst.value = 1500
        selfcare.look_after(self.alice)
        self.assertIsInstance(self.alice.actions.current, FetchWater)
        action = self.finish_trip()
        self.assertIsInstance(action, Search)
        self.assertEqual((action.until, action.looking_for), (until, "firewood"))
        self.assertEqual(self.alice.location, self.home)
        self.assertTrue(proximity.together(self.alice, log))
        self.assertTrue(self.skin.is_full)
        self.assertEqual(self.alice.thirst.label, "quenched")

    def test_with_water_in_the_skin_there_is_no_need(self):
        water = create_object("world.physical.liquid.Water", key="water", location=self.skin)
        water.weight.value = 1000
        self.work()
        self.alice.thirst.value = 900
        selfcare.look_after(self.alice)
        self.assertIsInstance(self.alice.actions.current, Forage)

    def test_only_from_a_long_task(self):
        self.alice.thirst.value = 1500
        selfcare.look_after(self.alice)
        self.assertIsNone(self.alice.actions.current)

    def test_too_far_to_go(self):
        self.work()
        self.alice.thirst.value = 1500
        with patch("world.geography.fetch_water.FARTHEST_MINUTES", 1):
            selfcare.look_after(self.alice)
        self.assertIsInstance(self.alice.actions.current, Forage)

    def test_stopping_the_trip_forgets_the_work(self):
        self.work()
        self.alice.thirst.value = 1500
        selfcare.look_after(self.alice)
        self.alice.actions.interrupt()
        self.assertIsNone(self.alice.actions.current)

    def test_out_of_time_when_you_get_back(self):
        self.work()
        self.alice.thirst.value = 1500
        selfcare.look_after(self.alice)
        with patch("world.gameclock.now_seconds", return_value=gameclock.now_seconds() + 11 * 3600):
            self.assertIsNone(self.finish_trip())
        self.assertEqual(self.alice.location, self.home)

    def test_by_the_water_you_drink_and_fill_up(self):
        self.walk(self.north)
        proximity.approach(self.alice, self.water)
        self.alice.thirst.value = 1500
        selfcare.look_after(self.alice)
        self.assertTrue(self.skin.is_full)
        self.assertEqual(self.alice.thirst.label, "quenched")
