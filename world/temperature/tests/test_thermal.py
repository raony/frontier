from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaTest

from world.equipment.exceptions import AlreadyEquippedError, CoveredError
from world.temperature import NORMAL_CORE, ambient_temperature, describe_air
from world.temperature.thermal import hyperthermia_stage, hypothermia_stage


class ThermalTestCase(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.person = create_object("world.living.people.Person", key="person", location=self.room1)
        self.room = create_object("typeclasses.rooms.Room", key="Cold place")
        self.person.move_to(self.room, quiet=True)

    def wear(self, typeclass, key, **attrs):
        item = create_object(typeclass, key=key, location=self.person)
        for name, value in attrs.items():
            setattr(item, name, value)
        self.person.equipment.add(item)
        return item

    def spend(self, hours, step=1 / 6):
        elapsed = 0.0
        while elapsed < hours - 1e-9 and not self.person.is_dead:
            self.person.metabolism_tick(step)
            elapsed += step


class TestAmbient(ThermalTestCase):
    def test_rooms_have_a_static_temperature(self):
        self.assertEqual(ambient_temperature(self.room), 20.0)
        self.room.temperature = -5
        self.assertEqual(ambient_temperature(self.room), -5)

    def test_a_burning_campfire_warms_the_place(self):
        self.room.temperature = 0
        fire = create_object("typeclasses.light.Campfire", key="campfire", location=self.room)
        self.assertEqual(ambient_temperature(self.room), 0)
        fire.light.add_fuel(3600)
        fire.light.light()
        self.assertEqual(ambient_temperature(self.room), fire.heat)

    def test_air_words(self):
        self.assertEqual(describe_air(-20), "bitterly cold")
        self.assertEqual(describe_air(20), "mild")
        self.assertEqual(describe_air(40), "scorching")


class TestInsulation(ThermalTestCase):
    def test_bare_skin(self):
        self.assertEqual(self.person.thermal.insulation, 0.0)

    def test_clothing_counts_by_the_skin_it_covers(self):
        self.wear("typeclasses.objects.HandsItem", "gloves", insulation=1.0)
        gloves_only = self.person.thermal.insulation
        self.assertAlmostEqual(gloves_only, 0.04)
        self.wear("typeclasses.objects.Coat", "coat", insulation=1.0)
        self.assertAlmostEqual(self.person.thermal.insulation, 0.04 + 0.53)

    def test_layers_add_up(self):
        self.wear("typeclasses.objects.Shirt", "shirt")
        self.wear("typeclasses.objects.Sweater", "sweater")
        self.wear("typeclasses.objects.Coat", "coat")
        local = self.person.thermal.part_insulation()
        self.assertAlmostEqual(local["torso"], 0.3 + 0.9 + 1.6)
        self.assertEqual(local["head"], 0.0)

    def test_fur_insulates_animals(self):
        dog = create_object("world.creatures.animals.Dog", key="dog", location=self.room)
        self.assertGreater(dog.thermal.insulation, 2)


class TestLayers(ThermalTestCase):
    def test_one_item_per_layer(self):
        self.wear("typeclasses.objects.Coat", "coat")
        cloak = create_object("typeclasses.objects.Coat", key="cloak", location=self.person)
        with self.assertRaises(AlreadyEquippedError):
            self.person.equipment.add(cloak)

    def test_put_on_from_the_inside_out(self):
        self.wear("typeclasses.objects.Coat", "coat")
        shirt = create_object("typeclasses.objects.Shirt", key="shirt", location=self.person)
        with self.assertRaises(CoveredError):
            self.person.equipment.add(shirt)

    def test_take_off_from_the_outside_in(self):
        shirt = self.wear("typeclasses.objects.Shirt", "shirt")
        coat = self.wear("typeclasses.objects.Coat", "coat")
        with self.assertRaises(CoveredError):
            self.person.equipment.remove(shirt)
        self.assertTrue(self.person.equipment.remove(coat))
        self.assertTrue(self.person.equipment.remove(shirt))

    def test_warmth_shows_in_the_description(self):
        coat = create_object("typeclasses.objects.Coat", key="coat", location=self.room)
        self.assertIn("It looks very warm.", coat.get_display_desc(self.person))


class TestBodyHeat(ThermalTestCase):
    def test_comfortable_air_keeps_the_core_steady(self):
        self.room.temperature = 26
        self.spend(10)
        self.assertEqual(self.person.thermal.core, NORMAL_CORE)
        self.assertEqual(self.person.thermal.feeling, "comfortable")

    def test_clothes_and_walking_widen_what_is_bearable(self):
        bare = self.person.thermal.band[0]
        self.wear("typeclasses.objects.Coat", "coat")
        dressed = self.person.thermal.band[0]
        self.person.attributes.add("moved_since_tick", True, category="metabolism")
        self.assertLess(dressed, bare)
        self.assertLess(self.person.thermal.band[0], dressed)

    def test_lying_still_feels_colder(self):
        idle = self.person.thermal.comfort
        self.person.start_resting()
        self.assertGreater(self.person.thermal.comfort, idle)

    def test_naked_in_the_cold_slides_into_hypothermia(self):
        self.room.temperature = 0
        self.spend(6)
        self.assertTrue(self.person.health.has("hypothermia"))
        self.assertEqual(self.person.health.stage_of("hypothermia"), 0)
        self.assertGreater(self.person.tiredness.value, 0)
        self.spend(24)
        self.assertTrue(self.person.is_dead)

    def test_warm_clothes_protect_in_the_cold(self):
        self.room.temperature = 0
        self.wear("typeclasses.objects.Shirt", "shirt")
        self.wear("typeclasses.objects.Sweater", "sweater")
        self.wear("typeclasses.objects.Coat", "coat")
        self.wear("typeclasses.objects.Trousers", "trousers", insulation=1.6)
        self.wear("typeclasses.objects.HeadItem", "hat", insulation=1.6)
        self.wear("typeclasses.objects.HandsItem", "mittens", insulation=1.6)
        self.wear("typeclasses.objects.FeetItem", "boots", insulation=1.6)
        self.spend(10)
        self.assertGreater(self.person.thermal.core, 36.5)
        self.assertFalse(self.person.health.has("hypothermia"))

    def test_hypothermia_knocks_out_then_the_fire_brings_you_back(self):
        self.person.thermal.core = 30
        self.assertEqual(self.person.health.stage_of("hypothermia"), 1)
        self.person.thermal.core = 27
        self.assertTrue(self.person.is_unconscious)
        self.room.temperature = 15
        fire = create_object("typeclasses.light.Campfire", key="campfire", location=self.room)
        fire.light.add_fuel(36000)
        fire.light.light()
        self.spend(4)
        self.assertFalse(self.person.is_unconscious)
        self.spend(10)
        self.assertFalse(self.person.health.has("hypothermia"))
        self.assertFalse(self.person.is_dead)

    def test_moderate_hypothermia_numbs_and_weakens(self):
        walking = self.person.movement_cost(1.0)
        self.person.thermal.core = 31
        self.assertEqual(self.person.agility, 0.6)
        self.assertAlmostEqual(self.person.holding_strength, 10000 * 0.85 * 0.5)
        self.assertTrue(self.person.abilities.weakened("strength"))
        self.assertAlmostEqual(self.person.movement_cost(1.0), walking / 0.65)

    def test_heat_without_water_is_worse(self):
        self.room.temperature = 40
        self.spend(3)
        hydrated = self.person.thermal.core
        self.person.thermal.reset()
        self.person.thermal.core = NORMAL_CORE
        self.person.thirst.value = 0.8 * self.person.thirst.maximum
        self.spend(3)
        self.assertGreater(self.person.thermal.core, hydrated)

    def test_heat_stroke(self):
        self.room.temperature = 48
        self.spend(4)
        self.assertTrue(self.person.health.has("hyperthermia"))

    def test_stages_from_core(self):
        self.assertIsNone(hypothermia_stage(36))
        self.assertEqual(hypothermia_stage(34), 0)
        self.assertEqual(hypothermia_stage(31), 1)
        self.assertEqual(hypothermia_stage(27), 2)
        self.assertEqual(hypothermia_stage(24), 3)
        self.assertIsNone(hyperthermia_stage(38))
        self.assertIsNone(hyperthermia_stage(39))
        self.assertEqual(hyperthermia_stage(39.5), 0)
        self.assertEqual(hyperthermia_stage(41), 1)
        self.assertEqual(hyperthermia_stage(43), 2)

    def test_reset_restores_normal_core(self):
        self.person.thermal.core = 33
        self.person.reset_survival_stats()
        self.assertEqual(self.person.thermal.core, NORMAL_CORE)
        self.assertFalse(self.person.health.has("hypothermia"))


class TestHeatBalance(ThermalTestCase):
    """The body pays for keeping its core: food for shivering, water for sweating."""

    def working(self, exertion):
        return patch.multiple(type(self.person), is_active=True, exertion=exertion)

    def test_coping_with_the_cold_burns_food(self):
        self.room.temperature = 13
        self.person.thermal.tick(1)
        self.assertEqual(self.person.thermal.core, NORMAL_CORE)
        self.assertGreater(self.person.hunger.value, 20)
        self.assertEqual(self.person.thirst.value, 0)

    def test_hard_work_costs_sweat_instead_of_a_fever(self):
        self.room.temperature = 20
        with self.working(1.0):
            self.person.thermal.tick(4)
        self.assertEqual(self.person.thermal.core, NORMAL_CORE)
        self.assertGreater(self.person.thirst.value, 400)
        self.assertEqual(self.person.hunger.value, 0)

    def test_sitting_overdressed_only_makes_you_sweat(self):
        self.room.temperature = 24
        for typeclass in ("Shirt", "Sweater", "Coat"):
            self.wear(f"typeclasses.objects.{typeclass}", typeclass.lower())
        self.person.start_resting()
        self.spend(5)
        self.assertEqual(self.person.thermal.core, NORMAL_CORE)

    def test_toiling_overdressed_in_the_heat_is_dangerous(self):
        self.room.temperature = 32
        for typeclass in ("Shirt", "Sweater", "Coat"):
            self.wear(f"typeclasses.objects.{typeclass}", typeclass.lower())
        with self.working(2.0):
            self.person.thermal.tick(2)
        self.assertTrue(self.person.health.has("hyperthermia"))

    def test_the_result_hardly_depends_on_the_length_of_a_tick(self):
        self.room.temperature = -5
        self.person.thermal.tick(4)
        at_once = self.person.thermal.core
        self.person.thermal.reset()
        for _ in range(24):
            self.person.thermal.tick(1 / 6)
        self.assertAlmostEqual(at_once, self.person.thermal.core, delta=0.1)


class TestFeeling(ThermalTestCase):
    def test_coping_feels_chilly_at_worst(self):
        low, _high = self.person.thermal.band
        self.room.temperature = low + 0.5
        self.assertEqual(self.person.thermal.feeling, "chilly")

    def test_losing_heat_feels_cold_then_freezing(self):
        low, _high = self.person.thermal.band
        self.room.temperature = low - 1
        self.assertEqual(self.person.thermal.feeling, "cold")
        self.room.temperature = low - 12
        self.assertEqual(self.person.thermal.feeling, "freezing")

    def test_gaining_heat_feels_hot(self):
        _low, high = self.person.thermal.band
        self.room.temperature = high - 1
        self.assertEqual(self.person.thermal.feeling, "warm")
        self.room.temperature = high + 1
        self.assertEqual(self.person.thermal.feeling, "hot")


class TestMetabolismAndMass(ThermalTestCase):
    def test_faster_metabolism_copes_with_more_cold(self):
        normal = self.person.thermal.band[0]
        self.person.metabolism = 1.5
        self.assertLess(self.person.thermal.band[0], normal)

    def test_small_bodies_cool_faster_and_big_ones_slower(self):
        self.room.temperature = -10
        dog = create_object("world.creatures.animals.Dog", key="dog", location=self.room)
        horse = create_object("world.creatures.animals.Horse", key="horse", location=self.room)
        for body in (self.person, dog, horse):
            body.natural_insulation = 0
            body.thermal.tick(1)
        lost = {name: NORMAL_CORE - body.thermal.core for name, body in (("person", self.person), ("dog", dog), ("horse", horse))}
        self.assertGreater(lost["dog"], lost["person"])
        self.assertGreater(lost["person"], lost["horse"])


class TestSweat(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.person = create_object("world.living.people.Person", key="walker", location=self.room1)

    def wear(self, typeclass):
        garment = create_object(f"typeclasses.{typeclass}", key="garment", location=self.person)
        self.person.equipment.add(garment)
        return garment

    def test_hide_holds_sweat_in_more_than_linen(self):
        shirt = self.wear("objects.Shirt")
        shirt.insulation = 1.0
        linen = self.person.thermal.most_sweat(30)
        self.person.equipment.remove(shirt)
        coat = self.wear("hides.HideCoat")
        coat.insulation = 1.0
        self.assertLess(self.person.thermal.most_sweat(30), linen)

    def test_damp_air_takes_up_less(self):
        from unittest.mock import patch

        from world.climate.weather import Weather

        with patch("world.temperature.thermal.reaching", return_value=Weather()):
            dry = self.person.thermal.most_sweat(30)
        with patch("world.temperature.thermal.reaching", return_value=Weather(clouds=1.0, rain=5.0)):
            damp = self.person.thermal.most_sweat(30)
        self.assertLess(damp, 0.75 * dry)
