"""Trees, timber, fibres and what is made of them."""

from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaCommandTest

from commands.hunting import CmdMake
from commands.woodwork import CmdChop, CmdCutPoles, CmdSplit, CmdStrip, CmdTrees
from world.geography import proximity
from world.geography.atlas import ATLAS
from world.geography.biomes import BIOMES, get_biome
from world.geography.forage import LandYield
from world.geography.lattice import Hex, region_center
from world.geography.places import ensure_area
from world.geography.tests.daylight import keep_daylight
from world.geography.worldmap import seed_starter_map
from world.woodwork import cutting
from world.woodwork.species import SPECIES, growing_in, split_species

PLAINS, FOREST, BEACH = Hex(0, 0), Hex(1, -1), next(Hex(*place) for place, (biome, _f) in ATLAS.items() if biome == "beach")


class WoodTestCase(EvenniaCommandTest):
    character_typeclass = "typeclasses.characters.Character"
    kinds = ("oak", "linden", "hazel", "yew")

    def setUp(self):
        super().setUp()
        keep_daylight(self)
        seed_starter_map()
        self.forest = ensure_area(region_center(FOREST))
        self.plains = ensure_area(region_center(PLAINS))
        self.char1.stop_metabolism()
        self.char1.stop_wildlife()
        self.char1.move_to(self.forest, quiet=True)
        for module in ("cutting", "species"):
            grows = patch(f"world.woodwork.{module}.growing_in", return_value=tuple(SPECIES[key] for key in self.kinds))
            grows.start()
            self.addCleanup(grows.stop)
        steady = patch("world.health.accidents.SLIP_PER_HOUR", 0)
        steady.start()
        self.addCleanup(steady.stop)

    def lay(self, typeclass, key="thing", count=1, wood=None):
        made = []
        for _ in range(count):
            obj = create_object(typeclass, key=key, location=self.char1.location)
            if wood:
                obj.set_wood(wood)
            if proximity.uses_spots(obj.location):
                proximity.join([obj], self.char1)
            made.append(obj)
        return made[0] if count == 1 else made

    def give(self, typeclass, key):
        obj = create_object(typeclass, key=key, location=None)
        obj.move_to(self.char1, quiet=True)
        return obj

    def keys(self):
        return [obj.key for obj in (*self.char1.contents, *self.char1.location.contents)]

    def finish(self):
        self.char1.actions.current.finish_step()


class TestSpecies(EvenniaCommandTest):
    def setUp(self):
        super().setUp()
        seed_starter_map()

    def test_biomes_name_real_trees(self):
        for biome in BIOMES.values():
            self.assertEqual(bool(biome.woods), biome.trees > 0, biome.key)
            for key, weight in biome.woods:
                self.assertIn(key, SPECIES)
                self.assertGreater(weight, 0)

    def test_an_area_always_has_the_same_few_kinds_of_its_biome(self):
        area = ensure_area(region_center(FOREST))
        kinds = growing_in(area)
        self.assertEqual(kinds, growing_in(area))
        self.assertTrue(2 <= len(kinds) <= 4)
        self.assertLessEqual({species.key for species in kinds}, {key for key, _weight in get_biome("forest").woods})
        common = dict(get_biome("forest").woods)
        self.assertEqual([common[s.key] for s in kinds], sorted((common[s.key] for s in kinds), reverse=True))
        self.assertEqual(growing_in(ensure_area(region_center(BEACH))), ())
        self.assertEqual(growing_in(self.room1), ())

    def test_the_trees_an_area_is_described_with_grow_there(self):
        area = ensure_area(region_center(FOREST))
        area.db.desc = "A mixed wood of yew and linden."
        self.assertLessEqual({"yew", "linden"}, {species.key for species in growing_in(area)})

    def test_kinds_are_picked_out_of_what_is_typed(self):
        self.assertEqual(split_species("yew bow"), (SPECIES["yew"], "bow"))
        self.assertEqual(split_species("oaks"), (SPECIES["oak"], ""))
        self.assertEqual(split_species("spear"), (None, "spear"))


