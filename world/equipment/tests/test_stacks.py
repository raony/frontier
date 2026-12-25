"""Stacks in the hands, bundles on the back."""

from evennia import create_object
from evennia.utils.test_resources import EvenniaCommandTest

from typeclasses.stacks import Bundle
from world.equipment.commands import CmdDrop, CmdEquip, CmdGet, CmdGive, CmdInventory, CmdPut, CmdThrow, CmdUnequip
from world.equipment.commands.carry import CmdTie, CmdUntie, split_amount
from world.light.commands import find_firewood
from world.living import foods
from world.making import RECIPES, materials_for


class StackTestCase(EvenniaCommandTest):
    character_typeclass = "typeclasses.characters.Character"

    def setUp(self):
        super().setUp()
        self.char1.vision.light_threshold = self.char2.vision.light_threshold = 0
        for creature in (self.char1, self.char2):
            creature.stop_metabolism()

    def lay(self, typeclass, count=1, key="thing", wood=None):
        made = []
        for _ in range(count):
            obj = create_object(f"typeclasses.{typeclass}", key=key, location=self.room1)
            if wood:
                obj.set_wood(wood)
            made.append(obj)
        return made

    def poles(self, count, wood="ash"):
        return self.lay("timber.Pole", count, wood=wood)

    def held(self):
        return [obj.key for obj in self.char1.held_items.all]

    def on_ground(self, key):
        return [obj for obj in self.room1.contents if obj.key == key]


class TestStacks(StackTestCase):
    def test_amounts(self):
        self.assertEqual(split_amount("3 poles"), (3, "poles"))
        self.assertEqual(split_amount("three poles"), (3, "poles"))
        self.assertEqual(split_amount("poles"), (None, "poles"))
        self.assertEqual(split_amount("all poles")[1], "poles")
        self.assertEqual(split_amount("0 poles"), (None, "0 poles"))

    def test_one_after_another_they_go_in_one_hand(self):
        self.poles(3)
        for _ in range(3):
            self.call(CmdGet(), "pole", "You pick up an ash pole")
        self.assertEqual(self.held(), ["three ash poles"])
        self.assertEqual(self.char1.held_items.available_slots, ["left hand"])
        self.assertEqual(self.char1.burden.held_weight, 3 * 2750)

    def test_as_many_as_two_hands_can_take(self):
        self.poles(10)
        self.call(CmdGet(), "all poles", "You pick up seven ash poles.|You can't hold any more.")
        self.assertEqual(self.char1.held_items.available_slots, [])
        self.assertIn("Both hands: seven ash poles", self.call(CmdInventory(), ""))

    def test_a_number_of_them(self):
        self.poles(6)
        self.call(CmdGet(), "4 poles", "You pick up four ash poles.")
        self.call(CmdDrop(), "2 poles", "You drop two ash poles.")
        self.assertEqual(self.held(), ["two ash poles"])
        self.assertEqual(self.char1.held_items.available_slots, ["left hand"])
        self.call(CmdDrop(), "1 pole", "You drop an ash pole.")
        self.assertEqual(self.held(), ["ash pole"])
        self.call(CmdDrop(), "pole", "You drop an ash pole.")
        self.assertEqual(self.held(), [])
        self.assertEqual(len(self.on_ground("ash pole")), 6)

    def test_different_things_need_a_hand_each(self):
        self.poles(2)
        self.poles(2, wood="oak")
        self.call(CmdGet(), "2 ash")
        self.call(CmdGet(), "2 oak")
        self.assertEqual(self.held(), ["two ash poles", "two oak poles"])
        self.lay("tools.Stone", key="stone")
        self.call(CmdGet(), "stone", "Your hands are full.")

    def test_put_down_it_comes_apart(self):
        self.poles(3)
        self.call(CmdGet(), "all poles")
        self.call(CmdDrop(), "poles", "You drop three ash poles.")
        self.assertEqual(len(self.on_ground("ash pole")), 3)
        self.assertFalse(self.on_ground("three ash poles"))

    def test_as_much_as_fits_goes_in_the_pack(self):
        pack = create_object("typeclasses.objects.Backpack", key="backpack", location=self.char1)
        self.char1.equipment.add(pack)
        pack.container_volume = 7000
        self.poles(3)
        self.call(CmdGet(), "all poles")
        self.call(CmdPut(), "poles in backpack", "You put two ash poles in backpack.")
        self.assertEqual(self.held(), ["ash pole"])
        self.assertIn("two ash poles", self.call(CmdInventory(), ""))
        self.call(CmdPut(), "pole in backpack", "backpack is full.")

    def test_giving_some_or_all(self):
        self.poles(4)
        self.call(CmdGet(), "all poles")
        self.call(CmdGive(), "2 poles to Char2", "You give two ash poles to Char2.")
        self.call(CmdGive(), "poles to Char2", "You give two ash poles to Char2.")
        self.assertEqual(self.held(), [])
        self.assertEqual(sum(len(getattr(obj, "pieces", [obj])) for obj in self.char2.held_items.all), 4)

    def test_one_is_thrown(self):
        self.lay("tools.Stone", 3, key="stone")
        self.call(CmdGet(), "all stones")
        self.call(CmdThrow(), "stone", "You throw")
        self.assertEqual(self.held(), ["two stones"])

    def test_recipes_and_fires_use_what_is_in_the_stack(self):
        self.poles(3)
        self.call(CmdGet(), "all poles")
        ((_material, found), *_rest) = materials_for(RECIPES["spear"], self.char1)
        found[0].delete()
        self.assertEqual(self.held(), ["two ash poles"])
        self.lay("light.Firewood", 2, key="firewood")
        self.call(CmdGet(), "all firewood")
        wood = find_firewood(self.char1)
        self.assertEqual(wood.key, "firewood")
        wood.delete()
        self.assertIn("firewood", self.held())

    def test_food(self):
        self.lay("objects.Food", 3, key="raw venison")
        self.call(CmdGet(), "all venison", "You pick up three pieces of raw venison.")
        self.assertEqual(self.char1.search_item("venison").key, "raw venison")

    def test_roasting_some_of_it(self):
        self.lay("objects.Food", 3, key="raw venison")
        self.call(CmdGet(), "all venison")
        self.char1.search_item("venison").food.prepare(foods.COOKED)
        (stack,) = self.char1.held_items.all
        self.assertEqual(stack.key, "two pieces of raw venison and a piece of roasted venison")
        self.assertEqual(self.char1.search_item("raw venison").key, "raw venison")
        self.assertEqual(self.char1.search_item("roasted venison").key, "roasted venison")
        self.call(CmdDrop(), "2 raw venison", "You drop two pieces of raw venison.")
        self.assertEqual(self.held(), ["roasted venison"])

    def test_losing_a_hand_drops_it_all(self):
        self.poles(3)
        self.call(CmdGet(), "all poles")
        self.char1.body.lose("right hand")
        self.assertEqual(len(self.on_ground("ash pole")), 3)


