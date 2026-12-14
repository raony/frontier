"""Senses and actions follow the body parts that grant them."""

from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaCommandTest

from world.living.commands.eat import CmdEat
from world.living.perception import MsgObj


class TestCapabilities(EvenniaCommandTest):
    character_typeclass = "typeclasses.characters.Character"
    room_typeclass = "typeclasses.rooms.ExternalRoom"

    def lose(self, *parts):
        for part in parts:
            self.char1.body.lose(part)

    def test_losing_both_eyes_blinds(self):
        self.lose("left eye")
        self.assertFalse(self.char1.vision.blind)
        self.lose("right eye")
        self.assertTrue(self.char1.vision.blind)
        self.assertFalse(self.char1.vision.can_see)
        self.assertEqual(self.char1.at_look(self.room1), "You can't see anything.")

    def test_blind_creature_hears_instead_of_seeing(self):
        self.lose("left eye", "right eye")
        message = MsgObj(visual="Bob waves.", sound="You hear a rustle.").to_dict()
        with patch("evennia.objects.objects.DefaultObject.msg") as sent:
            self.char1.msg("Bob waves.", msg_obj=message)
        self.assertEqual(sent.call_args.args[0], "You hear a rustle.")

    def test_blind_and_deaf_creature_notices_nothing(self):
        self.lose("left eye", "right eye", "left ear", "right ear")
        message = MsgObj(visual="Bob waves.", sound="You hear a rustle.").to_dict()
        with patch("evennia.objects.objects.DefaultObject.msg") as sent:
            self.char1.msg("Bob waves.", msg_obj=message)
        sent.assert_not_called()

    def test_eating_needs_a_mouth(self):
        create_object("typeclasses.objects.Food", key="apple", location=self.room1)
        self.lose("mouth")
        self.call(CmdEat(), "apple", "You have no mouth to eat with.")

    def test_own_actions_are_always_perceived(self):
        self.lose("left eye", "right eye")
        message = MsgObj(visual="You wave.", sound="You hear a rustle.").to_dict()
        with patch("evennia.objects.objects.DefaultObject.msg") as sent:
            self.char1.msg("You wave.", from_obj=self.char1, msg_obj=message)
        self.assertEqual(sent.call_args.args[0], "You wave.")
