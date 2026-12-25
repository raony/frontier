"""Huts, cabins, furniture: built in stages, lived in, repaired and falling apart."""

from unittest.mock import patch

from commands.woodwork import CmdBuild, CmdRepair
from commands.hunting import CmdMake
from typeclasses.light import Campfire
from world.climate import weather
from world.climate.shelter import BARE_FLOOR_SLEEP, sleep_quality
from world.climate.outdoors import reaching
from world.geography import proximity
from world.temperature.ambient import air_around
from world.woodwork.building import BLUEPRINTS, find_blueprint
from world.woodwork.standing import wear_down
from world.woodwork.structures import BuildingSite, Dwelling

from .test_woodwork import WoodTestCase

POLE, LOG, PLANK = "typeclasses.timber.Pole", "typeclasses.timber.Log", "typeclasses.timber.Plank"
CORD, GRASS = "typeclasses.tools.Cord", "world.climate.shelter.Bedding"


class BuildingTestCase(WoodTestCase):
    def setUp(self):
        super().setUp()
        self.addCleanup(weather.hold, None)
        self.char1.move_to(self.plains, quiet=True)
        self.give("typeclasses.tools.StoneAxe", "stone axe")

    def stock_up(self):
        self.lay(POLE, count=16, wood="oak")
        self.lay(CORD, "cord", count=4)
        self.lay(GRASS, "heap of dry grass", count=6)

    def work(self, most=60):
        """Finish whatever is being built; no pauses."""
        for _ in range(most):
            if not self.char1.actions.busy:
                return
            self.char1.tiredness.value = 0
            self.finish()
        self.fail("never done")

    def site(self):
        return next((obj for obj in self.plains.contents if isinstance(obj, BuildingSite)), None)

    def hut(self):
        self.stock_up()
        self.call(CmdBuild(), "hut", "You start building a hut.")
        self.work()
        return next(way.destination for way in self.plains.exits if isinstance(way.destination, Dwelling))


class TestBuilding(BuildingTestCase):
    def test_blueprints(self):
        told = self.call(CmdBuild(), "", "You could build:")
        self.assertIn("log cabin: 16 logs; then 8 poles and 8 heaps of dry grass; then 6 planks and 2 cords", told)
        self.assertEqual(find_blueprint("shelter").key, "lean-to")
        self.assertEqual(find_blueprint("a house").key, "cabin")
        self.call(CmdBuild(), "castle", "You don't know how to build that.")
        for blueprint in BLUEPRINTS.values():
            self.assertTrue(all(stage.done for stage in blueprint.stages[:-1]), blueprint.key)

    def test_says_all_that_is_missing(self):
        self.lay(POLE, count=3, wood="oak")
        self.call(CmdBuild(), "hut", "You need 8 poles (you have 3) and 2 cords (you have none) by you for setting up the frame.")
        self.assertIsNone(self.site())

    def test_a_hut_goes_up_stage_by_stage(self):
        self.lay(POLE, count=8, wood="oak")
        self.lay(CORD, "cord", count=2)
        self.call(CmdBuild(), "hut", "You start building a hut.")
        self.assertNotIn("oak pole", self.keys())
        self.work()
        site = self.site()
        self.assertEqual(site.stage, 1)
        self.assertIn("A frame of bent poles stands here. Next is weaving the walls: 8 poles", site.return_appearance(self.char1))
        self.lay(POLE, count=8, wood="oak")
        self.lay(CORD, "cord", count=2)
        self.lay(GRASS, "heap of dry grass", count=6)
        self.call(CmdBuild(), "hut", "You go on building the hut.")
        self.work()
        self.assertIsNone(self.site())
        hut = next(way.destination for way in self.plains.exits if way.key == "hut")
        self.assertEqual(hut.wood, "oak")
        self.stock_up()
        self.call(CmdBuild(), "hut", "There is already a hut here.")

    def test_work_done_is_not_lost(self):
        self.stock_up()
        self.call(CmdBuild(), "hut", "You start building a hut.")
        self.finish()
        self.finish()
        self.char1.actions.interrupt()
        self.assertAlmostEqual(self.site().minutes_done, 60, delta=1)
        self.assertIn("What is left of setting up the frame is about 2 hours", self.site().return_appearance(self.char1))
        proximity.step_away(self.char1)
        self.call(CmdBuild(), "hut", "There is a half-built hut here. Approach it")

    def test_for_a_while(self):
        self.stock_up()
        self.call(CmdBuild(), "hut 1h", "You start building a hut.")
        self.finish()
        self.assertTrue(self.char1.actions.busy)
        with patch("world.actions.action.Action.time_left", return_value=0):
            self.finish()
        self.assertFalse(self.char1.actions.busy)
        self.assertAlmostEqual(self.site().minutes_done, 60, delta=1)

    def test_make_shelter_builds_a_lean_to(self):
        self.lay("typeclasses.light.Firewood", "firewood", count=2)
        self.lay(POLE, count=2, wood="oak")
        self.call(CmdMake(), "shelter", "You start building a lean-to.")
        self.work()
        self.assertIn("lean-to", self.keys())

    def test_a_cabin_takes_an_axe(self):
        next(obj for obj in self.char1.contents if obj.key == "stone axe").delete()
        self.lay(LOG, count=16, wood="pine")
        self.call(CmdBuild(), "cabin", "You need an axe for this.")

    def test_no_house_inside_a_house(self):
        self.char1.move_to(self.room1, quiet=True)
        self.stock_up()
        self.call(CmdBuild(), "hut", "You need to be out in the open to build a hut.")


