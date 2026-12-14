"""Tests for containers limited by volume and weight."""

from evennia import create_object
from evennia.utils.test_resources import EvenniaTest

from world.physical.container import is_container


class ContainerTestCase(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.sack = create_object("typeclasses.objects.ContainerItem", key="sack", location=self.room1)
        self.sack.container_volume = 1000
        self.sack.container_weight_limit = 1000

    def thing(self, key, weight=100, volume=100, location=None):
        obj = create_object("typeclasses.objects.Item", key=key, location=location or self.room1)
        obj.weight.value = weight
        obj.volume.value = volume
        return obj


class TestContainer(ContainerTestCase):
    def test_is_container(self):
        self.assertTrue(is_container(self.sack))
        self.assertFalse(is_container(self.thing("stone")))

    def test_defaults(self):
        sack = create_object("typeclasses.objects.ContainerItem", key="new sack")
        self.assertEqual(sack.container_volume, 20000)
        self.assertEqual(sack.container_weight_limit, 10000)
        self.assertFalse(sack.container_rigid)
        self.assertEqual(sack.volume.value, 300)

    def test_bulky_light_items_fill_it_by_volume(self):
        self.thing("feathers", weight=50, volume=900, location=self.sack)
        pillow = self.thing("pillow", weight=50, volume=200)
        self.assertTrue(self.sack.is_full(pillow))
        self.assertFalse(self.sack.is_too_heavy(pillow))
        self.assertFalse(self.sack.can_hold_item(pillow))

    def test_dense_small_items_fill_it_by_weight(self):
        self.thing("lead", weight=900, volume=50, location=self.sack)
        ingot = self.thing("ingot", weight=200, volume=50)
        self.assertFalse(self.sack.is_full(ingot))
        self.assertTrue(self.sack.is_too_heavy(ingot))
        self.assertFalse(self.sack.can_hold_item(ingot))

    def test_too_big_even_when_empty(self):
        log = self.thing("log", volume=5000)
        self.assertTrue(self.sack.is_too_big(log))

    def test_own_weight_does_not_count_against_the_limit(self):
        self.sack.weight.value = 5000
        self.assertTrue(self.sack.can_hold_item(self.thing("stone")))

    def test_refuses_items_that_do_not_fit(self):
        log = self.thing("log", volume=5000)
        self.assertFalse(log.move_to(self.sack, quiet=True))
        self.assertEqual(log.location, self.room1)

    def test_locked(self):
        self.sack.container_locked = True
        self.assertFalse(self.sack.can_hold_item(self.thing("stone")))

    def test_flexible_container_swells(self):
        self.thing("wool", volume=400, location=self.sack)
        self.assertEqual(self.sack.volume.total, 300 + 400)

    def test_rigid_container_keeps_its_volume(self):
        self.sack.container_rigid = True
        self.thing("wool", volume=400, location=self.sack)
        self.assertEqual(self.sack.volume.total, 300)

    def test_weight_total_includes_contents(self):
        self.thing("stone", weight=150, location=self.sack)
        self.assertEqual(self.sack.weight.total, self.sack.weight.value + 150)

    def test_liquid_volume_follows_weight(self):
        water = create_object("world.physical.liquid.Water", key="water", location=self.room1)
        water.weight.value = 750
        self.assertEqual(water.volume.total, 750)
