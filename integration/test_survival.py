"""Eating, drinking, resting and dying."""

import pytest


def test_eating_reduces_hunger(player, admin, room):
    admin.py(f"{admin.obj(player.dbref)}.hunger.value = 40")
    assert "Hunger: starving" in player.send("status")
    admin.create("typeclasses.objects.Food", "apple", room)
    player.send("get apple")
    assert "You eat" in player.send("eat apple")
    assert float(admin.eval(f"{admin.obj(player.dbref)}.hunger.value")) < 40


def test_fill_waterskin_and_drink(player, admin, room):
    creek = admin.create("world.physical.liquid.Water", "creek", room)
    admin.py(f"{admin.obj(creek)}.weight.value = 100000")
    admin.create("world.physical.liquid.LiquidContainer", "waterskin", room)
    admin.py(f"{admin.obj(player.dbref)}.thirst.value = 40")
    player.send("get waterskin")
    assert "You fill the waterskin from" in player.send("fill waterskin=creek")
    assert "full waterskin" in player.send("inventory")
    player.send("drink waterskin")
    assert float(admin.eval(f"{admin.obj(player.dbref)}.thirst.value")) < 40


def test_drinking_from_empty_container(player, admin, room):
    admin.create("world.physical.liquid.LiquidContainer", "waterskin", room)
    player.send("get waterskin")
    assert "waterskin is empty" in player.send("drink waterskin")


@pytest.mark.xfail(reason="empty on an empty container raises AttributeError in LiquidContainerMixin.fill", strict=True)
def test_emptying_empty_container(player, admin, room):
    admin.create("world.physical.liquid.LiquidContainer", "waterskin", room)
    player.send("get waterskin")
    assert "Traceback" not in player.send("empty waterskin")


def test_rest_and_stand(player):
    assert "You lie down to rest" in player.send("rest")
    assert "You stand up" in player.send("stand")


def test_dying_of_thirst(player, admin):
    admin.py(f"{admin.obj(player.dbref)}.thirst.value = 100")
    assert "collapse lifelessly" in player.read(quiet=0.5)
    assert "not available" in player.send("status")
