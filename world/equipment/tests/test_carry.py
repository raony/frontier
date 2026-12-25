"""Tests for the carrying helpers and commands."""

from evennia import create_object
from evennia.utils.test_resources import EvenniaCommandTest

from world.equipment.commands.carry import CmdDrop, CmdGet, CmdPut, CmdStore, carried_containers, contains, split_all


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
        self.call(CmdPut(), "apple in sack", "You pick up an apple ░.|You put an apple in sack.")
        self.assertEqual(self.apple.location, self.sack)


class TestCarryingFromAnywhere(EvenniaCommandTest):
    """Things are found in hand first, then packed away, then on the ground."""

    character_typeclass = "typeclasses.characters.Character"

    def setUp(self):
        super().setUp()
        self.backpack = create_object("typeclasses.objects.Backpack", key="backpack", location=self.char1)
        self.backpack.move_to(self.char1, quiet=True, move_type="wear")
        self.char1.equipment.add(self.backpack)

    def wood(self, location, count=1):
        return [create_object("typeclasses.light.Firewood", key="firewood", location=location) for _ in range(count)]

    def test_split_all(self):
        self.assertEqual(split_all("all firewood"), (True, "firewood"))
        self.assertEqual(split_all("all of the firewood"), (True, "firewood"))
        self.assertEqual(split_all("firewood"), (False, "firewood"))

    def test_put_takes_what_is_in_hand_before_what_is_on_the_ground(self):
        (on_ground,) = self.wood(self.room1)
        (in_hand,) = self.wood(self.room1)
        in_hand.move_to(self.char1, quiet=True, move_type="hold")
        self.char1.held_items.add(in_hand, self.char1.held_items.choose_slots(in_hand))
        create_object("typeclasses.objects.Item", key="stone", location=self.room1).move_to(self.char1, quiet=True)
        self.call(CmdPut(), "firewood in backpack", "You put a piece of firewood in backpack.")
        self.assertEqual(in_hand.location, self.backpack)
        self.assertEqual(on_ground.location, self.room1)

    def test_put_in_a_container_skips_what_is_already_there(self):
        (packed,) = self.wood(self.backpack)
        (lying,) = self.wood(self.room1)
        self.call(CmdPut(), "firewood in backpack", "You pick up a piece of firewood ░.|You put a piece of firewood in backpack.")
        self.assertEqual(lying.location, self.backpack)

    def test_put_in_a_container_that_already_has_it(self):
        self.wood(self.backpack)
        self.call(CmdPut(), "firewood in backpack", "firewood is already in backpack.")

    def test_put_without_a_container_leaves_packed_things_alone(self):
        pouch = create_object("typeclasses.objects.BeltPouch", key="pouch", location=self.backpack)
        (packed,) = self.wood(self.backpack)
        (lying,) = self.wood(self.room1)
        self.call(CmdPut(), "firewood", "You pick up a piece of firewood ░.|You put a piece of firewood in backpack.")
        self.assertEqual(packed.location, self.backpack)
        self.assertEqual(lying.location, self.backpack)
        self.call(CmdPut(), "firewood", "You have already put away firewood.")
        self.assertEqual(pouch.contents, [])

    def test_put_can_move_it_from_one_container_to_another(self):
        pouch = create_object("typeclasses.objects.BeltPouch", key="pouch", location=self.char1)
        stone = create_object("typeclasses.objects.Item", key="stone", location=self.backpack)
        self.call(CmdPut(), "stone in pouch", "You take a stone")
        self.assertEqual(stone.location, pouch)

    def test_put_picks_up_from_the_ground_first(self):
        (piece,) = self.wood(self.room1)
        self.call(CmdPut(), "firewood", "You pick up a piece of firewood ░.|You put a piece of firewood in backpack.")
        self.assertEqual(piece.location, self.backpack)

    def test_get_takes_it_out_of_your_pack_without_naming_it(self):
        (piece,) = self.wood(self.backpack)
        self.call(CmdGet(), "firewood", "You take a piece of firewood")
        self.assertIn(piece, self.char1.held_items.all)

    def test_get_prefers_the_ground_and_knows_what_you_hold(self):
        (packed,) = self.wood(self.backpack)
        (lying,) = self.wood(self.room1)
        self.call(CmdGet(), "firewood", "You pick up a piece of firewood")
        self.assertIn(lying, self.char1.held_items.all)
        self.assertEqual(packed.location, self.backpack)

    def test_get_all_until_the_hands_are_full(self):
        self.wood(self.room1, 15)
        self.call(CmdGet(), "all firewood", "You pick up thirteen pieces of firewood.|You can't hold any more.".replace("thirteen", "13"))
        (stack,) = self.char1.held_items.all
        self.assertEqual(len(stack.pieces), 13)
        self.call(CmdGet(), "all firewood", "Your hands are full.")

    def test_put_all_one_at_a_time(self):
        pieces = self.wood(self.room1, 3)
        self.call(CmdPut(), "all firewood in backpack")
        self.assertTrue(all(piece.location == self.backpack for piece in pieces))

    def test_put_all_stops_when_full(self):
        self.backpack.container_volume = 4500
        pieces = self.wood(self.room1, 3)
        output = self.call(CmdPut(), "all firewood in backpack")
        self.assertIn("backpack is full.", output)
        self.assertEqual(sum(1 for piece in pieces if piece.location == self.backpack), 2)

    def test_drop_all(self):
        pieces = self.wood(self.backpack, 2)
        self.call(CmdDrop(), "all firewood", "You take a piece of firewood")
        self.assertTrue(all(piece.location == self.room1 for piece in pieces))

    def test_store_picks_up_from_the_ground(self):
        (piece,) = self.wood(self.room1)
        self.call(CmdStore(), "firewood", "You pick up a piece of firewood ░.|You put a piece of firewood in backpack.")
        self.assertEqual(piece.location, self.backpack)

    def test_store_takes_off_what_you_wear(self):
        hood = create_object("typeclasses.objects.HeadItem", key="hood", location=self.char1)
        hood.move_to(self.char1, quiet=True, move_type="wear")
        self.char1.equipment.add(hood)
        self.call(CmdPut(), "hood", "You are wearing hood. Take it off first.")
        self.call(CmdStore(), "hood", "You take off hood.|You put a hood in backpack.")
        self.assertEqual(hood.location, self.backpack)
        self.assertNotIn(hood, self.char1.equipment.all)

    def test_store_in_a_named_container(self):
        sack = create_object("typeclasses.objects.ContainerItem", key="sack", location=self.room1)
        (piece,) = self.wood(self.room1)
        self.call(CmdStore(), "firewood = sack", "You pick up a piece of firewood ░.|You put a piece of firewood in sack.")
        self.assertEqual(piece.location, sack)
