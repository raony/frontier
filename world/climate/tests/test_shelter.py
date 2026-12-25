"""Lean-tos, bedding and sleeping out."""

from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaCommandTest, EvenniaTest

from typeclasses.characters import Character
from world.actions import ActionFailed
from commands.woodwork import CmdBuild
from world.climate import shelter, watch, weather
from world.climate.outdoors import reaching
from world.gameclock import GameDateTime
from world.geography import proximity
from world.geography.lattice import Hex, region_center
from world.geography.places import ensure_area
from world.geography.worldmap import seed_starter_map
from world.woodwork.building import Build
from world.woodwork.standing import wear_down

PLAINS, FOREST = Hex(0, 0), Hex(1, -1)


class CampTestCase(EvenniaTest):
    def setUp(self):
        super().setUp()
        seed_starter_map()
        self.addCleanup(weather.hold, None)
        weather.hold("clear")
        clock = patch("world.gameclock.now", return_value=GameDateTime(1, 2, 1, 23, 0, 0))
        clock.start()
        self.addCleanup(clock.stop)
        self.area = ensure_area(region_center(PLAINS))
        self.person = create_object("world.living.people.Person", key="walker", location=self.area)

    def by_me(self, typeclass, key):
        obj = create_object(typeclass, key=key, location=self.area)
        proximity.join([obj], self.person)
        return obj

    def wood(self, pieces):
        return [self.by_me("typeclasses.light.Firewood", "firewood") for _ in range(pieces)]


class TestShelter(CampTestCase):
    def test_built_out_of_wood(self):
        self.wood(5)
        self.person.actions.start(Build, blueprint_key="lean-to")
        for _half_hour in range(2):
            self.person.actions.current.finish_step()
        self.assertIsNotNone(shelter.shelter_by(self.person))
        self.assertEqual(len([obj for obj in self.area.contents if obj.key == "firewood"]), 1)
        self.assertGreater(self.person.get_skill_value("crafting"), 0)

    def test_needs_enough_wood_less_among_trees(self):
        self.wood(3)
        with self.assertRaisesRegex(ActionFailed, "You need 4 pieces of wood"):
            self.person.actions.start(Build, blueprint_key="lean-to")
        self.person.location = ensure_area(region_center(FOREST))
        with self.assertRaisesRegex(ActionFailed, "You need 2 pieces of wood"):
            self.person.actions.start(Build, blueprint_key="lean-to")

    def test_keeps_the_rain_off_people_and_fires(self):
        self.by_me(shelter.Shelter, "lean-to")
        weather.hold("storm")
        self.assertFalse(watch.drowns(self.person))
        self.assertLess(reaching(self.person).wind, self.area.weather.wind / 2)
        proximity.step_away(self.person)
        self.assertTrue(watch.drowns(self.person))

    def test_falls_apart_in_the_end(self):
        built = self.by_me(shelter.Shelter, "lean-to")
        wear_down()
        self.assertIsNotNone(built.pk)
        built.built_at -= (built.lasts_days + 1) * 86400
        wear_down()
        self.assertIsNone(built.pk)


class TestSleepingOut(CampTestCase):
    def test_bedding_keeps_you_warmer_on_the_ground(self):
        self.person.start_resting()
        bare = self.person.thermal.balance().least_lost
        self.by_me(shelter.Bedding, "heap of dry grass")
        self.assertLess(self.person.thermal.balance().least_lost, bare)

    def test_sleep_is_worse_on_bare_ground_and_in_the_rain(self):
        self.assertEqual(shelter.sleep_quality(self.person), shelter.BARE_GROUND_SLEEP)
        self.by_me(shelter.Bedding, "heap of dry grass")
        self.assertEqual(shelter.sleep_quality(self.person), 1.0)
        weather.hold("rain")
        self.assertEqual(shelter.sleep_quality(self.person), shelter.RAINED_ON_SLEEP)
        self.by_me(shelter.Shelter, "lean-to")
        self.assertEqual(shelter.sleep_quality(self.person), 1.0)
        self.person.location = self.room1
        self.assertEqual(shelter.sleep_quality(self.person), 1.0)

    def test_what_you_owe_goes_down_slower(self):
        self.person.sleep.value = 20
        self.person.tags.add("asleep", category="living_state")
        self.person.sleep.tick(1)
        self.assertAlmostEqual(self.person.sleep.value, 20 - 2.5 * shelter.BARE_GROUND_SLEEP)


class TestCommand(EvenniaCommandTest):
    character_typeclass = Character

    def test_not_indoors(self):
        self.call(CmdBuild(), "shelter", "There is no need for a shelter here.")
