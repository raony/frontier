"""Tests for body plans and the body handler."""

from evennia import create_object
from evennia.utils.test_resources import EvenniaTest, EvenniaTestCase

from world.body import GRASP, SEE, WALK, get_plan


class TestBodyPlans(EvenniaTestCase):
    def test_humanoid_attachments(self):
        plan = get_plan("humanoid")
        attached = [part.key for part in plan.attached_to("left arm")]
        self.assertEqual(attached, ["left hand"])
        self.assertIn("left foot", [part.key for part in plan.attached_to("left leg")])

    def test_every_wear_location_maps_to_existing_slots(self):
        for plan_key in ("humanoid", "quadruped"):
            plan = get_plan(plan_key)
            slots = {slot for part in plan.parts for slot in part.wear_slots}
            for location, covered in plan.wear_locations.items():
                self.assertTrue(set(covered) <= slots, f"{plan_key}:{location}")

    def test_every_attachment_points_to_a_part(self):
        for plan_key in ("humanoid", "quadruped"):
            plan = get_plan(plan_key)
            keys = {part.key for part in plan.parts}
            for part in plan.parts:
                self.assertTrue(part.attached_to is None or part.attached_to in keys)

    def test_unknown_plan(self):
        with self.assertRaises(ValueError):
            get_plan("octopus")


class TestBodyHandler(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.person = create_object("world.living.people.Person", key="Person", location=self.room1)

    def test_full_body(self):
        body = self.person.body
        self.assertEqual(body.plan.key, "humanoid")
        self.assertTrue(body.can(GRASP, 2))
        self.assertTrue(body.can(WALK, 4))
        self.assertTrue(body.can(SEE))

    def test_losing_an_arm_loses_its_hand(self):
        lost = self.person.body.lose("left arm")
        self.assertEqual([part.key for part in lost], ["left arm", "left hand"])
        self.assertFalse(self.person.body.has("left hand"))
        self.assertEqual([part.key for part in self.person.body.parts_with(GRASP)], ["right hand"])

    def test_losing_a_missing_part_does_nothing(self):
        self.person.body.lose("left hand")
        self.assertEqual(self.person.body.lose("left hand"), [])

    def test_losing_a_vital_part_kills(self):
        self.person.body.lose("head")
        self.assertTrue(self.person.is_dead)

    def test_restore_part_restores_what_it_hangs_from(self):
        self.person.body.lose("left arm")
        self.person.body.restore("left hand")
        self.assertTrue(self.person.body.has("left arm"))
        self.assertTrue(self.person.body.has("left hand"))

    def test_restore_whole_body(self):
        self.person.body.lose("left leg")
        self.person.body.restore()
        self.assertEqual(self.person.body.missing, [])

    def test_restore_unknown_part(self):
        with self.assertRaises(ValueError):
            self.person.body.restore("tail")

    def test_description_mentions_missing_parts(self):
        self.person.body.lose("left arm")
        self.assertIn("You are missing your left arm.", self.person.get_display_desc(self.person))
        self.assertIn("Person is missing a left arm.", self.person.get_display_desc(self.char1))


class TestGait(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.person = create_object("world.living.people.Person", key="Person", location=self.room1)

    def test_whole_body_walks(self):
        self.assertEqual(self.person.body.gait, "walk")
        self.assertEqual(self.person.movement_cost(10), 10)

    def test_lost_foot_limps(self):
        self.person.body.lose("left foot")
        self.assertEqual(self.person.body.gait, "limp")
        self.assertAlmostEqual(self.person.body.movement_factor, 4 / 3)

    def test_lost_leg_limps_harder(self):
        self.person.body.lose("left leg")
        self.assertEqual(self.person.body.movement_factor, 2.0)

    def test_no_legs_crawls(self):
        self.person.body.lose("left leg")
        self.person.body.lose("right leg")
        self.assertEqual(self.person.body.gait, "crawl")
        self.assertEqual(self.person.movement_cost(10), 40)

    def test_no_legs_and_no_arms_cannot_move(self):
        for part in ("left leg", "right leg", "left arm", "right arm"):
            self.person.body.lose(part)
        self.assertEqual(self.person.body.gait, "immobile")

    def test_gait_and_burden_multiply(self):
        self.person.body.lose("left leg")
        self.person.carry_capacity = 1000
        rock = create_object("typeclasses.objects.Item", key="rock", location=self.room1)
        rock.weight.value = 250
        rock.move_to(self.person, quiet=True)
        self.assertEqual(self.person.movement_cost(10), 10 * 2.0 * 1.5)

    def test_quadruped_on_three_legs_limps(self):
        dog = create_object("world.living.people.Person", key="Dog", location=self.room1)
        dog.attributes.add("plan", "quadruped", category="body")
        dog.body.lose("left foreleg")
        self.assertEqual(dog.body.gait, "limp")
