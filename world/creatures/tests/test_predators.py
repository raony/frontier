"""Wolves and bears: what brings them, what keeps them off, and fighting them."""

from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaCommandTest

from commands.fighting import CmdFight, CmdFlee, CmdScare
from world.creatures import predators
from world.creatures.animals import Dog
from world.creatures.predators import Fight, Prowl, bring, predators_in
from world.geography import proximity
from world.geography.lattice import Hex, region_center
from world.geography.places import ensure_area
from world.geography.tests.daylight import keep_daylight
from world.geography.worldmap import seed_starter_map

NEVER, ALWAYS = 0.9999, 0.0


def luck(value):
    return patch("world.creatures.predators.random.random", return_value=value)


class PredatorTestCase(EvenniaCommandTest):
    character_typeclass = "typeclasses.characters.Character"

    def setUp(self):
        super().setUp()
        keep_daylight(self)
        seed_starter_map()
        day = patch("world.creatures.predators.is_night", return_value=False)
        day.start()
        self.addCleanup(day.stop)
        self.area = ensure_area(region_center(Hex(0, 0)))
        self.char1.stop_metabolism()
        self.char1.move_to(self.area, quiet=True)

    def put(self, typeclass, key, by=True):
        obj = create_object(typeclass, key=key, location=self.area)
        if by:
            proximity.join([obj], self.char1)
        return obj

    def arm(self):
        spear = self.put("typeclasses.tools.Spear", "spear", by=False)
        spear.move_to(self.char1, quiet=True)
        return spear

    def light_fire(self):
        fire = self.put("typeclasses.light.Campfire", "campfire")
        fire.kindle(36000)
        return fire

    def wolf(self, count=1, attacking=False):
        leader = bring(self.area, "wolf", self.char1, count=count)
        leader.actions.current.attacking = attacking
        return leader

    def step(self, creature, value):
        with luck(value):
            creature.actions.current.finish_step()

    def told(self, creature, value):
        with patch.object(self.char1, "msg") as msg:
            self.step(creature, value)
        return " ".join(str(call.args[0] if call.args else call.kwargs.get("text")) for call in msg.call_args_list)


class TestWhatBringsThem(PredatorTestCase):
    def test_blood_meat_and_night_draw_them_and_fire_keeps_them_off(self):
        plain = predators.scent_chance(self.char1)
        self.assertGreater(plain, 0)
        with patch("world.creatures.predators.is_night", return_value=True):
            self.assertAlmostEqual(predators.scent_chance(self.char1), 2 * plain)
        meat = self.put("typeclasses.objects.Food", "raw venison")
        meat.food.set_calories(600)
        self.assertAlmostEqual(predators.scent_chance(self.char1), 2 * plain)
        self.light_fire()
        self.assertLess(predators.scent_chance(self.char1), plain)

    def test_a_pack_comes(self):
        with luck(ALWAYS):
            leader = predators.come_prowling(self.char1)
        self.assertEqual(leader.key, "wolf")
        self.assertGreaterEqual(len(leader.pack), 2)
        self.assertIsInstance(leader.actions.current, Prowl)
        with luck(ALWAYS):
            self.assertIsNone(predators.come_prowling(self.char1))

    def test_not_indoors(self):
        self.char1.move_to(self.room1, quiet=True)
        with luck(ALWAYS):
            self.assertIsNone(predators.come_prowling(self.char1))

    def test_bears_sleep_in_winter(self):
        with (
            luck(ALWAYS),
            patch("world.creatures.predators.season", return_value="winter"),
            patch.object(type(self.area), "biome") as biome,
        ):
            biome.predators = ("bear",)
            self.assertIsNone(predators.come_prowling(self.char1))


