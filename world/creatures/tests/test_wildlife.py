from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaTest

from world.creatures.flee import Flee
from world.geography import proximity
from world.geography.approach import Approach
from world.geography.lattice import Hex, region_center
from world.geography.places import connect, ensure_area
from world.geography.search import Search
from world.geography.worldmap import seed_starter_map

START = region_center(Hex(0, 0))


class WildlifeTestCase(EvenniaTest):
    def setUp(self):
        super().setUp()
        seed_starter_map()
        self.plains = ensure_area(START)
        self.forest = ensure_area(region_center(Hex(1, -1)))
        self.alice = create_object("world.living.people.Person", key="alice", location=self.plains)
        self.hare = create_object("world.creatures.animals.Hare", key="hare", location=self.plains)
        self.horse = create_object("world.creatures.animals.Horse", key="horse", location=self.plains)

    def roll(self, value):
        return patch("world.creatures.behavior.random.random", return_value=value)


class TestSlippingOutOfSight(WildlifeTestCase):
    def test_a_hare_slips_away_far_more_easily_than_a_horse(self):
        with self.roll(0.3):
            self.hare.slip_out_of_sight()
            self.horse.slip_out_of_sight()
        self.assertFalse(self.hare.access(self.alice, "view"))
        self.assertTrue(self.horse.access(self.alice, "view"))

    def test_cover_makes_it_easier(self):
        self.alice.move_to(self.forest, quiet=True)
        self.horse.move_to(self.forest, quiet=True)
        with self.roll(0.02):
            self.horse.slip_out_of_sight()
        self.assertFalse(self.horse.access(self.alice, "view"))

    def test_nobody_loses_what_is_right_by_them(self):
        proximity.approach(self.alice, self.horse)
        with self.roll(0.0):
            self.horse.slip_out_of_sight()
        self.assertTrue(self.horse.access(self.alice, "view"))

    def test_wandering_may_take_it_out_of_sight(self):
        with self.roll(0.0):
            self.hare.wander()
        self.assertFalse(self.hare.access(self.alice, "view"))
        self.assertEqual(self.hare.location, self.plains)

    def test_coming_back_into_the_area_sees_it_afresh(self):
        proximity.lose_sight_of(self.alice, self.horse)
        north = ensure_area(START + Hex(0, -1))
        connect(self.plains, north).at_traverse(self.alice, north)
        connect(north, self.plains).at_traverse(self.alice, self.plains)
        self.assertTrue(self.horse.access(self.alice, "view"))


class TestFright(WildlifeTestCase):
    def test_a_wild_animal_notices_people_and_bolts(self):
        with self.roll(0.0):
            self.assertTrue(self.hare.keep_watch())
        self.assertIsInstance(self.hare.actions.current, Flee)

    def test_tame_animals_do_not_take_fright(self):
        with self.roll(0.0):
            self.assertFalse(self.horse.keep_watch())

    def test_close_by_is_much_easier_to_notice(self):
        with self.roll(0.6):
            self.assertFalse(self.hare.notices(self.alice))
            self.assertTrue(self.hare.notices(self.alice, close=True))

    def test_fleeing_almost_surely_loses_it(self):
        with self.roll(0.9):
            self.hare.flee()
            self.hare.actions.current.finish_step()
        self.assertFalse(self.hare.access(self.alice, "view"))

    def test_someone_walking_in_may_startle_it(self):
        north = ensure_area(START + Hex(0, -1))
        bob = create_object("world.living.people.Person", key="bob", location=north)
        with self.roll(0.0):
            connect(north, self.plains).at_traverse(bob, self.plains)
        self.assertIsInstance(self.hare.actions.current, Flee)

    def test_approaching_a_wild_animal_scares_it_off(self):
        self.alice.actions.start(Approach, target_id=self.hare.id)
        with self.roll(0.0), patch.object(self.alice, "msg") as msg:
            self.alice.actions.current.finish_step()
        self.assertFalse(proximity.together(self.alice, self.hare))
        self.assertIn("You don't get close enough.", str(msg.call_args_list))
        self.assertIsInstance(self.hare.actions.current, Flee)


class TestFindingAgain(WildlifeTestCase):
    def test_search_spots_it_again_without_bringing_you_close(self):
        proximity.lose_sight_of(self.alice, self.horse)
        action = self.alice.actions.start(Search)
        with patch("world.actions.seek.random", return_value=0.0), patch.object(self.alice, "msg") as msg:
            action.finish_step()
        self.assertTrue(self.horse.access(self.alice, "view"))
        self.assertFalse(proximity.together(self.alice, self.horse))
        self.assertIn("You spot horse again.", str(msg.call_args_list))

    def test_wary_animals_are_harder_to_find(self):
        action = self.alice.actions.start(Search)
        self.assertLess(action.chance(self.hare), action.chance(self.horse))