class TestCutting(WoodTestCase):
    def test_what_grows_here(self):
        with patch("commands.woodwork.growing_in", return_value=(SPECIES["oak"], SPECIES["birch"])):
            told = self.call(CmdTrees(), "", "Growing here:")
        self.assertIn("oak: planks, buildings that last", told)
        self.assertIn("birch: nothing special", told)
        self.assertIn("here.", self.forest.return_appearance(self.char1))

    def test_felling_takes_an_axe_and_gives_logs(self):
        self.call(CmdChop(), "oak", "You need an axe to cut a tree down.", cmdstring="fell")
        self.give("typeclasses.tools.StoneAxe", "stone axe")
        self.call(CmdChop(), "oak", "You start felling a tree.", cmdstring="fell")
        self.finish()
        self.assertEqual(self.keys().count("oak log"), cutting.LOGS_PER_TREE)
        self.assertAlmostEqual(LandYield(self.forest, cutting.TREES).used, 1, places=2)

    def test_steel_is_quicker_than_stone_and_a_machete_is_for_poles(self):
        def seconds(action, tool):
            axe = self.give(f"typeclasses.tools.{tool}", tool)
            started = self.char1.actions.start(action)
            took = started.at_begin()
            self.char1.actions.interrupt(narrate=False)
            axe.delete()
            return took

        self.assertLess(seconds(cutting.FellTree, "SteelAxe"), 0.5 * seconds(cutting.FellTree, "StoneAxe"))
        self.assertGreater(seconds(cutting.FellTree, "Machete"), seconds(cutting.FellTree, "StoneAxe"))
        poles = {tool: seconds(cutting.CutPoles, tool) for tool in ("StoneKnife", "StoneAxe", "SteelAxe", "Machete")}
        self.assertEqual(sorted(poles, key=poles.get), ["Machete", "SteelAxe", "StoneAxe", "StoneKnife"])

    def test_shrubs_give_poles_not_logs(self):
        self.give("typeclasses.tools.StoneAxe", "stone axe")
        self.call(CmdChop(), "hazel", "Nothing but brush grows here", cmdstring="fell")
        self.call(CmdCutPoles(), "hazel poles", "You start cutting poles.")
        self.finish()
        self.assertEqual(self.keys().count("hazel pole"), cutting.POLES_PER_ROUND)
        self.call(CmdCutPoles(), "pine poles", "No pine grows here.")
        self.call(CmdCutPoles(), "bread", "Cut what?", cmdstring="cut")

    def test_only_brush_on_the_plains_and_nothing_on_the_shore(self):
        self.give("typeclasses.tools.StoneAxe", "stone axe")
        self.char1.move_to(self.plains, quiet=True)
        self.call(CmdChop(), "wood", "Nothing but brush grows here")
        self.call(CmdCutPoles(), "poles", "You start cutting poles.")
        self.char1.move_to(self.room1, quiet=True)
        with patch("world.woodwork.cutting.growing_in", return_value=()):
            self.call(CmdChop(), "wood", "There are no trees here to cut.")

    def test_a_place_can_be_cut_bare(self):
        self.give("typeclasses.tools.StoneAxe", "stone axe")
        LandYield(self.forest, cutting.TREES).take(1000)
        self.call(CmdChop(), "wood", "All the trees worth cutting here have been cut.")

    def test_firewood_burns_by_its_kind(self):
        self.give("typeclasses.tools.StoneAxe", "stone axe")
        self.call(CmdChop(), "oak", "You start chopping wood.", cmdstring="chop")
        self.finish()
        wood = [obj for obj in self.forest.contents if obj.key == "firewood"]
        self.assertEqual(len(wood), cutting.FIREWOOD_PER_TREE)
        self.assertEqual(wood[0].fuel_value, 1800 * 1.3)

    def test_logs_split_into_firewood_or_planks(self):
        self.lay("typeclasses.timber.Log", wood="oak")
        self.lay("typeclasses.timber.Log", wood="yew")
        self.call(CmdSplit(), "log", "You need an axe to split logs.")
        self.give("typeclasses.tools.SteelAxe", "steel axe")
        self.call(CmdSplit(), "yew log into planks", "That wood won't split into planks")
        self.call(CmdSplit(), "log into planks", "You start splitting logs.")
        self.finish()
        self.assertEqual(self.keys().count("oak plank"), cutting.PLANKS_PER_LOG)
        self.call(CmdSplit(), "log", "You start splitting logs.")
        self.finish()
        self.assertEqual(self.keys().count("firewood"), cutting.FIREWOOD_PER_LOG)
        self.call(CmdSplit(), "log", "There is no log by you to split.")

    def test_splitting_for_a_while_goes_through_the_pile(self):
        self.lay("typeclasses.timber.Log", count=3, wood="oak")
        self.give("typeclasses.tools.StoneAxe", "stone axe")
        self.call(CmdSplit(), "log 3h", "You start splitting logs.")
        for _ in range(3):
            self.finish()
        self.assertEqual(self.keys().count("firewood"), 3 * cutting.FIREWOOD_PER_LOG)
        self.assertFalse(self.char1.actions.busy)


