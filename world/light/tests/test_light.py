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
        self.torch = create_object("typeclasses.objects.Torch", key="torch", location=self.room1)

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
        self.torch.light.light()
        self.torch.at_burn_out()
        self.assertFalse(self.torch.light.is_lit)
        self.assertFalse(self.torch.scripts.get("burn"))

    def test_lighting_starts_a_burn_timer(self):
        self.torch.light.light()
        script = self.torch.scripts.get("burn")[0]
        self.assertAlmostEqual(script.interval, 7200 / 6, delta=1)
        self.torch.light.extinguish()
        self.assertFalse(self.torch.scripts.get("burn"))


class TestLightCommands(EvenniaCommandTest):
    character_typeclass = "typeclasses.characters.Character"

    def setUp(self):
        super().setUp()
        self.torch = create_object("typeclasses.objects.Torch", key="torch", location=self.room1)
        self.torch.move_to(self.char1, quiet=True)

    def test_needs_fire(self):
        self.call(CmdLight(), "torch", "You have nothing to light it with.")

    def test_light_with_tinderbox(self):
        create_object("typeclasses.objects.Tinderbox", key="tinderbox", location=self.room1)
        self.call(CmdLight(), "torch", "You light torch.")
        self.assertTrue(self.torch.light.is_lit)
        self.call(CmdLight(), "torch", "torch is already lit.")
        self.call(CmdExtinguish(), "torch", "You put out torch.")
        self.call(CmdExtinguish(), "torch", "torch is not lit.")

    def test_light_from_another_flame(self):
        candle = create_object("typeclasses.objects.Candle", key="candle", location=self.room1)
        candle.light.light()
        self.call(CmdLight(), "torch", "You light torch.")

    def test_must_hold_it(self):
        self.char1.held_items.remove(self.torch)
        self.call(CmdLight(), "torch", "You need to hold torch to light it.")

    def test_cannot_light_a_stick(self):
        create_object("typeclasses.objects.Item", key="stick", location=self.room1)
        self.call(CmdLight(), "stick", "You can't light stick.")
