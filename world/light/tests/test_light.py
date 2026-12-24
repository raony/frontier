"""Tests for light sources and light levels."""

from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaCommandTest, EvenniaTest

from world.light import light_level
from world.light.commands import CmdExtinguish, CmdLight

CLOCK = "evennia.utils.gametime.gametime"


class TestLightSource(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.torch = create_object("typeclasses.light.Torch", key="torch", location=self.room1)

    def test_unlit_torch_gives_no_light(self):
        self.assertEqual(self.torch.light.level, 0)
        self.assertEqual(light_level(self.room1), 0)

    def test_lit_torch_lights_the_room(self):
        self.assertTrue(self.torch.light.light())
        self.assertEqual(self.torch.light.level, 60)
        self.assertEqual(light_level(self.room1), 60)
        self.assertIn("(lit)", self.torch.get_display_name(self.char1))

    def test_torch_held_by_someone_lights_the_room(self):
        person = create_object("world.living.people.Person", key="person", location=self.room1)
        self.torch.move_to(person, quiet=True)
        self.torch.light.light()
        self.assertEqual(light_level(self.room1), 60)

    def test_torch_in_a_container_does_not_shine_and_goes_out(self):
        sack = create_object("typeclasses.objects.ContainerItem", key="sack", location=self.room1)
        self.torch.light.light()
        self.torch.move_to(sack, quiet=True)
        self.assertFalse(self.torch.light.is_lit)
        self.assertEqual(light_level(self.room1), 0)

    def test_fuel_burns_with_game_time(self):
        with patch(CLOCK, return_value=1000):
            self.torch.light.light()
        with patch(CLOCK, return_value=1000 + 3600):
            self.assertEqual(self.torch.light.fuel, 7200 - 3600)
            self.torch.light.extinguish()
        with patch(CLOCK, return_value=1000 + 99999):
            self.assertEqual(self.torch.light.fuel, 3600)

    def test_burnt_out_torch_cannot_be_lit(self):
        self.torch.attributes.add("fuel", 0, category="light")
        self.assertFalse(self.torch.light.light())

    def test_burn_out(self):
        self.torch.stored_fuel = 10
        with patch(CLOCK, return_value=1000):
            self.torch.light.light()
        with patch(CLOCK, return_value=1020):
            self.torch.at_burn_out()
        self.assertFalse(self.torch.light.is_lit)
        self.assertFalse(self.torch.scripts.get("burn"))
        self.assertEqual(self.torch.light.fuel, 0)

    def test_early_burn_out_timer_reschedules_when_refuelled(self):
        self.torch.light.light()
        self.torch.at_burn_out()
        self.assertTrue(self.torch.light.is_lit)
        self.assertTrue(self.torch.scripts.get("burn"))

    def test_lighting_starts_a_burn_timer(self):
        self.torch.light.light()
        script = self.torch.scripts.get("burn")[0]
        self.assertAlmostEqual(script.interval, 7200 / 6, delta=1)
        self.assertAlmostEqual(script.time_until_next_repeat(), 7200 / 6, delta=1)
        self.torch.light.extinguish()
        self.assertFalse(self.torch.scripts.get("burn"))


class TestLightCommands(EvenniaCommandTest):
    character_typeclass = "typeclasses.characters.Character"

    def setUp(self):
        super().setUp()
        self.torch = create_object("typeclasses.light.Torch", key="torch", location=self.room1)
        self.torch.move_to(self.char1, quiet=True)

    def test_needs_fire(self):
        self.call(CmdLight(), "torch", "You have nothing to light it with.")

    def test_light_with_tinderbox(self):
        create_object("typeclasses.light.Tinderbox", key="tinderbox", location=self.room1)
        self.call(CmdLight(), "torch", "You light torch.")
        self.assertTrue(self.torch.light.is_lit)
        self.call(CmdLight(), "torch", "torch is already lit.")
        self.call(CmdExtinguish(), "torch", "You put out torch.")
        self.call(CmdExtinguish(), "torch", "torch is not lit.")

    def test_light_from_another_flame(self):
        candle = create_object("typeclasses.light.Candle", key="candle", location=self.room1)
        candle.light.light()
        self.call(CmdLight(), "torch", "You light torch.")

    def test_takes_it_out_of_a_container_first(self):
        create_object("typeclasses.light.Tinderbox", key="tinderbox", location=self.room1)
        sack = create_object("typeclasses.objects.ContainerItem", key="sack", location=self.room1)
        sack.move_to(self.char1, quiet=True)
        self.torch.move_to(sack, quiet=True)
        self.call(CmdLight(), "torch", "You take a torch")
        self.assertIn(self.torch, self.char1.held_items.all)
        self.assertTrue(self.torch.light.is_lit)

    def test_cannot_light_a_stick(self):
        create_object("typeclasses.objects.Item", key="stick", location=self.room1)
        self.call(CmdLight(), "stick", "You can't light stick.")


class TestLantern(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.lantern = create_object("typeclasses.light.Lantern", key="lantern", location=self.room1)
        self.oil = create_object("world.physical.liquid.Oil", key="oil", location=self.room1)
        self.oil.weight.value = 1000

    def test_empty_lantern_will_not_light(self):
        self.assertFalse(self.lantern.light.light())

    def test_burns_oil(self):
        self.assertTrue(self.lantern.fill(self.oil))
        self.assertEqual(self.lantern.liquid_amount, 250)
        self.assertEqual(self.lantern.light.fuel, 250 * 60)
        with patch(CLOCK, return_value=0):
            self.lantern.light.light()
        with patch(CLOCK, return_value=600):
            self.lantern.light.extinguish()
        self.assertEqual(self.lantern.liquid_amount, 240)

    def test_refuses_water(self):
        water = create_object("world.physical.liquid.Water", key="water", location=self.room1)
        water.weight.value = 100
        self.assertFalse(self.lantern.fill(water))


class TestCampfire(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.fire = create_object("typeclasses.light.Campfire", key="campfire", location=self.room1)

    def test_feeding_adds_fuel(self):
        wood = create_object("typeclasses.light.Firewood", key="log", location=self.room1)
        self.fire.light.add_fuel(wood.fuel_value)
        self.assertTrue(self.fire.light.light())
        self.assertEqual(light_level(self.room1), 70)

    def test_dies_down_to_embers_then_ashes(self):
        with patch(CLOCK, return_value=0):
            self.fire.kindle(1800)
            self.fire.light.add_fuel(1800)
        with patch(CLOCK, return_value=3600):
            self.fire.at_burn_out()
            self.assertTrue(self.fire.is_embers)
            self.assertEqual(light_level(self.room1), 20)
            self.assertEqual(self.fire.heat, 6.0)
            self.assertEqual(self.fire.light.fuel, 2 * 3600)
        with patch(CLOCK, return_value=3600 + 2 * 3600):
            self.fire.at_burn_out()
        self.assertFalse(self.fire.pk)

    def test_embers_last_six_hours_at_most(self):
        with patch(CLOCK, return_value=0):
            self.fire.kindle(5 * 3600)
        with patch(CLOCK, return_value=5 * 3600):
            self.fire.at_burn_out()
            self.assertEqual(self.fire.light.fuel, 6 * 3600)

    def test_feeding_embers_brings_the_flames_back(self):
        with patch(CLOCK, return_value=0):
            self.fire.kindle(1800)
        with patch(CLOCK, return_value=1800):
            self.fire.at_burn_out()
            self.fire.light.add_fuel(1800)
            self.assertFalse(self.fire.is_embers)
            self.assertEqual(light_level(self.room1), 70)
            self.assertEqual(self.fire.light.fuel, 1800)
        with patch(CLOCK, return_value=3600):
            self.fire.at_burn_out()
            self.assertTrue(self.fire.is_embers)
            self.assertEqual(self.fire.light.fuel, 3600)


class TestCampfireOutdoors(EvenniaCommandTest):
    character_typeclass = "typeclasses.characters.Character"

    def test_the_fire_is_built_where_you_stand(self):
        from world.geography import proximity
        from world.geography.lattice import Hex, region_center
        from world.geography.places import ensure_area
        from world.geography.tests.daylight import keep_daylight
        from world.geography.worldmap import seed_starter_map
        from world.light.commands import CmdBuildFire

        keep_daylight(self)
        seed_starter_map()
        area = ensure_area(region_center(Hex(0, 0)))
        self.char1.move_to(area, quiet=True)
        wood = create_object("typeclasses.light.Firewood", key="log", location=area)
        flint = create_object("typeclasses.light.Tinderbox", key="flint", location=area)
        proximity.join([wood, flint], self.char1)
        self.call(CmdBuildFire(), "", "You start building a fire.")
        self.assertFalse(any(obj.key == "campfire" for obj in area.contents))
        self.char1.actions.current.finish_step()
        self.assertFalse(wood.pk)
        fire = next(obj for obj in area.contents if obj.key == "campfire")
        self.assertTrue(proximity.together(self.char1, fire))

    def test_what_a_fire_needs(self):
        from world.light.commands import CmdBuildFire

        self.call(CmdBuildFire(), "", "You need firewood.")
        wood = create_object("typeclasses.light.Firewood", key="log", location=self.char1)
        self.call(CmdBuildFire(), "", "You have nothing to light it with.")
        flint = create_object("typeclasses.light.Tinderbox", key="flint", location=self.char1)
        self.call(CmdBuildFire(), "", "You start building a fire.")
        flint.delete()
        self.char1.actions.current.finish_step()
        self.assertTrue(wood.pk)
        self.assertFalse(any(obj.key == "campfire" for obj in self.room1.contents))