class TestLivingInIt(BuildingTestCase):
    def test_dry_still_and_milder_than_outside(self):
        hut = self.hut()
        weather.hold("storm")
        self.char1.move_to(hut, quiet=True)
        self.assertIsNone(reaching(self.char1))
        self.plains.fixed_air = -8.0
        self.assertAlmostEqual(hut.air, -8 + 20 * 0.3)
        self.plains.fixed_air = 32.0
        self.assertLess(hut.air, 32)
        before = air_around(self.char1)
        fire = self.lay("typeclasses.light.Campfire", "campfire")
        fire.kindle(36000)
        self.assertAlmostEqual(air_around(self.char1) - before, 14, places=3)

    def test_light_by_day(self):
        hut = self.hut()
        self.assertGreater(hut.light.level, 20)
        self.assertIn("Bent poles", hut.return_appearance(self.char1))

    def test_a_bed_beats_the_floor(self):
        hut = self.hut()
        self.char1.move_to(hut, quiet=True)
        self.assertEqual(sleep_quality(self.char1), BARE_FLOOR_SLEEP)
        self.lay(POLE, count=4, wood="ash")
        self.lay(CORD, "cord", count=2)
        self.call(CmdBuild(), "bed", "You start building a bed.")
        self.work()
        self.assertEqual(sleep_quality(self.char1), 1.0)

    def test_a_chest_holds_a_lot(self):
        self.lay(PLANK, count=5, wood="oak")
        self.lay(CORD, "cord")
        self.call(CmdBuild(), "chest", "You start building a wooden chest.")
        self.work()
        chest = next(obj for obj in self.plains.contents if obj.key == "wooden chest")
        self.assertFalse(chest.access(self.char2, "get"))
        self.assertTrue(self.lay(PLANK, wood="oak").move_to(chest, quiet=True))


class TestAgeing(BuildingTestCase):
    def test_oak_outlasts_willow(self):
        hut = self.hut()
        hut.built_at -= 720 * 86400
        self.assertAlmostEqual(hut.age, 1 / 3, places=2)
        hut.wood = "willow"
        self.assertGreater(hut.age, 1)

    def test_it_sags_can_be_repaired_and_in_the_end_falls(self):
        hut = self.hut()
        self.call(CmdRepair(), "hut", "The hut is as good as new.")
        hut.built_at -= 720 * 3 * 86400 * 0.8
        self.assertIn("The roof sags", hut.return_appearance(self.char1))
        self.call(CmdRepair(), "hut", "You need 3 poles to repair the hut.")
        self.lay(POLE, count=3, wood="oak")
        self.call(CmdRepair(), "hut", "You start repairing the hut.")
        self.finish()
        self.assertLess(hut.age, 0.01)

        self.char1.move_to(hut, quiet=True)
        stone = self.lay("typeclasses.tools.Stone", "stone")
        hut.built_at -= 720 * 3 * 86400 * 1.1
        wear_down()
        self.assertIsNone(hut.pk)
        self.assertEqual(self.char1.location, self.plains)
        self.assertEqual(stone.location, self.plains)
        self.assertFalse([way for way in self.plains.exits if way.key == "hut"])

    def test_you_cannot_repair_what_is_not_there(self):
        self.call(CmdRepair(), "cabin", "There is no log cabin here to repair.")
        self.call(CmdRepair(), "moon", "You don't know how to repair that.")
