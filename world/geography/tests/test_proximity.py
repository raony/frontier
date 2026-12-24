from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaCommandTest, EvenniaTest

from commands.forage import Forage
from world.equipment.commands.carry import CmdGet
from world import gameclock
from world.geography import proximity
from world.geography.approach import Approach
from world.geography.search import Search
from world.geography.commands import CmdApproach, CmdSearch, CmdStepAway
from world.geography.lattice import Hex, region_center
from world.geography.places import connect, ensure_area
from world.geography.worldmap import seed_starter_map
from world.geography.tests.daylight import keep_daylight

START = region_center(Hex(0, 0))


class ProximityTestCase(EvenniaTest):
    def setUp(self):
        super().setUp()
        keep_daylight(self)
        seed_starter_map()
        self.area = ensure_area(START)
        self.alice = create_object("world.living.people.Person", key="alice", location=self.area)
        self.bob = create_object("world.living.people.Person", key="bob", location=self.area)
        self.horse = create_object("world.creatures.animals.Horse", key="horse", location=self.area)
        self.stick = create_object("typeclasses.objects.Item", key="stick", location=self.area)
        for viewer in (self.alice, self.bob):
            proximity.catch_sight_of(viewer, self.horse)


class TestSpots(ProximityTestCase):
    def test_nobody_starts_together(self):
        self.assertFalse(proximity.together(self.alice, self.bob))
        self.assertIsNone(proximity.spot_of(self.alice))

    def test_approaching_makes_a_spot_and_stepping_away_dissolves_it(self):
        proximity.approach(self.alice, self.bob)
        self.assertTrue(proximity.together(self.alice, self.bob))
        proximity.step_away(self.alice)
        self.assertIsNone(proximity.spot_of(self.alice))
        self.assertIsNone(proximity.spot_of(self.bob))

    def test_a_third_joins_the_same_spot(self):
        proximity.approach(self.alice, self.bob)
        proximity.approach(self.horse, self.alice)
        self.assertTrue(proximity.together(self.horse, self.bob))
        proximity.step_away(self.alice)
        self.assertTrue(proximity.together(self.horse, self.bob))

    def test_leaving_the_area_dissolves_the_spot(self):
        proximity.approach(self.alice, self.bob)
        self.alice.move_to(self.room1, quiet=True)
        self.assertIsNone(proximity.spot_of(self.bob))

    def test_whoever_you_lead_comes_along(self):
        proximity.approach(self.alice, self.horse)
        self.horse.led_by_id = self.alice.id
        proximity.approach(self.alice, self.bob)
        self.assertTrue(proximity.together(self.horse, self.bob))

    def test_a_led_animal_arrives_with_its_leader(self):
        north = ensure_area(START + Hex(0, -1))
        proximity.approach(self.alice, self.horse)
        self.horse.led_by_id = self.alice.id
        connect(self.area, north).at_traverse(self.alice, north)
        self.assertEqual(self.horse.location, north)
        self.assertTrue(proximity.together(self.alice, self.horse))

    def test_rooms_without_spots_keep_everyone_together(self):
        self.alice.move_to(self.room1, quiet=True)
        self.bob.move_to(self.room1, quiet=True)
        self.assertTrue(proximity.together(self.alice, self.bob))


class TestSmallThings(ProximityTestCase):
    def test_an_item_lying_apart_is_out_of_sight(self):
        self.assertFalse(self.stick.access(self.alice, "view"))
        self.assertIsNone(self.alice.search("stick", quiet=True) or None)

    def test_dropping_puts_it_by_you_and_only_whoever_left_it_remembers(self):
        self.stick.move_to(self.alice, quiet=True)
        self.stick.move_to(self.area, quiet=True, move_type="drop")
        self.assertTrue(proximity.together(self.alice, self.stick))
        self.assertTrue(self.stick.access(self.alice, "view"))
        self.assertFalse(self.stick.access(self.bob, "view"))
        proximity.step_away(self.alice)
        self.assertTrue(self.stick.access(self.alice, "view"))
        self.assertFalse(self.stick.access(self.bob, "view"))
        self.stick.move_to(self.bob, quiet=True)
        self.stick.move_to(self.area, quiet=True)
        self.assertIn("stick", self.alice.at_look(self.area))

    def test_coming_back_you_remember_where_it_lies_for_a_while(self):
        self.stick.move_to(self.alice, quiet=True)
        self.stick.move_to(self.area, quiet=True, move_type="drop")
        self.alice.move_to(self.room1, quiet=True)
        self.alice.move_to(self.area, quiet=True)
        self.assertTrue(self.stick.access(self.alice, "view"))
        later = gameclock.now_seconds() + 11 * 86400
        with patch("world.geography.memory.gameclock.now_seconds", return_value=later):
            self.assertFalse(self.stick.access(self.alice, "view"))

    def test_what_someone_took_and_dropped_elsewhere_is_not_remembered_there(self):
        self.stick.move_to(self.alice, quiet=True)
        self.stick.move_to(self.area, quiet=True, move_type="drop")
        elsewhere = ensure_area(self.area.cell + Hex(0, -1))
        self.stick.move_to(elsewhere, quiet=True, move_type="teleport")
        self.alice.move_to(elsewhere, quiet=True)
        self.assertFalse(self.stick.access(self.alice, "view"))

    def test_a_pile_left_behind_is_counted_and_can_be_approached(self):
        for _ in range(3):
            log = create_object("typeclasses.light.Firewood", key="firewood", location=self.alice)
            log.move_to(self.area, quiet=True, move_type="drop")
        proximity.step_away(self.alice)
        self.assertIn("(3)", self.alice.at_look(self.area))
        self.assertNotIn("together", self.alice.at_look(self.area))

    def test_a_thrown_thing_stays_in_the_throwers_sight_until_they_move_on(self):
        self.stick.move_to(self.alice, quiet=True)
        self.stick.move_to(self.area, quiet=True, move_type="throw")
        self.assertIsNone(proximity.spot_of(self.stick))
        self.assertTrue(self.stick.access(self.alice, "view"))
        self.assertFalse(self.stick.access(self.bob, "view"))
        proximity.approach(self.alice, self.bob)
        self.assertFalse(self.stick.access(self.alice, "view"))

    def test_busy_with_something_else_you_lose_sight_of_it(self):
        self.stick.move_to(self.alice, quiet=True)
        self.stick.move_to(self.area, quiet=True, move_type="throw")
        self.alice.actions.start(Approach, target_id=self.stick.id)
        self.assertTrue(self.stick.access(self.alice, "view"))
        self.alice.actions.current.finish_step()
        self.assertTrue(proximity.together(self.alice, self.stick))
        self.stick.move_to(self.alice, quiet=True)
        self.stick.move_to(self.area, quiet=True, move_type="throw")
        self.alice.actions.start(Forage)
        self.assertFalse(self.stick.access(self.alice, "view"))

    def test_people_and_noticed_creatures_are_seen_across_the_area(self):
        self.assertTrue(self.bob.access(self.alice, "view"))
        self.assertTrue(self.horse.access(self.alice, "view"))