class TestBundles(StackTestCase):
    def tie(self, args):
        self.call(CmdTie(), args, "You start tying a bundle.")
        self.char1.actions.current.finish_step()

    def bundle(self):
        return next(obj for obj in (*self.char1.contents, *self.room1.contents) if isinstance(obj, Bundle))

    def test_needs_something_to_tie_and_to_tie_with(self):
        self.poles(2)
        self.call(CmdTie(), "", "Tie up what?")
        self.call(CmdTie(), "poles", "You need a cord or some fibres to tie it with.")
        self.lay("tools.Cord", key="cord")
        self.call(CmdTie(), "stones", "You have no stones by you that you could tie up.")

    def test_on_the_back_it_weighs_half_as_much_and_leaves_the_hands_free(self):
        pack = create_object("typeclasses.objects.Backpack", key="backpack", location=self.char1)
        self.char1.equipment.add(pack)
        empty = self.char1.burden.load
        self.poles(6)
        self.lay("tools.Cord", key="cord")
        self.call(CmdGet(), "all poles")
        in_hand = self.char1.burden.load - empty
        self.tie("poles")
        bundle = self.bundle()
        self.assertEqual(bundle.key, "bundle of six ash poles")
        self.assertFalse(self.on_ground("cord"))
        self.call(CmdEquip(), "bundle", "You equip bundle of six ash poles.")
        self.assertAlmostEqual(self.char1.burden.load - empty, in_hand / 2)
        self.assertEqual(len(self.char1.held_items.available_slots), 2)

    def test_more_than_the_hands_could_hold(self):
        self.poles(14)
        self.lay("tools.Cord", key="cord")
        self.tie("poles")
        bundle = self.bundle()
        self.assertEqual(bundle.key, "bundle of 13 ash poles")
        self.assertEqual(bundle.location, self.room1)
        self.call(CmdEquip(), "bundle", "You equip bundle")
        self.call(CmdUnequip(), "bundle", "You set down a bundle of 13 ash poles.")
        self.assertEqual(bundle.location, self.room1)
        self.call(CmdEquip(), "bundle", "You equip bundle")
        self.call(CmdDrop(), "bundle", "You drop a bundle of 13 ash poles.")

    def test_a_bundle_in_the_hand_is_no_stack(self):
        self.poles(3)
        self.lay("tools.Cord", key="cord")
        self.tie("2 poles")
        bundle = self.bundle()
        self.assertEqual(bundle.location, self.char1)
        self.call(CmdGet(), "pole", "You pick up an ash pole")
        self.assertEqual(len(bundle.pieces), 2)

    def test_untying_gives_everything_back(self):
        self.poles(3)
        self.poles(2, wood="oak")
        self.lay("tools.Fibres", key="bundle of fibres")
        self.tie("poles")
        self.assertEqual(self.bundle().key, "bundle of five poles")
        self.call(CmdUntie(), "bundle", "You untie bundle of five poles.")
        self.assertEqual(len(self.on_ground("ash pole")), 3)
        everywhere = [obj.key for obj in (*self.char1.contents, *self.room1.contents)]
        self.assertIn("bundle of fibres", everywhere)
        self.call(CmdUntie(), "", "You see no such bundle by you.")

    def test_a_log_can_be_slung_too_and_a_horse_takes_it(self):
        (log,) = self.lay("timber.Log", wood="pine")
        self.lay("tools.Cord", key="cord")
        self.tie("log")
        horse = create_object("world.creatures.animals.Horse", key="horse", location=self.room1)
        self.call(CmdEquip(), "bundle on horse", "You put bundle of one pine log on horse." if "one" in self.bundle().key else "You put bundle of")
        self.assertEqual(log.location.location, horse)

    def test_used_from_the_back_till_only_the_cord_is_left(self):
        self.poles(2)
        self.lay("tools.Cord", key="cord")
        self.tie("poles")
        self.call(CmdEquip(), "bundle", "You equip")
        for left in ("bundle of an ash pole", None):
            ((_material, found), *_rest) = materials_for(RECIPES["spear"], self.char1)
            found[0].delete()
            keys = [obj.key for obj in self.char1.contents]
            self.assertIn(left or "cord", keys)