class TestFibres(WoodTestCase):
    def test_from_bark_to_cord(self):
        self.call(CmdStrip(), "bark", "You need something sharp to strip bark with.")
        self.give("typeclasses.tools.StoneKnife", "stone knife")
        self.call(CmdStrip(), "oak", "The bark of oak only breaks into pieces.")
        self.call(CmdStrip(), "bark", "You start stripping bark.")
        self.finish()
        self.assertEqual(self.keys().count("bundle of bark strips"), 2)
        self.call(CmdMake(), "cord", "You need a bundle of fibres to make a cord.")
        self.call(CmdMake(), "fibres", "You start making a bundle of fibres.")
        self.finish()
        self.call(CmdMake(), "cord", "You start making a cord.")
        self.finish()
        self.assertIn("cord", self.keys())

    def test_nettles_do_as_well(self):
        self.lay("typeclasses.timber.Stalks", "bundle of nettles")
        self.call(CmdMake(), "fibers", "You start making a bundle of fibres.")


class TestMakingOfWood(WoodTestCase):
    def setUp(self):
        super().setUp()
        self.give("typeclasses.tools.StoneKnife", "stone knife")
        self.lay("typeclasses.tools.Cord", "cord")

    def made(self, name):
        return next(obj for obj in (*self.char1.contents, *self.forest.contents) if obj.key == name)

    def test_the_best_wood_at_hand_goes_into_a_bow(self):
        self.lay("typeclasses.timber.Pole", wood="willow")
        self.lay("typeclasses.timber.Pole", wood="yew")
        self.call(CmdMake(), "bow", "You start making a bow.")
        self.finish()
        self.assertAlmostEqual(self.made("yew bow").hunting_power, 1.2 * 1.3)
        self.assertIn("willow pole", self.keys())

    def test_or_the_kind_asked_for(self):
        self.lay("typeclasses.timber.Pole", wood="willow")
        self.lay("typeclasses.timber.Pole", wood="yew")
        self.call(CmdMake(), "oak bow", "You have no oak for that. You need a pole, a cord to make a bow.")
        self.call(CmdMake(), "willow bow", "You start making a bow.")
        self.finish()
        self.assertAlmostEqual(self.made("willow bow").hunting_power, 1.2 * 0.5)

    def test_a_better_point_keeps_the_shaft(self):
        self.lay("typeclasses.timber.Pole", wood="ash")
        self.call(CmdMake(), "spear", "You start making a spear.")
        self.finish()
        self.assertAlmostEqual(self.made("ash spear").hunting_power, 1.2)
        self.lay("typeclasses.tools.Stone", "stone")
        self.call(CmdMake(), "stone-tipped spear", "You start making a stone-tipped spear.")
        self.finish()
        self.assertAlmostEqual(self.made("stone-tipped spear").hunting_power, 1.35 * 1.2)

    def test_firewood_makes_no_spear(self):
        self.lay("typeclasses.light.Firewood", "firewood")
        self.call(CmdMake(), "spear", "You need a pole to make a spear.")
