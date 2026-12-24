from unittest.mock import patch

from evennia import create_object, search_object
from evennia.utils.test_resources import EvenniaCommandTest, EvenniaTest

from world.geography import travel
from world.actions import real_seconds
from world.actions.commands import CmdStop
from world.geography.commands import CmdTravel
from world.geography.generator import build_context, GENERATOR
from world.geography.lattice import Hex, region_center, region_of
from world.geography.memory import known_path, knows, remember_route
from world.geography.places import Area, LocalPlace, area_at, connect, ensure_area
from world.geography.worldmap import seed_starter_map
from typeclasses.rooms import ExternalRoom
from world.geography.tests.daylight import keep_daylight

START = region_center(Hex(0, 0))


class GeographyTestCase(EvenniaTest):
    def setUp(self):
        super().setUp()
        keep_daylight(self)
        seed_starter_map()
        self.start = ensure_area(START)
        self.person = create_object("world.living.people.Person", key="walker", location=self.start)

    def leg(self):
        travel.current_journey(self.person).finish_step()
        return travel.current_journey(self.person)


class TestAreas(GeographyTestCase):
    def test_area_is_generated_once_and_stays(self):
        self.assertIsInstance(self.start, Area)
        self.assertEqual(ensure_area(START), self.start)
        self.assertEqual(area_at(START), self.start)
        self.assertEqual(self.start.biome_key, "plains")
        self.assertEqual(self.start.temperature, 18)

    def test_region_centre_shows_its_feature(self):
        self.assertIn("a lone oak on a low rise", self.start.db.desc)

    def test_neighbouring_lands_are_on_the_horizon(self):
        context = build_context(START)
        self.assertIn("mountains", {horizon.biome.key for horizon in context.horizons})
        self.assertIn("To the north", GENERATOR.draft(context).desc)

    def test_generation_is_deterministic(self):
        context = build_context(Hex(1, 0))
        self.assertEqual(GENERATOR.draft(context).desc, GENERATOR.draft(context).desc)

    def test_sea_and_unmapped_land_have_no_area(self):
        sea = region_center(Hex(-2, 1))
        self.assertIsNone(ensure_area(sea))
        self.assertIsNone(ensure_area(region_center(Hex(9, 9))))

    def test_connecting_makes_compass_exits_both_ways(self):
        north = ensure_area(START + Hex(0, -1))
        exit_obj = connect(self.start, north)
        self.assertEqual(exit_obj.key, "north")
        self.assertIn("n", exit_obj.aliases.all())
        self.assertTrue(any(e.key == "south" and e.destination == self.start for e in north.exits))
        self.assertEqual(exit_obj.tiredness_cost, north.biome.mile_effort)

    def test_caves_hide_inside_mountain_areas(self):
        caves = []
        for cell in [region_center(Hex(0, -2)), *region_center(Hex(0, -2)).neighbors(), *region_center(Hex(-1, -1)).neighbors()]:
            area = ensure_area(cell)
            caves += [e.destination for e in area.exits if isinstance(e.destination, LocalPlace)]
        self.assertTrue(caves)
        cave = caves[0]
        self.assertEqual(cave.temperature, 10)
        self.assertIn(cave.parent.id, [a.id for a in Area.objects.all()])
        self.assertTrue(any(e.key == "out" for e in cave.exits))
        self.assertNotIsInstance(cave, ExternalRoom)


