"""Region features one may miss, places that stop a journey, nested places, fires far off."""

from unittest.mock import patch

from evennia import create_object

from world.geography import noticing, travel
from world.geography.atlas import ATLAS, STARTER_MAP, distance
from world.geography.biomes import get_biome
from world.geography.commands import CmdRegion, CmdTravel
from world.geography.lattice import Hex, region_center
from world.geography.places import LocalPlace, add_local_place, connect, ensure_area, starting_area
from world.geography.search import Search
from world.geography.view import view_toward
from world.geography.worldmap import draw_map, region_biome, region_feature, seed_starter_map
from evennia.utils.test_resources import EvenniaCommandTest

from .daylight import keep_daylight


class LandTestCase(EvenniaCommandTest):
    character_typeclass = "typeclasses.characters.Character"

    def setUp(self):
        super().setUp()
        keep_daylight(self)
        seed_starter_map()
        self.oak = ensure_area(region_center(Hex(0, 0)))
        self.north = ensure_area(self.oak.cell + Hex(0, -1))
        self.char1.stop_metabolism()
        self.char1.stop_wildlife()
        self.char1.permissions.clear()
        superuser = patch.object(type(self.char1), "is_superuser", False)
        superuser.start()
        self.addCleanup(superuser.stop)

    def walk_in(self, luck):
        with (
            patch("world.geography.noticing.UNTRAINED", 0.65),
            patch("world.geography.noticing.random.random", return_value=luck),
        ):
            self.char1.move_to(self.oak, quiet=True)


class TestFeatures(LandTestCase):
    def test_the_untrained_may_walk_past_it(self):
        self.walk_in(0.9)
        self.assertFalse(noticing.has_noticed(self.char1, self.oak))
        self.assertNotIn("oak", self.oak.get_display_name(self.char1).lower())
        self.assertNotIn("lone oak", self.oak.return_appearance(self.char1))

    def test_noticed_it_stays_so(self):
        self.walk_in(0.1)
        self.assertEqual(self.oak.get_display_name(self.char1), "Lone oak on a low rise")
        self.char1.move_to(self.north, quiet=True)
        self.walk_in(0.99)
        self.assertIn("lone oak", self.oak.return_appearance(self.char1))

    def test_a_novice_in_the_wild_never_misses_it(self):
        self.char1.set_skill_value("wilderness", 1)
        self.walk_in(0.95)
        self.assertTrue(noticing.has_noticed(self.char1, self.oak))

    def test_searching_finds_it(self):
        self.walk_in(0.9)
        self.char1.actions.start(Search)
        with patch.object(self.char1, "msg") as msg, patch("world.actions.seek.random", return_value=0.99):
            self.char1.actions.current.finish_step()
        self.assertIn("You notice a lone oak on a low rise.", str(msg.call_args_list))
        self.assertTrue(noticing.has_noticed(self.char1, self.oak))

    def test_places_known_from_before_keep_their_name(self):
        self.char1.attributes.add("known_routes", {self.oak.id: [self.north.id]}, category="geography")
        self.assertTrue(noticing.has_noticed(self.char1, self.oak))

    def test_from_a_mile_off(self):
        self.char1.move_to(self.north, quiet=True)
        self.assertNotIn("lone oak", view_toward(self.north, "south", self.char1))
        self.char1.set_skill_value("wilderness", 1)
        self.assertIn("lone oak", view_toward(self.north, "south", self.char1))

    def test_a_fire_shows_from_the_next_area(self):
        fire = create_object("typeclasses.light.Campfire", key="campfire", location=self.oak)
        self.assertNotIn("smoke", view_toward(self.north, "south", self.char1))
        fire.kindle(36000)
        self.assertIn("a thread of smoke rises there", view_toward(self.north, "south", self.char1))
        with patch("world.gameclock.sunlight_level", return_value=0):
            self.assertIn("a fire glows there", view_toward(self.north, "south", self.char1))


class TestDiscoveries(LandTestCase):
    def test_a_new_place_stops_a_journey_once_and_it_can_go_on(self):
        self.char1.move_to(self.oak, quiet=True)
        for way in list(self.north.exits):
            if isinstance(way.destination, LocalPlace):
                way.delete()
        add_local_place(self.north, get_biome("mountains").places[0], "a cave", "Dark.")
        self.call(CmdTravel(), "on", "You were not on your way anywhere.")
        self.call(CmdTravel(), "north")
        with patch.object(self.char1, "msg") as msg:
            travel.current_journey(self.char1).finish_step()
        self.assertIn("You come upon a cave and stop to look.", str(msg.call_args_list))
        self.assertFalse(self.char1.actions.busy)
        self.call(CmdTravel(), "on")
        self.assertEqual(travel.current_journey(self.char1).direction, "north")
        self.assertIsNone(noticing.come_upon_place(self.char1, self.north))

    def test_caves_go_deeper(self):
        with patch("world.geography.places.random.Random") as rng:
            rng.return_value.random.return_value = 0.0
            cave = add_local_place(self.north, get_biome("mountains").places[0], "a cave", "Dark.")
        passage = next(way.destination for way in cave.exits if way.key == "passage")
        chamber = next(way.destination for way in passage.exits if way.key == "chamber")
        self.assertEqual(chamber.parent, passage)
        self.assertEqual(passage.parent, cave)


class TestAtlas(LandTestCase):
    def test_every_region_has_a_biome_and_a_feature(self):
        self.assertEqual(len(ATLAS), 91)
        self.assertEqual(len(STARTER_MAP), 19)
        for place, (biome, feature) in ATLAS.items():
            self.assertIsNotNone(get_biome(biome), place)
            self.assertTrue(feature, place)
            self.assertLessEqual(distance(*place), 5)
        features = [feature for biome, feature in ATLAS.values() if biome != "sea"]
        self.assertEqual(len(features), len(set(features)))

    def test_neighbours_make_sense(self):
        for (q, r), (biome, _feature) in ATLAS.items():
            around = {ATLAS[(q + dq, r + dr)][0] for dq, dr in ((1, 0), (1, -1), (0, -1), (-1, 0), (-1, 1), (0, 1)) if (q + dq, r + dr) in ATLAS}
            if biome == "beach":
                self.assertIn("sea", around, (q, r))
            if biome == "marsh":
                self.assertNotIn("mountains", around, (q, r))
            self.assertTrue(around & {biome, "hills", "plains", "sea"}, (q, r))

    def test_builders_draw_regions_and_seeding_keeps_them(self):
        self.char1.move_to(self.oak, quiet=True)
        self.call(CmdRegion(), "0,0", "Region 0,0: plains, a lone oak on a low rise.")
        self.call(CmdRegion(), "9,9 = forest", "Every region needs a feature")
        self.call(CmdRegion(), "9,9 = lava, x", "There is no biome called 'lava'.")
        self.call(CmdRegion(), "here = hills, a crooked oak", "Region 0,0 is now hills, a crooked oak.")
        seed_starter_map()
        self.assertEqual(region_biome(Hex(0, 0)).key, "hills")
        self.assertEqual(region_feature(Hex(0, 0)), "a crooked oak")
        self.assertIn("@", self.call(CmdRegion(), ""))
        self.assertIn("M", draw_map())

    def test_new_characters_begin_on_the_map(self):
        self.assertEqual(starting_area(), self.oak)
        self.account.at_post_create_character(self.char2)
        self.assertEqual(self.char2.location, self.oak)
        self.assertTrue(connect(self.oak, self.north).travel_minutes)
