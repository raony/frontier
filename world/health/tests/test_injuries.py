"""Wounds: bleeding, festering, healing, treating them, and how people come by them."""

from types import SimpleNamespace
from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaCommandTest, EvenniaTest

from commands.healing import CmdChew, CmdTreat
from typeclasses.characters import Character
from world.actions import ActionFailed
from world.creatures.animals import Dog
from world.health import accidents
from world.health.illness import FEVER
from world.health.injuries import needs
from world.health.treatment import Treat
from world.living import waking
from world.making import RECIPES, materials_for

NEVER, ALWAYS = 0.9999, 0.0


def luck(module, value):
    return patch(f"world.health.{module}.random.random", return_value=value)


class WoundedTestCase(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.room1.temperature = 20
        self.person = create_object("world.living.people.Person", key="patient", location=self.room1)
        self.injuries = self.person.injuries

    def pass_hours(self, hours, step=1.0, value=NEVER):
        with luck("injuries", value):
            for _ in range(int(hours / step)):
                self.injuries.tick(step)
                self.person.health.tick(step)

    def wound(self):
        return self.injuries.wounds[0]


class TestBleeding(WoundedTestCase):
    def test_a_small_cut_stops_by_itself(self):
        self.injuries.hurt("cut", 0.2, "left hand")
        self.assertTrue(self.injuries.is_bleeding)
        self.pass_hours(6)
        self.assertFalse(self.injuries.is_bleeding)
        self.assertLess(self.injuries.blood_lost, 0.05)

    def test_a_deep_one_kills_unless_bandaged(self):
        self.injuries.hurt("cut", 1.0, "left leg")
        self.assertIsNotNone(self.person.health.stage_of("bleeding", "left leg"))
        self.pass_hours(12, step=0.5)
        self.assertTrue(self.person.is_dead)

    def test_bandaged_it_is_survived(self):
        self.injuries.hurt("cut", 1.0, "left leg")
        self.injuries.change("cut", "left leg", bandaged=True)
        self.pass_hours(12, step=0.5)
        self.assertFalse(self.person.is_dead)
        self.assertLess(self.injuries.blood_lost, 0.12)

    def test_blood_comes_back_and_its_loss_makes_you_thirsty(self):
        before = self.person.thirst.value
        self.injuries.hurt("cut", 0.8, "left arm")
        self.pass_hours(8)
        lost = self.injuries.blood_lost
        self.assertGreater(lost, 0.12)
        self.assertTrue(self.person.health.has("blood loss"))
        self.assertGreater(self.person.thirst.value, before)
        self.pass_hours(24 * 14, step=6)
        self.assertLess(self.injuries.blood_lost, lost / 2)

    def test_bleeding_wakes_a_sleeper(self):
        self.injuries.hurt("cut", 0.5, "left arm")
        self.assertIn("bleeding", waking.discomforts(self.person))


class TestHealing(WoundedTestCase):
    def test_wounds_heal_and_the_conditions_go(self):
        self.injuries.hurt("bruise", 0.3, "left arm")
        self.assertTrue(self.person.health.has("bruise", "left arm"))
        self.pass_hours(24 * 5, step=4)
        self.assertEqual(self.injuries.wounds, [])
        self.assertFalse(self.person.health.has("bruise", "left arm"))

    def test_a_broken_bone_needs_a_splint(self):
        self.injuries.hurt("fracture", 0.5, "left leg")
        self.assertEqual(needs(self.wound()), ["splint"])
        self.pass_hours(24, step=4)
        unsplinted = 0.5 - self.wound()["severity"]
        self.injuries.change("fracture", "left leg", splinted=True)
        before = self.wound()["severity"]
        self.pass_hours(24, step=4)
        self.assertGreater(before - self.wound()["severity"], 2 * unsplinted)

    def test_a_dirty_wound_festers_brings_a_fever_and_kills(self):
        self.injuries.hurt("bite", 0.5, "left arm")
        self.injuries.change("bite", "left arm", bandaged=True)
        self.pass_hours(1, value=ALWAYS)
        self.assertGreater(self.wound()["infection"], 0)
        self.pass_hours(24 * 2, step=2)
        self.assertTrue(self.person.health.has("infection", "left arm"))
        self.assertIn(FEVER.key, self.person.illness.caught)
        self.pass_hours(24 * 4, step=2)
        self.assertTrue(self.person.is_dead)

    def test_a_scratch_doesnt_kill(self):
        self.injuries.hurt("cut", 0.1, "left arm")
        self.injuries.change("cut", "left arm", infection=0.05)
        self.pass_hours(24 * 4, step=2)
        self.assertFalse(self.person.health.has("infection", "left arm"))

    def test_cleaned_it_clears_up(self):
        self.injuries.hurt("bite", 0.5, "left arm")
        self.injuries.change("bite", "left arm", bandaged=True, infection=0.5, dirt=0.05)
        self.pass_hours(24 * 3, step=2)
        self.assertEqual(self.wound()["infection"], 0)

    def test_reset_clears_everything(self):
        self.injuries.hurt("cut", 0.9, "head")
        self.person.reset_survival_stats()
        self.assertEqual(self.injuries.wounds, [])
        self.assertFalse(self.person.health.has("cut", "head"))


class TestWhatWoundsDo(WoundedTestCase):
    def test_a_hurt_leg_slows_and_a_hurt_hand_holds_less(self):
        minutes, hold = self.person.movement_time(10), self.person.holding_strength
        self.injuries.hurt("sprain", 0.5, "left foot")
        self.assertGreater(self.person.movement_time(10), minutes)
        self.injuries.hurt("burn", 0.5, "right hand")
        self.assertLess(self.person.holding_strength, hold)

    def test_texts_name_the_part_and_others_see_it(self):
        self.injuries.hurt("cut", 0.5, "left arm")
        self.assertIn("A nasty gash runs across your left arm.", self.person.health.labels())
        self.assertIn("is bleeding from the left arm", self.person.get_display_desc(self.char1))
        self.assertNotIn("bleeding from", self.person.get_display_desc(self.person))

    def test_a_lost_part_takes_its_wounds_along(self):
        self.injuries.hurt("cut", 0.5, "left hand")
        self.person.body.lose("left arm")
        self.assertEqual(self.injuries.wounds, [])
        self.assertFalse(self.person.health.has("cut", "left hand"))

    def test_the_most_pressing_first(self):
        self.injuries.hurt("fracture", 0.9, "left leg")
        self.injuries.hurt("cut", 0.4, "right arm")
        self.assertEqual(self.injuries.worst()["part"], "right arm")


class TestAccidents(WoundedTestCase):
    def land(self, biome="mountains", snow=0):
        return SimpleNamespace(biome=SimpleNamespace(key=biome), snow=snow)

    def test_what_makes_a_fall_likely(self):
        with patch("world.health.accidents.proximity.can_look", return_value=True) as light:
            plain = accidents.fall_chance(self.person, self.land("plains"))
            steep = accidents.fall_chance(self.person, self.land())
            snowed = accidents.fall_chance(self.person, self.land(snow=20))
            light.return_value = False
            dark = accidents.fall_chance(self.person, self.land())
        self.assertLess(plain, steep)
        self.assertLess(steep, snowed)
        self.assertGreater(dark, 4 * steep)
        self.assertEqual(accidents.fall_chance(self.person, self.room1), 0)

    def test_a_hard_fall_breaks_something(self):
        with luck("accidents", ALWAYS), patch("world.health.accidents.random.uniform", return_value=0.5):
            self.assertTrue(accidents.may_fall(self.person, self.land()))
        self.assertIn("fracture", {wound["kind"] for wound in self.injuries.wounds})

    def test_slips_and_burns(self):
        with luck("accidents", NEVER):
            self.assertFalse(accidents.may_slip(self.person, 30, "crafting"))
            self.assertFalse(accidents.may_burn(self.person))
        with luck("accidents", ALWAYS):
            self.assertTrue(accidents.may_slip(self.person, 30, "crafting"))
            self.assertTrue(accidents.may_burn(self.person))
        self.assertEqual({wound["kind"] for wound in self.injuries.wounds}, {"cut", "burn"})

    def test_frost_bites_bare_hands_and_in_the_end_takes_them(self):
        self.room1.temperature = -3
        accidents.feel_the_frost(self.person, 1)
        self.assertEqual(self.injuries.wounds, [])
        self.room1.temperature = -20
        accidents.feel_the_frost(self.person, 1)
        self.assertEqual({wound["kind"] for wound in self.injuries.wounds}, {"frostbite"})
        mild = self.wound()["severity"]
        accidents.feel_the_frost(self.person, 1)
        self.assertGreater(self.wound()["severity"], mild)
        accidents.feel_the_frost(self.person, 20)
        self.assertFalse(self.person.body.has("left hand"))

    def test_gloves_keep_it_off(self):
        gloves = create_object("typeclasses.objects.HandsItem", key="mittens", location=self.person)
        self.person.equipment.add(gloves)
        self.room1.temperature = -9
        accidents.feel_the_frost(self.person, 5)
        self.assertEqual({wound["part"] for wound in self.injuries.wounds}, {"left foot", "right foot"})

    def test_fur_keeps_it_off(self):
        dog = create_object(Dog, key="dog", location=self.room1)
        self.room1.temperature = -30
        accidents.feel_the_frost(dog, 5)
        self.assertEqual(dog.injuries.wounds, [])


class TestTreating(WoundedTestCase):
    def give(self, typeclass, key):
        return create_object(typeclass, key=key, location=self.room1)

    def water(self, key="spring"):
        return self.give("world.physical.liquid.WaterSource", key)

    def treat(self, kind, part, healer=None):
        healer = healer or self.person
        action = healer.actions.start(Treat, patient_id=self.person.id, kind=kind, part=part)
        for _ in range(5):
            if action.pk is None:
                break
            action.finish_step()

    def test_nothing_to_do_it_with(self):
        self.injuries.hurt("cut", 0.5, "left arm")
        with self.assertRaisesRegex(ActionFailed, "You need .*bandage"):
            self.person.actions.start(Treat, patient_id=self.person.id, kind="cut", part="left arm")

    def test_stops_the_blood_then_washes_it(self):
        self.injuries.hurt("cut", 0.5, "left arm")
        bandage = self.give("world.health.treatment.Bandage", "bandage")
        self.water()
        self.treat("cut", "left arm")
        wound = self.wound()
        self.assertTrue(wound["bandaged"])
        self.assertIsNone(bandage.pk)
        self.assertEqual(needs(wound), [])
        self.assertGreater(self.person.get_skill_value("healing"), 0)

    def test_foul_water_leaves_it_dirty(self):
        self.injuries.hurt("bite", 0.5, "left arm")
        self.water("pool of dark water")
        action = self.person.actions.start(Treat, patient_id=self.person.id, kind="bite", part="left arm")
        action.finish_step()
        self.assertIsNone(action.pk)
        self.assertIn("clean", needs(self.wound()))

    def test_herbs_do_more_than_a_rag(self):
        self.injuries.hurt("bite", 0.5, "left arm")
        self.injuries.change("bite", "left arm", infection=0.3)
        self.give("world.health.treatment.Bandage", "bandage")
        yarrow = self.give("world.health.treatment.Yarrow", "yarrow")
        self.treat("bite", "left arm")
        self.assertIsNone(yarrow.pk)
        self.assertAlmostEqual(self.wound()["infection"], 0.1)

    def test_someone_else_splints_a_leg(self):
        healer = create_object("world.living.people.Person", key="healer", location=self.room1)
        self.injuries.hurt("fracture", 0.5, "left leg")
        stick = self.give("typeclasses.light.Firewood", "firewood")
        self.give("typeclasses.tools.Cord", "cord")
        self.treat("fracture", "left leg", healer=healer)
        self.assertTrue(self.wound()["splinted"])
        self.assertIsNone(stick.pk)

    def test_the_shirt_on_your_back_is_not_cut_up(self):
        shirt = create_object("typeclasses.objects.Shirt", key="shirt", location=self.person)
        self.person.equipment.add(shirt)
        with self.assertRaisesRegex(ActionFailed, "You need a shirt"):
            materials_for(RECIPES["bandage"], self.person)
        spare = self.give("typeclasses.objects.Shirt", "spare shirt")
        self.assertEqual(materials_for(RECIPES["bandage"], self.person)[0][1], [spare])


class TestCommands(EvenniaCommandTest):
    character_typeclass = Character

    def test_treat(self):
        self.call(CmdTreat(), "", "You have no wounds to treat.")
        self.call(CmdTreat(), "left leg", "You have no wound on the left leg to treat.")
        self.char1.injuries.hurt("cut", 0.5, "left leg")
        self.call(CmdTreat(), "", "You need ")
        create_object("world.health.treatment.Bandage", key="bandage", location=self.char1)
        self.call(CmdTreat(), "left leg", "You start tending a wound.")
        self.assertTrue(self.char1.actions.busy)

    def test_treat_someone_else(self):
        self.char2.injuries.hurt("cut", 0.5, "left leg")
        create_object("world.health.treatment.Bandage", key="bandage", location=self.char1)
        self.call(CmdTreat(), "Char2", "You start tending to Char2.")
        self.call(CmdTreat(), "Obj", "There is nothing to treat there.")

    def test_chew_willow(self):
        self.call(CmdChew(), "willow", "You have nothing to chew on")
        self.char1.illness.catch(FEVER.key, peak=0.8)
        bark = create_object("world.health.treatment.WillowBark", key="willow bark", location=self.char1)
        self.call(CmdChew(), "willow", "You chew some willow bark.|It is bitter")
        self.assertIsNone(bark.pk)
