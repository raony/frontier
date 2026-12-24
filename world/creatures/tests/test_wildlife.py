from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaTest

from world.creatures import wildlife
from world.creatures.flee import Flee
from world.geography import proximity
from world.geography.approach import Approach
from world.geography.lattice import Hex, region_center
from world.geography.places import connect, ensure_area
from world.geography.search import Search
from world.geography.worldmap import region_tile, seed_starter_map
from world.geography.tests.daylight import keep_daylight

START = region_center(Hex(0, 0))


class WildlifeTestCase(EvenniaTest):
    def setUp(self):
        super().setUp()
        keep_daylight(self)
        seed_starter_map()
        self.plains = ensure_area(START)
        self.forest = ensure_area(region_center(Hex(1, -1)))
        self.alice = create_object("world.living.people.Person", key="alice", location=self.plains)
        self.hare = create_object("world.creatures.animals.Hare", key="hare", location=self.plains)
        self.horse = create_object("world.creatures.animals.Horse", key="horse", location=self.plains)
        proximity.catch_sight_of(self.alice, self.hare)
        proximity.catch_sight_of(self.alice, self.horse)

    def roll(self, value):
        return patch("random.random", return_value=value)


class TestNoticing(WildlifeTestCase):
    def test_animals_must_be_noticed_on_coming_into_an_area(self):
        north = ensure_area(START + Hex(0, -1))
        with self.roll(0.99):
            connect(self.plains, north).at_traverse(self.alice, north)
            connect(north, self.plains).at_traverse(self.alice, self.plains)
        self.assertFalse(self.horse.access(self.alice, "view"))
        self.assertFalse(self.hare.access(self.alice, "view"))

    def test_a_horse_stands_out_a_hare_does_not(self):
        horse = proximity.notice_chance(self.alice, self.horse)
        hare = proximity.notice_chance(self.alice, self.hare)
        self.assertGreater(horse, 0.85)
        self.assertLess(hare, 0.6)

    def test_a_keen_eye_notices_more(self):
        before = proximity.notice_chance(self.alice, self.hare)
        self.alice.abilities.set("perception", 1.5)
        self.assertGreater(proximity.notice_chance(self.alice, self.hare), before)

    def test_cover_hides_and_closeness_reveals(self):
        open_land = proximity.notice_chance(self.alice, self.hare)
        close = proximity.notice_chance(self.alice, self.hare, close=True)
        self.alice.move_to(self.forest, quiet=True)
        self.hare.move_to(self.forest, quiet=True)
        self.assertLess(proximity.notice_chance(self.alice, self.hare), open_land)
        self.assertGreater(close, open_land)

    def test_people_are_always_seen(self):
        bob = create_object("world.living.people.Person", key="bob", location=self.plains)
        self.assertTrue(bob.access(self.alice, "view"))

    def test_onlookers_may_notice_it_later(self):
        proximity.lose_sight_of(self.alice, self.horse)
        with self.roll(0.0), patch.object(self.alice, "msg") as msg:
            proximity.get_noticed(self.horse)
        self.assertTrue(self.horse.access(self.alice, "view"))
        self.assertIn("You notice horse in the distance.", str(msg.call_args_list))

    def test_stepping_away_keeps_it_in_sight(self):
        proximity.lose_sight_of(self.alice, self.horse)
        proximity.approach(self.alice, self.horse)
        proximity.step_away(self.alice)
        self.assertTrue(self.horse.access(self.alice, "view"))


class TestSlippingOutOfSight(WildlifeTestCase):
    def test_a_hare_slips_away_far_more_easily_than_a_horse(self):
        with self.roll(0.3):
            self.horse.slip_out_of_sight()
            self.hare.slip_out_of_sight()
        self.assertTrue(self.horse.access(self.alice, "view"))
        self.assertFalse(self.hare.access(self.alice, "view"))

    def test_a_keen_eye_keeps_it(self):
        self.alice.abilities.set("perception", 2.0)
        with self.roll(0.3):
            self.hare.slip_out_of_sight()
        self.assertTrue(self.hare.access(self.alice, "view"))

    def test_nobody_loses_what_is_right_by_them(self):
        proximity.approach(self.alice, self.horse)
        with self.roll(0.0):
            self.horse.slip_out_of_sight()
        self.assertTrue(self.horse.access(self.alice, "view"))

    def test_tame_animals_stay_when_out_of_sight(self):
        with self.roll(0.0):
            self.horse.slip_out_of_sight()
        self.assertFalse(self.horse.access(self.alice, "view"))
        self.assertIsNotNone(self.horse.pk)

    def test_wild_animals_keep_to_their_area(self):
        north = ensure_area(START + Hex(0, -1))
        connect(self.plains, north)
        with self.roll(0.9):
            self.hare.wander()
        self.assertEqual(self.hare.location, self.plains)


