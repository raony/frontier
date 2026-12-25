"""Edges that dull, tools that break, and looking after them."""

from unittest.mock import patch

from commands.hunting import CmdMake
from commands.woodwork import CmdChop, CmdRepair, CmdSharpen
from world.creatures.hunting import sharp_tool, weapon_in_hand
from world.toolcare import use_tool
from world.woodwork.cutting import best_tool
from world.woodwork.tests.test_woodwork import WoodTestCase


class TestWear(WoodTestCase):
    def test_work_dulls_and_dull_is_slow(self):
        axe = self.give("typeclasses.tools.StoneAxe", "stone axe")
        self.call(CmdChop(), "oak", "You start felling a tree.", cmdstring="fell")
        fresh = self.char1.actions.current.at_begin()
        self.finish()
        self.assertAlmostEqual(axe.edge, 1 - 1.5 / 8)
        self.assertLess(axe.soundness, 1)
        axe.edge = 0.0
        self.call(CmdChop(), "oak", "You start felling a tree.", cmdstring="fell")
        self.assertGreater(self.char1.actions.current.at_begin(), 2 * fresh)
        self.assertIn("dull", axe.get_display_name(self.char1))

    def test_its_user_is_told(self):
        knife = self.give("typeclasses.tools.StoneKnife", "stone knife")
        with patch.object(self.char1, "msg") as msg:
            use_tool(self.char1, knife, 240)
            self.assertIn("Your stone knife is getting dull.", str(msg.call_args_list))
            use_tool(self.char1, knife, 60 * 60)
            self.assertIn("Your stone knife breaks.", str(msg.call_args_list))
        self.assertIsNone(knife.pk)

    def test_a_broken_axe_is_no_axe_until_it_is_mended(self):
        axe = self.give("typeclasses.tools.StoneAxe", "stone axe")
        use_tool(self.char1, axe, 100 * 60)
        self.assertTrue(axe.broken)
        self.assertIsNone(best_tool(self.char1, "felling"))
        self.assertIsNone(sharp_tool(self.char1))
        self.call(CmdSharpen(), "axe", "It is broken; sharpening won't help.")
        self.call(CmdRepair(), "axe", "You need a pole and a cord to mend it.")
        self.lay("typeclasses.timber.Pole", wood="ash")
        self.lay("typeclasses.tools.Cord", "cord")
        self.call(CmdRepair(), "axe", "You start mending stone axe.")
        self.finish()
        self.assertEqual(axe.soundness, 1.0)
        self.assertEqual(best_tool(self.char1, "felling"), axe)
        self.call(CmdRepair(), "axe", "It needs no mending yet.")

    def test_steel_lasts_and_takes_a_smith(self):
        machete = self.give("typeclasses.tools.Machete", "machete")
        use_tool(self.char1, machete, 60 * 60)
        self.assertGreater(machete.soundness, 0.9)
        self.call(CmdRepair(), "machete", "You can't mend a machete; that takes a smith.")
        knife = self.give("typeclasses.tools.StoneKnife", "stone knife")
        self.call(CmdRepair(), "knife", "It isn't worth mending. Make a new one.")
        self.assertIsNotNone(knife.pk)

    def test_a_blunt_spear_strikes_weaker(self):
        spear = self.give("typeclasses.tools.Spear", "spear")
        self.assertEqual(spear.force, 1.0)
        spear.edge = 0.0
        self.assertAlmostEqual(spear.force, 0.7)
        spear.soundness = 0.0
        self.assertIsNone(weapon_in_hand(self.char1))

    def test_the_keenest_knife_is_used_and_wears(self):
        dull = self.give("typeclasses.tools.StoneKnife", "stone knife")
        dull.edge = 0.4
        keen = self.give("typeclasses.tools.StoneKnife", "stone knife")
        self.assertEqual(sharp_tool(self.char1), keen)
        self.lay("typeclasses.timber.Pole", wood="ash")
        self.call(CmdMake(), "spear", "You start making a spear.")
        self.finish()
        self.assertAlmostEqual(keen.edge, 1 - 0.75 / 5)
        self.assertEqual(dull.edge, 0.4)


class TestSharpening(WoodTestCase):
    def setUp(self):
        super().setUp()
        self.axe = self.give("typeclasses.tools.StoneAxe", "stone axe")
        self.axe.edge = 0.1

    def test_takes_a_stone(self):
        self.call(CmdSharpen(), "", "Sharpen what?")
        self.call(CmdSharpen(), "axe", "You need a stone to sharpen it on.")
        self.lay("typeclasses.tools.Stone", "stone")
        self.call(CmdSharpen(), "axe", "You start sharpening stone axe.")
        self.finish()
        self.assertAlmostEqual(self.axe.edge, 0.75, places=2)
        self.assertAlmostEqual(self.axe.soundness, 0.96)

    def test_skill_makes_a_better_edge(self):
        self.char1.set_skill_value("crafting", 2)
        self.lay("typeclasses.tools.Stone", "stone")
        self.call(CmdSharpen(), "axe", "You start sharpening stone axe.")
        self.finish()
        self.assertEqual(self.axe.edge, 1.0)
        self.call(CmdSharpen(), "axe", "It is as sharp as it gets.")

    def test_a_spear_is_whittled(self):
        spear = self.lay("typeclasses.tools.Spear", "spear")
        spear.edge = 0.2
        self.axe.delete()
        self.call(CmdSharpen(), "spear", "You need something sharp to whittle it with.")
        self.give("typeclasses.tools.StoneKnife", "stone knife")
        self.call(CmdSharpen(), "spear", "You start sharpening spear.")

    def test_not_everything_has_an_edge(self):
        self.lay("typeclasses.tools.Bow", "bow")
        self.call(CmdSharpen(), "bow", "It has no edge to sharpen.")
        self.lay("typeclasses.tools.Cord", "cord")
        self.call(CmdSharpen(), "cord", "You don't know how to do that.")

    def test_work_goes_on_after_a_quick_honing(self):
        self.lay("typeclasses.tools.Stone", "stone")
        with patch.object(self.char1, "msg") as msg:
            self.char1.execute_cmd("fell oak")
        self.assertIn("You sharpen stone axe first.", str(msg.call_args_list))
        self.assertGreater(self.axe.edge, 0.7)
