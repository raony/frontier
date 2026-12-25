"""Bows and slings: running out, shooting on command, keeping wolves off."""

from unittest.mock import patch

from commands.hunting import CmdHunt
from commands.woodwork import CmdShoot
from world.creatures import hunting, wildlife
from world.creatures.predators import Fight, bring, predators_in

from .test_hunting import HuntingTestCase


class TestShootingFromAfar(HuntingTestCase):
    def arm(self, arrows=1):
        self.give("tools.Bow", "bow")
        for _ in range(arrows):
            self.give("tools.Arrow", "arrow")

    def shoot(self, luck):
        with patch("world.creatures.hunting.random.random", return_value=luck):
            self.char1.actions.current.finish_step()

    def test_says_what_there_is_none_of(self):
        self.arm(arrows=0)
        self.call(CmdHunt(), "", "You have no arrows for your bow.")
        wildlife.spawn(self.plains, "deer", self.char1, wary=False)
        self.call(CmdShoot(), "deer", "You have no arrows for your bow.")

    def test_needs_a_bow_and_a_target(self):
        self.call(CmdShoot(), "", "Shoot at what?")
        wildlife.spawn(self.plains, "deer", self.char1, wary=False)
        self.call(CmdShoot(), "deer", "You need a bow or a sling in hand to shoot.")
        self.char2.move_to(self.plains, quiet=True)
        self.call(CmdShoot(), "Char2", "You wouldn't shoot at that.")

    def test_shooting_a_deer(self):
        self.arm()
        wildlife.spawn(self.plains, "deer", self.char1, wary=False)
        self.call(CmdShoot(), "deer", "You take aim at deer.")
        self.shoot(0.0)
        self.assertTrue(self.named("dead deer"))
        self.assertFalse([obj for obj in self.char1.contents if obj.key == "arrow"])

    def wolf(self):
        with patch("world.creatures.predators.random.random", return_value=0.0):
            wolf = bring(self.plains, "wolf", self.char1, count=1)
        self.char1.attributes.add("sighted", [wolf.id], category="proximity")
        return wolf

    def test_a_fighter_with_a_bow_shoots_what_keeps_off(self):
        self.arm()
        wolf = self.wolf()
        fight = self.char1.actions.start(Fight, foe_id=wolf.id)
        with patch("world.creatures.hunting.random.random", return_value=0.0), patch.object(type(wolf), "at_struck_at"):
            fight.at_step()
        self.assertTrue(wolf.injuries.wounds)
        self.assertIsNone(hunting.ranged_weapon(self.char1))
        wounds = len(wolf.injuries.wounds)
        with patch("world.creatures.hunting.random.random", return_value=0.0):
            fight.at_step()
        self.assertEqual(len(wolf.injuries.wounds), wounds)
        self.assertTrue(predators_in(self.plains))
