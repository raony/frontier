from evennia import create_object
from evennia.utils.test_resources import EvenniaCommandTest

from world.geography import marks, proximity, travel
from world.geography.commands import CmdMark, CmdTravel, CmdUnmark
from world.geography.lattice import Hex, region_center
from world.geography.memory import known_path, leg_minutes, remember_route
from world.geography.places import connect, ensure_area
from world.geography.tests.daylight import keep_daylight
from world.geography.worldmap import seed_starter_map

START = region_center(Hex(0, 0))


class TestMarks(EvenniaCommandTest):
    character_typeclass = "world.living.people.Person"

    def setUp(self):
        super().setUp()
        keep_daylight(self)
        seed_starter_map()
        self.start = ensure_area(START)
        self.char1.move_to(self.start, quiet=True)
        self.char1.stop_metabolism()
        self.spring = create_object("world.physical.liquid.WaterSource", key="spring", location=self.start)

    def test_mark_a_thing_and_list_it(self):
        self.call(CmdMark(), "spring as base", "You mark spring as base.")
        self.assertEqual(marks.marks(self.char1)["base"], {"area": self.start.id, "target": self.spring.id})
        self.call(CmdMark(), "", f"Your marks:\n  base: spring, {self.start.key}")

    def test_marking_where_nothing_stands_leaves_a_mark_only_you_see(self):
        self.call(CmdMark(), "here as camp", "You mark the spot where you stand as camp.")
        marker = marks.target_of(marks.marks(self.char1)["camp"])
        self.assertIsInstance(marker, marks.Marker)
        self.assertTrue(proximity.together(self.char1, marker))
        self.assertTrue(marker.access(self.char1, "view"))
        self.assertFalse(marker.access(self.char2, "view"))
        self.call(CmdUnmark(), "camp", "You forget the mark camp.")
        self.assertIsNone(marker.pk)
        self.call(CmdUnmark(), "camp", "You have no mark by that name.")

    def test_marking_where_you_stand_by_something_marks_it(self):
        proximity.approach(self.char1, self.spring)
        self.call(CmdMark(), "base", "You mark spring as base.")

    def test_names_that_mean_something_else(self):
        self.call(CmdMark(), "here as north", "'north' already means a direction or a kind of land; pick another name.")
        self.call(CmdMark(), "here as forest", "'forest' already means a direction or a kind of land; pick another name.")

    def test_only_out_in_the_open(self):
        self.char1.move_to(self.room1, quiet=True)
        self.call(CmdMark(), "here as base", "You can only mark places out in the open.")

    def test_travel_to_a_mark_takes_you_there_and_up_to_it(self):
        self.call(CmdMark(), "spring as base", "You mark spring as base.")
        north = ensure_area(START + Hex(0, -1))
        connect(self.start, north)
        connect(north, self.start)
        remember_route(self.char1, self.start, north)
        self.char1.move_to(north, quiet=True)
        self.call(CmdTravel(), "base", "You set off toward base.|It will take about 20 minutes (3 min real time) at a walk.")
        journey = travel.current_journey(self.char1)
        journey.finish_step()
        self.assertEqual(self.char1.location, self.start)
        self.assertTrue(journey.approaching)
        self.assertEqual(journey.progress_label(), "Approaching base")
        journey.finish_step()
        self.assertIsNone(travel.current_journey(self.char1))
        self.assertTrue(proximity.together(self.char1, self.spring))
        self.call(CmdTravel(), "base", "You are already there.")

    def test_in_the_marked_area_you_just_walk_up(self):
        self.call(CmdMark(), "spring as base")
        self.call(CmdTravel(), "base", "You head toward spring.")

    def test_no_way_known(self):
        self.call(CmdMark(), "spring as base")
        far = ensure_area(START + Hex(0, -2))
        self.char1.move_to(far, quiet=True, move_type="teleport")
        self.call(CmdTravel(), "to base", "You don't remember a way there from here.")


class TestQuickestWay(EvenniaCommandTest):
    character_typeclass = "world.living.people.Person"

    def setUp(self):
        super().setUp()
        keep_daylight(self)
        seed_starter_map()

    def test_the_quickest_way_not_the_fewest_legs(self):
        a = ensure_area(START)
        b = ensure_area(START + Hex(1, 0))
        c = ensure_area(START + Hex(0, 1))
        d = ensure_area(START + Hex(1, 1))
        for origin, destination in ((a, b), (b, d), (a, c), (c, d)):
            connect(origin, destination)
            remember_route(self.char1, origin, destination)
        connect(a, b).travel_minutes = 200
        fewest = known_path(self.char1, a, d)
        quickest = known_path(self.char1, a, d, cost=leg_minutes)
        self.assertEqual(quickest, [c.id, d.id])
        self.assertEqual(len(fewest), 2)