class TestFright(WildlifeTestCase):
    def test_a_wild_animal_notices_people_and_bolts(self):
        with self.roll(0.0):
            self.assertTrue(self.hare.keep_watch())
        self.assertIsInstance(self.hare.actions.current, Flee)

    def test_tame_animals_do_not_take_fright(self):
        with self.roll(0.0):
            self.assertFalse(self.horse.keep_watch())

    def test_close_by_is_much_easier_to_notice(self):
        self.alice.move_to(self.forest, quiet=True)
        self.hare.move_to(self.forest, quiet=True)
        with self.roll(0.8):
            self.assertFalse(self.hare.notices(self.alice))
            self.assertTrue(self.hare.notices(self.alice, close=True))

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


class TestWildGame(WildlifeTestCase):
    def test_game_follows_the_forage_around(self):
        small, big = wildlife.region_game(Hex(1, -1))
        self.assertEqual(small, 3.0)
        self.assertLess(big, small)
        sea_small, sea_big = wildlife.region_game(Hex(-2, 1))
        self.assertEqual(sea_small, 0.0)

    def test_region_game_can_be_set(self):
        region_tile(Hex(0, 0)).db.small_game = 0.0
        self.assertEqual(wildlife.region_game(Hex(0, 0))[0], 0.0)

    def test_coming_upon_game(self):
        with self.roll(0.0), patch.object(self.alice, "msg") as msg:
            found = wildlife.come_upon_game(self.alice)
        self.assertIsNotNone(found)
        self.assertTrue(wildlife.is_wild_game(found))
        self.assertIn(found.key, ("hare", "deer"))
        self.assertIn(f"You notice {found.key} in the distance.", str(msg.call_args_list))

    def test_nothing_is_noticed_in_the_dark(self):
        proximity.lose_sight_of(self.alice, self.horse)
        self.alice.vision.disable()
        with self.roll(0.0):
            self.assertIsNone(wildlife.come_upon_game(self.alice))
            self.assertEqual(proximity.look_about(self.alice), [])
            self.assertEqual(proximity.get_noticed(self.horse), [])

    def test_nothing_turns_up_on_a_bad_roll_or_with_no_game(self):
        with self.roll(0.99):
            self.assertIsNone(wildlife.come_upon_game(self.alice))
        sea_shore = ensure_area(region_center(Hex(-1, 1)))
        self.alice.move_to(sea_shore, quiet=True)
        with self.roll(0.0):
            self.assertIsNone(wildlife.come_upon_game(self.alice))

    def test_game_that_turns_up_may_bolt_at_once(self):
        with patch("random.random", return_value=0.0):
            hare = wildlife.spawn(self.plains, "hare", self.alice)
        self.assertIsInstance(hare.actions.current, Flee)

    def test_found_game_is_seen_by_its_finder(self):
        with patch("random.random", return_value=0.99):
            deer = wildlife.spawn(self.plains, "deer", self.alice)
        self.assertTrue(deer.access(self.alice, "view"))
        self.assertFalse(deer.metabolism_running)

    def test_game_is_gone_once_nobody_sees_it(self):
        with patch("random.random", return_value=0.99):
            deer = wildlife.spawn(self.plains, "deer", self.alice)
        north = ensure_area(START + Hex(0, -1))
        connect(self.plains, north).at_traverse(self.alice, north)
        self.assertIsNone(deer.pk)

    def test_dead_game_stays(self):
        with patch("random.random", return_value=0.99):
            deer = wildlife.spawn(self.plains, "deer", self.alice)
        deer.die()
        proximity.lose_sight_of(self.alice, deer)
        self.assertFalse(wildlife.fade_if_unseen(deer))
        self.assertIsNotNone(deer.pk)

    def test_the_wildlife_ticker_runs_for_people(self):
        self.assertTrue(self.alice.attributes.get("ticker_interval", category="wildlife"))


class TestFleeingForGood(WildlifeTestCase):
    def test_an_animal_that_fades_as_it_flees_takes_its_action_with_it(self):
        deer = wildlife.spawn(self.plains, "deer", self.alice, wary=False)
        deer.flee()
        action = deer.actions.current
        with self.roll(0.0), patch("world.creatures.flee.LEAVES_AREA", 0.0):
            action.finish_step()
        self.assertIsNone(deer.pk)
        self.assertIsNone(action.pk)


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