class TestProwling(PredatorTestCase):
    def test_comes_closer_then_attacks(self):
        wolf = self.wolf()
        self.assertIn("comes closer", self.told(wolf, ALWAYS))
        self.assertEqual(self.char1.injuries.wounds, [])
        told = self.told(wolf, ALWAYS)
        self.assertIn("The wolf attacks!", told)
        self.assertEqual(self.char1.injuries.wounds[0]["kind"], "bite")
        self.assertIsInstance(self.char1.actions.current, Fight)

    def test_loses_interest(self):
        wolf = self.wolf(count=3)
        with patch("world.creatures.predators.LEAVES", 1.0):
            self.step(wolf, 0.95)
        self.assertEqual(predators_in(self.area), [])

    def test_a_fire_keeps_it_off(self):
        self.light_fire()
        wolf = self.wolf()
        self.assertIn("Eyes gleam", self.told(wolf, 0.95))
        self.assertFalse(wolf.actions.current.closing)
        self.step(wolf, ALWAYS)
        self.assertEqual(predators_in(self.area), [])

    def test_meat_left_away_from_you_buys_it_off(self):
        meat = self.put("typeclasses.objects.Food", "raw venison", by=False)
        meat.food.set_calories(600)
        self.step(self.wolf(), ALWAYS)
        self.assertIsNone(meat.pk)
        self.assertEqual(predators_in(self.area), [])
        self.assertEqual(self.char1.injuries.wounds, [])

    def test_the_weak_tempt_it_and_the_strong_dont(self):
        wolf = self.wolf()
        usual = predators.boldness(wolf, self.char1)
        self.arm()
        self.assertLess(predators.boldness(wolf, self.char1), usual)
        self.char1.injuries.hurt("sprain", 0.6, "left leg")
        self.char1.injuries.hurt("cut", 0.6, "left arm")
        self.assertGreater(predators.boldness(wolf, self.char1), usual)

    def test_bites_wake_a_sleeper(self):
        self.char1.sleep.value = 50
        self.char1.start_resting()
        self.char1.fall_asleep()
        self.step(self.wolf(attacking=True), ALWAYS)
        self.assertFalse(self.char1.is_asleep)

    def test_goes_when_its_prey_is_gone(self):
        wolf = self.wolf()
        self.char1.move_to(self.room1, quiet=True)
        self.step(wolf, NEVER)
        self.assertEqual(predators_in(self.area), [])


class TestDogs(PredatorTestCase):
    def test_a_dog_warns_and_bites(self):
        dog = self.put(Dog, "dog")
        dog.owner_id = self.char1.id
        self.char1.sleep.value = 20
        self.char1.start_resting()
        self.char1.fall_asleep()
        wolf = self.wolf()
        self.assertFalse(self.char1.is_asleep)
        wolf.actions.current.attacking = True
        with patch("world.creatures.predators.bite"):
            self.step(wolf, 0.2)
        self.assertTrue(wolf.injuries.is_hurt)


class TestFighting(PredatorTestCase):
    def test_nothing_to_fight(self):
        self.call(CmdFight(), "", "There is nothing to fight here.")
        self.call(CmdFlee(), "", "There is nothing here to run from.")

    def test_a_spear_kills_a_wolf_and_the_rest_run(self):
        self.arm()
        wolf = self.wolf(count=3)
        proximity.approach(wolf, self.char1)
        self.call(CmdFight(), "", "You turn to face the wolf.")
        with patch("world.creatures.predators.random.uniform", return_value=0.9):
            for _ in range(4):
                if self.char1.actions.busy:
                    self.step(self.char1, ALWAYS)
        self.assertEqual(predators_in(self.area), [])
        self.assertIn("dead wolf", [obj.key for obj in self.area.contents])
        self.assertGreater(self.char1.get_skill_value("fighting"), 0)
        self.assertFalse(self.char1.actions.busy)

    def test_running_before_it_attacks_gets_you_away(self):
        ensure_area(Hex(self.area.cell.q + 1, self.area.cell.r))
        self.wolf()
        exits = self.area.exits
        if not exits:
            self.call(CmdFlee(), "", "There is nowhere to run.")
            create_object("typeclasses.exits.Exit", key="east", location=self.area, destination=self.room1)
        self.call(CmdFlee(), "", "You start running!")
        self.step(self.char1, NEVER)
        self.assertNotEqual(self.char1.location, self.area)

    def test_once_on_you_it_keeps_up(self):
        create_object("typeclasses.exits.Exit", key="east", location=self.area, destination=self.room1)
        self.wolf(attacking=True)
        self.call(CmdFlee(), "", "You start running!")
        self.assertIn("keeps up with you", self.told(self.char1, NEVER))
        self.assertEqual(self.char1.location, self.area)

    def test_scaring_it_off(self):
        self.wolf()
        with luck(NEVER):
            self.call(CmdScare(), "", "You shout and wave your arms.|It doesn't seem impressed.")
        self.call(CmdScare(), "", "You need to catch your breath first.")
        self.char1.ndb.scared_at = None
        with luck(ALWAYS):
            self.call(CmdScare(), "", "You shout and wave your arms.")
        self.assertEqual(predators_in(self.area), [])

    def test_a_hunter_who_misses_may_have_it_turn_on_them(self):
        wolf = self.wolf()
        with luck(NEVER):
            wolf.at_struck_at(self.char1)
        self.assertTrue(wolf.actions.current.attacking)
