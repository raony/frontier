"""The weather, what it does to places and people, and what is told about it."""

import unittest
from statistics import mean
from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaCommandTest, EvenniaTest

from world.climate import watch, weather
from world.climate.commands import CmdSetWeather, CmdWeather
from world.climate.weather import Weather
from world.gameclock import GameDateTime
from world.geography.biomes import get_biome
from world.geography.lattice import Hex, region_center
from world.geography.places import connect, ensure_area
from world.geography.worldmap import seed_starter_map
from world.light.build import BuildFire
from world.temperature.thermal import STILL_AIR, air_layer, wind_on

HERE = Hex(2, 1)
PLAINS, MOUNTAINS, FOREST = Hex(0, 0), Hex(0, -1), Hex(1, -1)


def through(month, biome="plains"):
    land = get_biome(biome)
    return [
        weather.natural_weather(HERE, land, GameDateTime(1 + year, month, day, hour, 0, 0))
        for year in range(2)
        for day in range(1, 31, 2)
        for hour in range(0, 24, 4)
    ]


class TestNaturalWeather(unittest.TestCase):
    def test_the_same_time_and_place_have_the_same_weather(self):
        at = GameDateTime(1, 2, 3, 4, 0, 0)
        plains = get_biome("plains")
        self.assertEqual(weather.natural_weather(HERE, plains, at), weather.natural_weather(HERE, plains, at))

    def test_it_changes_smoothly(self):
        plains = get_biome("plains")
        for minute in range(0, 60, 10):
            before = weather.natural_weather(HERE, plains, GameDateTime(1, 2, 3, 4, minute, 0))
            after = weather.natural_weather(HERE, plains, GameDateTime(1, 2, 3, 4, minute + 5, 0))
            self.assertLess(abs(after.temperature - before.temperature), 1.5)
            self.assertLess(abs(after.rain - before.rain), 1.0)

    def test_summer_is_warm_and_winter_cold(self):
        summer, winter = (mean(w.temperature for w in through(month)) for month in (5, 11))
        self.assertGreater(summer, 18)
        self.assertLess(winter, 6)

    def test_it_rains_some_of_the_time_and_snows_in_the_cold(self):
        spring = through(2)
        self.assertTrue(0.03 < mean(w.falling for w in spring) < 0.35)
        self.assertTrue(any(w.snowing for w in through(11, "mountains")))
        self.assertFalse(any(w.snowing for w in through(5)))

    def test_snow_lies_in_the_winter_mountains_not_on_summer_plains(self):
        with patch("world.climate.weather.held", return_value=None):
            self.assertGreater(weather.snow_depth(HERE, get_biome("mountains"), GameDateTime(1, 11, 15, 0, 0, 0)), 5)
            self.assertEqual(weather.snow_depth(HERE, get_biome("plains"), GameDateTime(1, 5, 15, 0, 0, 0)), 0)


class TestWords(unittest.TestCase):
    def test_the_sky(self):
        self.assertEqual(weather.describe_sky(Weather()), "The sky is clear.")
        self.assertEqual(weather.describe_sky(Weather(1.0, 3.0, 10.0)), "It is raining. It is windy.")
        self.assertEqual(weather.describe_sky(Weather(1.0, 3.0, 2.0, -3.0)), "It is snowing.")
        self.assertEqual(weather.describe_sky(Weather(1.0, 8.0, 15.0)), "A thunderstorm rages. A gale is blowing.")

    def test_changes(self):
        dry, wet, pouring = Weather(), Weather(1.0, 3.0), Weather(1.0, 8.0)
        self.assertEqual(weather.describe_change(dry, wet), "It starts to rain.")
        self.assertEqual(weather.describe_change(wet, dry), "The rain stops.")
        self.assertEqual(weather.describe_change(pouring, wet), "The rain eases.")
        self.assertEqual(weather.describe_change(wet, pouring), "Thunder rolls, and a storm breaks over the land.")
        self.assertEqual(weather.describe_change(wet, Weather(1.0, 3.0, 2.0, 0.0)), "The rain turns to snow.")
        self.assertIsNone(weather.describe_change(dry, dry))
        self.assertEqual(weather.describe_change(dry, Weather(wind=10)), "The wind picks up.")


class OutInTheLand(EvenniaTest):
    def setUp(self):
        super().setUp()
        seed_starter_map()
        self.addCleanup(weather.hold, None)
        weather.hold("clear")
        clock = patch("world.gameclock.now", return_value=GameDateTime(1, 5, 1, 12, 0, 0))
        clock.start()
        self.addCleanup(clock.stop)
        self.plains = ensure_area(region_center(PLAINS))
        self.person = create_object("world.living.people.Person", key="walker", location=self.plains)

    def look(self):
        return self.plains.return_appearance(self.person)


