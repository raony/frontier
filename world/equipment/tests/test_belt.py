from evennia import create_object
from evennia.utils.test_resources import EvenniaCommandTest

from world.equipment.commands.carry import CmdAttach, CmdDetach
from world.living.commands.drink import CmdDrink


class TestBelt(EvenniaCommandTest):
    character_typeclass = "typeclasses.characters.Character"

    def setUp(self):
        super().setUp()
        self.belt = create_object("typeclasses.objects.Belt", key="belt", location=self.char1)
        self.char1.equipment.add(self.belt)
        self.skin = create_object("world.physical.liquid.Waterskin", key="waterskin", location=self.char1)

    def test_attach_and_detach(self):
        self.call(CmdAttach(), "waterskin to belt", "You attach a waterskin to belt.")
        self.assertEqual(self.skin.location, self.belt)
        self.assertNotIn(self.skin, self.char1.held_items.all)
        self.call(CmdDetach(), "waterskin", "You detach a waterskin from belt.")
        self.assertIn(self.skin, self.char1.held_items.all)

    def test_attach_finds_your_belt(self):
        self.call(CmdAttach(), "waterskin", "You attach a waterskin to belt.")
        self.assertEqual(self.skin.location, self.belt)

    def test_a_pouch_hangs_from_it(self):
        pouch = create_object("typeclasses.objects.BeltPouch", key="pouch", location=self.char1)
        self.call(CmdAttach(), "pouch to belt", "You attach a pouch to belt.")
        self.assertEqual(pouch.location, self.belt)

    def test_only_things_made_to_hang(self):
        rock = create_object("typeclasses.objects.Item", key="rock", location=self.char1)
        self.call(CmdAttach(), "rock to belt", "You can't attach rock to belt.")
        self.assertEqual(rock.location, self.char1)

    def test_drink_from_it_on_the_belt(self):
        water = create_object("world.physical.liquid.Water", key="water", location=self.skin)
        water.weight.value = 500
        self.skin.move_to(self.belt, quiet=True)
        self.char1.thirst.value = 5
        self.call(CmdDrink(), "waterskin", "You drink from waterskin until your thirst is quenched.")

    def test_a_skin_too_small_leaves_you_thirsty(self):
        water = create_object("world.physical.liquid.Water", key="water", location=self.skin)
        water.weight.value = 1000
        self.skin.move_to(self.belt, quiet=True)
        self.char1.stop_metabolism()
        self.char1.thirst.value = 3000
        self.call(CmdDrink(), "waterskin", "You drink waterskin dry.|You are still thirsty.")
        self.assertEqual(self.char1.thirst.gut, 1000)

    def test_when_you_can_drink_no_more_it_says_so_plainly(self):
        water = create_object("world.physical.liquid.Water", key="water", location=self.skin)
        water.weight.value = 2000
        self.char1.stop_metabolism()
        self.char1.thirst.value = 3000
        self.call(CmdDrink(), "waterskin", "You drink deeply from waterskin.|You are still thirsty.")
        self.call(CmdDrink(), "waterskin", "You can't drink any more just now.")

    def test_detach_needs_a_free_hand(self):
        self.skin.move_to(self.belt, quiet=True)
        for key in ("a", "b"):
            create_object("typeclasses.objects.Item", key=key, location=self.char1)
        self.call(CmdDetach(), "waterskin", "Your hands are full.")