class TestDisplay(ProximityTestCase):
    def test_look_separates_near_and_far(self):
        proximity.approach(self.bob, self.horse)
        self.stick.move_to(self.alice, quiet=True)
        self.stick.move_to(self.area, quiet=True, move_type="drop")
        seen = self.area.return_appearance(self.alice)
        self.assertIn("In the distance:", seen)
        self.assertIn("together", seen)
        self.assertIn("stick", seen)
        self.assertNotIn("Here with you", seen)
        self.assertNotIn("stick", self.area.return_appearance(self.bob))


class TestDrifting(ProximityTestCase):
    def test_an_unminded_animal_wanders_off_from_you(self):
        proximity.approach(self.bob, self.horse)
        self.assertTrue(self.horse.wander())
        self.assertFalse(proximity.together(self.bob, self.horse))
        self.assertEqual(self.horse.location, self.area)


class TestProximityCommands(EvenniaCommandTest):
    character_typeclass = "world.living.people.Person"

    def setUp(self):
        super().setUp()
        keep_daylight(self)
        seed_starter_map()
        self.area = ensure_area(START)
        self.char1.move_to(self.area, quiet=True)
        self.horse = create_object("world.creatures.animals.Horse", key="horse", location=self.area)
        proximity.catch_sight_of(self.char1, self.horse)

    def test_touching_needs_you_close(self):
        from world.creatures.commands import CmdLead

        self.call(CmdLead(), "horse", "Horse is too far away. Approach it first.")

    def test_approach_takes_time_then_you_can_touch(self):
        self.call(CmdApproach(), "horse", "You head toward horse.")
        action = self.char1.actions.current
        self.assertIsInstance(action, Approach)
        self.assertFalse(proximity.together(self.char1, self.horse))
        action.finish_step()
        self.assertTrue(proximity.together(self.char1, self.horse))
        self.call(CmdApproach(), "horse", "You are already by horse.")
        self.call(CmdStepAway(), "", "You step away.")
        self.call(CmdStepAway(), "", "There is nobody and nothing close by you.")

    def test_picking_up_what_lies_by_you(self):
        stick = create_object("typeclasses.objects.Item", key="stick", location=self.char1)
        stick.move_to(self.area, quiet=True, move_type="drop")
        self.call(CmdGet(), "stick", "You pick up")
        self.assertIsNone(proximity.spot_of(self.char1))

    def test_search_command(self):
        self.call(CmdSearch(), "for horse", "You can see horse from here.")
        self.call(CmdSearch(), "for stick", "You start searching the area for stick.")
        self.assertIsInstance(self.char1.actions.current, Search)

    def test_approach_indoors_is_pointless(self):
        self.char1.move_to(self.room1, quiet=True)
        self.horse.move_to(self.room1, quiet=True)
        self.call(CmdApproach(), "horse", "Horse is right here.")


class TestSearch(ProximityTestCase):
    def search(self, roll=0.0, **wanted):
        action = self.alice.actions.start(Search, **wanted)
        with patch("world.actions.seek.random", return_value=roll), patch.object(self.alice, "msg") as msg:
            action.finish_step()
        return " ".join(str(call.args[0] if call.args else call.kwargs.get("text")) for call in msg.call_args_list)

    def test_finding_something_lost_puts_you_by_it(self):
        self.search()
        self.assertTrue(proximity.together(self.alice, self.stick))
        self.assertTrue(self.stick.access(self.alice, "view"))

    def test_bad_luck_finds_nothing(self):
        self.assertIn("You search around but find nothing.", self.search(roll=0.99))
        self.assertFalse(self.stick.access(self.alice, "view"))

    def test_searching_for_something_else_does_not_turn_it_up(self):
        self.assertIn("find nothing", self.search(looking_for="knife"))
        self.search(looking_for="sti")
        self.assertTrue(proximity.together(self.alice, self.stick))

    def test_forest_is_harder_than_open_land(self):
        action = self.alice.actions.start(Search)
        open_land = action.chance(self.stick)
        forest = ensure_area(region_center(Hex(1, -1)))
        self.alice.move_to(forest, quiet=True)
        action = self.alice.actions.start(Search)
        self.assertLess(action.chance(self.stick), open_land)

    def test_searching_tires(self):
        before = self.alice.tiredness.value
        self.search(roll=0.99)
        self.assertGreater(self.alice.tiredness.value, before)