class TestPlaces(OutInTheLand):
    def test_the_land_has_the_air_of_the_season(self):
        self.assertGreater(self.plains.air, 18)
        with patch("world.gameclock.now", return_value=GameDateTime(1, 11, 1, 3, 0, 0)):
            self.assertLess(self.plains.air, 5)

    def test_look_tells_the_weather(self):
        self.assertIn("The sky is clear.", self.look())
        weather.hold("rain")
        self.assertIn("It is raining.", self.look())

    def test_builders_can_fix_the_air(self):
        self.plains.air = -7
        self.assertEqual(self.plains.air, -7)
        self.plains.air = None
        self.assertGreater(self.plains.air, 10)

    def test_trees_and_overhangs_keep_some_rain_off(self):
        weather.hold("storm")
        forest = ensure_area(region_center(FOREST))
        self.assertLess(forest.weather.rain, self.plains.weather.rain)
        overhang = create_object("world.geography.places.OutdoorLocalPlace", key="Overhang")
        overhang.parent_id, overhang.kind_key = ensure_area(region_center(Hex(1, -2))).id, "overhang"
        self.assertEqual(overhang.weather.rain, 0)
        self.assertGreater(overhang.weather.wind, 0)

    def test_clouds_dim_the_light(self):
        clear = self.plains.light.level
        weather.hold("storm")
        self.assertLess(self.plains.light.level, clear)

    def test_snow_slows_the_way(self):
        way = connect(self.plains, ensure_area(region_center(PLAINS) + Hex(0, 1)))
        dry, effort = way.travel_seconds(self.person), way.effort
        with patch("world.climate.outdoors.snow_depth", return_value=20):
            self.assertAlmostEqual(way.travel_seconds(self.person), dry * 1.5)
            self.assertAlmostEqual(way.effort, effort * 1.5)


class TestBodies(OutInTheLand):
    def test_wind_thins_the_air_around_you(self):
        self.assertEqual(air_layer(0), STILL_AIR)
        self.assertLess(air_layer(10), air_layer(3))

    def test_wind_chills(self):
        self.plains.air = 5
        calm = self.person.thermal.balance().least_lost
        weather.hold("windy")
        self.assertGreater(wind_on(self.person), 9)
        self.assertGreater(self.person.thermal.balance().least_lost, calm)

    def test_the_sun_warms(self):
        thermal = self.person.thermal
        self.assertGreater(thermal.felt_air, thermal.ambient)
        weather.hold("cloudy")
        self.assertLess(thermal.felt_air - thermal.ambient, 1)

    def test_only_a_fire_you_are_by_warms_you(self):
        from world.geography import proximity

        fire = create_object("typeclasses.light.Campfire", key="campfire", location=self.plains)
        fire.kindle(3600)
        before = self.person.thermal.ambient
        proximity.approach(self.person, fire)
        self.assertAlmostEqual(self.person.thermal.ambient, before + fire.heat)


class TestRainAndFire(OutInTheLand):
    def fire(self):
        fire = create_object("typeclasses.light.Campfire", key="campfire", location=self.plains)
        fire.kindle(3600)
        return fire

    def test_a_downpour_puts_out_an_open_fire(self):
        fire = self.fire()
        weather.hold("rain")
        watch.rain_on_fires()
        self.assertTrue(fire.light.is_lit)
        weather.hold("storm")
        watch.rain_on_fires()
        self.assertFalse(fire.light.is_lit)
        self.assertGreater(fire.light.fuel, 0)

    def test_no_building_a_fire_in_the_rain(self):
        from world.actions import ActionFailed

        create_object("typeclasses.light.Firewood", key="firewood", location=self.person)
        create_object("typeclasses.light.Tinderbox", key="tinderbox", location=self.person)
        weather.hold("rain")
        with self.assertRaisesRegex(ActionFailed, "drowns every spark"):
            self.person.actions.start(BuildFire)


class TestTelling(OutInTheLand):
    def test_people_are_told_when_it_turns(self):
        with patch.object(self.person, "msg") as msg:
            watch.tell(self.person)
            msg.assert_not_called()
            weather.hold("rain")
            watch.tell(self.person)
            msg.assert_called_once_with("It starts to rain.")
            watch.tell(self.person)
            msg.assert_called_once()

    def test_not_asleep_nor_after_moving(self):
        watch.tell(self.person)
        weather.hold("rain")
        self.person.ndb.weather_seen = (0, Weather())
        with patch.object(self.person, "msg") as msg:
            watch.tell(self.person)
            msg.assert_not_called()


class TestCommands(EvenniaCommandTest):
    def setUp(self):
        super().setUp()
        self.addCleanup(weather.hold, None)

    def test_hold_and_free(self):
        self.call(CmdSetWeather(), "storm", "The weather is held at 'storm'.")
        self.assertEqual(weather.held(), "storm")
        self.call(CmdSetWeather(), "hail", "Usage")
        self.call(CmdSetWeather(), "free", "The weather is free to change.")
        self.assertIsNone(weather.held())

    def test_indoors(self):
        self.call(CmdWeather(), "", "You can't tell the weather from here.")
