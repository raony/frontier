"""Tests for the carrying helpers and commands."""

from evennia import create_object
from evennia.utils.test_resources import EvenniaCommandTest

from world.equipment.commands.carry import CmdGet, CmdPut, carried_containers, contains


class TestCarry(EvenniaCommandTest):
    character_typeclass = "typeclasses.characters.Character"

    def setUp(self):
        super().setUp()
        self.backpack = create_object("typeclasses.objects.Backpack", key="backpack", location=self.room1)
        self.sack = create_object("typeclasses.objects.ContainerItem", key="sack", location=self.room1)
        self.apple = create_object("typeclasses.objects.Food", key="apple", location=self.room1)

    def test_contains(self):
        self.sack.move_to(self.backpack, quiet=True)
        self.assertTrue(contains(self.backpack, self.sack))
        self.assertTrue(contains(self.backpack, self.backpack))
        self.assertFalse(contains(self.sack, self.backpack))

    def test_carried_containers_include_nested(self):
        self.backpack.move_to(self.char1, quiet=True, move_type="wear")
        self.char1.equipment.add(self.backpack)
        self.sack.move_to(self.backpack, quiet=True)
        self.assertEqual(carried_containers(self.char1), [self.backpack, self.sack])

    def test_get_puts_item_in_hand(self):
        self.call(CmdGet(), "apple", "You pick up an apple")
        self.assertEqual(self.char1.held_items.all, [self.apple])

    def test_get_from_container(self):
        self.apple.move_to(self.sack, quiet=True)
        self.call(CmdGet(), "apple from sack", "You take an apple")
        self.assertEqual(self.apple.location, self.char1)

    def test_put_from_floor_into_floor_container(self):
        self.call(CmdPut(), "apple in sack", "You put an apple in sack.")
        self.assertEqual(self.apple.location, self.sack)