class TestTravel(GeographyTestCase):
    def test_heading_north_goes_until_the_land_changes(self):
        journey = travel.begin(self.person, mode="heading", heading=0.0, direction="north",
                               start_cell=self.start.cell_key, start_biome="plains")
        first = journey.exit.destination
        self.assertEqual(region_of(first.cell), region_of(START))
        self.assertAlmostEqual(journey.interval * journey.step_ticks, real_seconds(20 * 60), delta=journey.step_ticks)
        while self.leg():
            pass
        self.assertEqual(self.person.location.biome_key, "mountains")
        self.assertGreater(self.person.tiredness.value, 0)

    def test_heading_east_zigzags_into_the_forest(self):
        travel.begin(self.person, mode="heading", heading=90.0, direction="east",
                     start_cell=self.start.cell_key, start_biome="plains")
        while self.leg():
            pass
        self.assertEqual(self.person.location.biome_key, "forest")

    def test_zigzagging_east_takes_no_longer_than_a_straight_line(self):
        east = travel.begin(self.person, mode="heading", heading=90.0, direction="east",
                            start_cell=self.person.location.cell_key, start_biome="plains")
        slanted = east.plan_leg()
        east.mode = "path"
        east.path = [search_object(f"#{east.exit_id}")[0].destination.id]
        self.assertAlmostEqual(slanted / east.plan_leg(), 0.866, places=2)

    def test_heading_into_the_sea_stops_at_the_shore(self):
        travel.begin(self.person, mode="heading", heading=270.0, direction="west",
                     start_cell=self.start.cell_key, start_biome="plains")
        for _ in range(20):
            if not self.leg():
                break
        self.assertEqual(self.person.location.biome_key, "beach")

    def test_making_for_a_biome(self):
        travel.begin(self.person, mode="biome", target_biome="marsh", target_region=Hex(0, 2).key())
        for _ in range(20):
            if not self.leg():
                break
        self.assertEqual(self.person.location.biome_key, "marsh")

    def test_legs_take_game_time_by_terrain(self):
        north = ensure_area(START + Hex(0, -1))
        mountain_cell = region_center(Hex(0, -1))
        mountain = ensure_area(mountain_cell)
        below = ensure_area(mountain_cell + Hex(0, 1))
        to_north = connect(self.start, north)
        self.assertAlmostEqual(to_north.travel_seconds(self.person), 20 * 60)
        self.assertAlmostEqual(connect(below, mountain).travel_seconds(self.person), 50 * 60)
        remember_route(self.person, self.start, north)
        self.assertAlmostEqual(to_north.travel_seconds(self.person), 16 * 60)

    def test_riding_is_quicker(self):
        north = ensure_area(START + Hex(0, -1))
        horse = create_object("world.creatures.animals.Horse", key="horse", location=self.start)
        self.person.start_riding(horse)
        self.assertAlmostEqual(connect(self.start, north).travel_seconds(self.person), 15 * 60)

    def test_progress_bar_moves_along_the_leg(self):
        journey = travel.begin(self.person, mode="heading", heading=0.0, direction="north",
                               start_cell=self.start.cell_key, start_biome="plains")
        self.assertEqual(journey.progress_bar(), "X" + "." * 11)
        with patch.object(self.person, "msg") as msg:
            journey.at_repeat()
        self.assertEqual(journey.tick, 1)
        prompt = msg.call_args.kwargs["prompt"]
        self.assertTrue(prompt.startswith("Travelling north ."))
        self.assertIn("X", prompt)
        self.assertEqual(self.person.location, self.start)

    def test_walking_elsewhere_ends_the_journey(self):
        travel.begin(self.person, mode="heading", heading=0.0, direction="north",
                     start_cell=self.start.cell_key, start_biome="plains")
        self.person.move_to(self.room1, quiet=True)
        self.assertIsNone(travel.current_journey(self.person))

    def test_resting_ends_the_journey(self):
        travel.begin(self.person, mode="heading", heading=0.0, direction="north",
                     start_cell=self.start.cell_key, start_biome="plains")
        self.person.start_resting()
        self.assertIsNone(travel.current_journey(self.person))
        self.assertEqual(self.person.location, self.start)


class TestMemory(GeographyTestCase):
    def test_walking_remembers_the_way_and_can_follow_it_back(self):
        travel.begin(self.person, mode="heading", heading=0.0, direction="north",
                     start_cell=self.start.cell_key, start_biome="plains")
        while self.leg():
            pass
        self.assertTrue(knows(self.person, self.start))
        path = known_path(self.person, self.person.location, self.start)
        self.assertEqual(path[-1], self.start.id)
        travel.begin(self.person, mode="path", path=path)
        while self.leg():
            pass
        self.assertEqual(self.person.location, self.start)

    def test_nobody_else_knows_your_way(self):
        north = ensure_area(START + Hex(0, -1))
        connect(self.start, north).at_traverse(self.person, north)
        other = create_object("world.living.people.Person", key="other", location=north)
        self.assertTrue(knows(self.person, north))
        self.assertFalse(knows(other, north))


class TestTravelCommands(EvenniaCommandTest):
    character_typeclass = "world.living.people.Person"

    def setUp(self):
        super().setUp()
        keep_daylight(self)
        seed_starter_map()
        self.start = ensure_area(START)
        self.char1.move_to(self.start, quiet=True)

    def test_needs_open_land(self):
        self.char1.move_to(self.room1, quiet=True)
        self.call(CmdTravel(), "north", "You need to be out in the open to travel.")

    def test_set_off_and_stop(self):
        self.call(CmdTravel(), "n", "You set off north.")
        self.call(CmdTravel(), "", "You are travelling north.")
        self.call(CmdStop(), "", "You stop travelling.")
        self.call(CmdStop(), "", "You aren't doing anything.")

    def test_toward_a_land(self):
        self.call(CmdTravel(), "forest", "You set off toward the forest.")
        self.call(CmdTravel(), "plains", "You are already in the plains.")
        self.call(CmdTravel(), "sea", "You can't walk into the sea.")

    def test_unknown_place(self):
        self.call(CmdTravel(), "to nowhere", "You don't know any place called 'nowhere'.")
