"""Rain, sweat and wet clothes."""

from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaTest

from world.climate import weather
from world.gameclock import GameDateTime
from world.geography import proximity
from world.geography.lattice import Hex, region_center
from world.geography.places import connect, ensure_area
from world.geography.worldmap import seed_starter_map

PLAINS, MARSH, MOUNTAINS = Hex(0, 0), Hex(0, 2), Hex(0, -1)


class WetTestCase(EvenniaTest):
    def setUp(self):
        super().setUp()
        seed_starter_map()
        self.addCleanup(weather.hold, None)
        weather.hold("clear")
        clock = patch("world.gameclock.now", return_value=GameDateTime(1, 2, 1, 12, 0, 0))
        clock.start()
        self.addCleanup(clock.stop)
        self.seconds = 1000.0
        seconds = patch("world.gameclock.now_seconds", side_effect=lambda: self.seconds)
        seconds.start()
        self.addCleanup(seconds.stop)
        self.area = ensure_area(region_center(PLAINS))
        self.person = create_object("world.living.people.Person", key="walker", location=self.area)

    def wear(self, *kinds):
        worn = []
        for kind in kinds:
            item = create_object(f"typeclasses.objects.{kind}", key=kind.lower(), location=self.person)
            self.person.equipment.add(item)
            worn.append(item)
        return worn

    def pass_hours(self, hours):
        for _ in range(int(hours * 6)):
            self.seconds += 600
            self.person.wet.tick(1 / 6)


class TestRain(WetTestCase):
    def test_rain_wets_bare_skin_and_it_dries_soon(self):
        weather.hold("rain")
        self.pass_hours(1)
        self.assertGreater(self.person.wet.value, 0.4)
        weather.hold("clear")
        self.pass_hours(3)
        self.assertEqual(self.person.wet.value, 0)

    def test_the_coat_soaks_before_the_shirt(self):
        shirt, coat = self.wear("Shirt", "Coat")
        weather.hold("rain")
        self.pass_hours(1)
        self.assertGreater(coat.wetness, 0.2)
        self.assertEqual(shirt.wetness, 0)
        self.pass_hours(5)
        self.assertGreater(shirt.wetness, 0.3)

    def test_nothing_gets_wet_indoors(self):
        self.person.location = self.room1
        weather.hold("storm")
        self.pass_hours(2)
        self.assertEqual(self.person.wet.value, 0)

    def test_told_as_it_gets_worse_and_when_dry(self):
        weather.hold("storm")
        with patch.object(self.person, "msg") as msg:
            self.pass_hours(1)
            weather.hold("clear")
            self.pass_hours(4)
        told = [call.args[0] for call in msg.call_args_list]
        self.assertIn("You are soaked to the skin.", told)
        self.assertEqual(told[-1], "You are dry again.")


class TestWetClothes(WetTestCase):
    def test_wet_clothes_keep_less_warmth_wool_more(self):
        shirt, sweater = self.wear("Shirt", "Sweater")
        dry = self.person.thermal.clothing
        shirt.wetness = sweater.wetness = 1.0
        self.assertLess(self.person.thermal.clothing, dry * 0.7)
        self.assertGreater(sweater.warmth / sweater.insulation, shirt.warmth / shirt.insulation)

    def test_being_wet_chills(self):
        self.area.air = 5
        before = self.person.thermal.balance().least_lost
        self.person.wet.skin = 1.0
        self.assertGreater(self.person.thermal.balance().least_lost, before + 100)

    def test_they_say_they_are_wet(self):
        (shirt,) = self.wear("Shirt")
        shirt.wetness = 0.5
        self.assertIn("(wet)", shirt.get_display_name(self.person))
        shirt.wetness = 0.9
        self.assertIn("(soaking wet)", shirt.get_display_name(self.person))

    def test_laid_aside_they_dry_by_themselves(self):
        (shirt,) = self.wear("Shirt")
        shirt.wetness = 1.0
        shirt.location = self.room1
        self.seconds += 10 * 3600
        self.assertAlmostEqual(shirt.wetness, 0.6)

    def test_a_fire_dries_them_fast(self):
        (coat,) = self.wear("Coat")
        coat.wetness = 1.0
        self.pass_hours(1)
        slowly = 1.0 - coat.wetness
        fire = create_object("typeclasses.light.Campfire", key="campfire", location=self.area)
        fire.kindle(36000)
        proximity.approach(self.person, fire)
        coat.wetness = 1.0
        self.pass_hours(1)
        self.assertGreater(1.0 - coat.wetness, 2.5 * slowly)

    def test_sweat_soaks_the_shirt_not_the_coat(self):
        shirt, coat = self.wear("Shirt", "Coat")
        self.person.wet.sweat(600)
        self.assertGreater(shirt.wetness, 0.4)
        self.assertEqual(coat.wetness, 0)


class TestWading(WetTestCase):
    def test_the_marsh_wets_feet_and_legs(self):
        marsh = ensure_area(region_center(MARSH))
        shirt, trousers, shoes = self.wear("Shirt", "Trousers", "FeetItem")
        marsh.at_object_receive(self.person, self.area, move_type="traverse")
        self.assertAlmostEqual(trousers.wetness, 0.5)
        self.assertAlmostEqual(shoes.wetness, 0.5)
        self.assertEqual(shirt.wetness, 0)


class TestAnimals(WetTestCase):
    def test_a_coat_of_fur_sheds_water_and_keeps_its_owner_warm(self):
        dog = create_object("world.creatures.animals.Dog", key="dog", location=self.area)
        self.person.wet.soak(0.8)
        dog.wet.soak(0.8)
        self.assertLess(dog.wet.skin, self.person.wet.skin)
        self.assertLess(dog.thermal.fur, dog.natural_insulation)
