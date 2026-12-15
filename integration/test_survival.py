"""Eating, drinking, resting and dying."""

import pytest


def test_eating_reduces_hunger(player, admin, room):
    admin.py(f"{admin.obj(player.dbref)}.hunger.value = 40")
    assert "Hunger: starving" in player.send("status")
    admin.create("typeclasses.objects.Food", "apple", room)
    player.send("get apple")
    assert "You take a bite of the apple." in player.send("eat apple")
    assert float(admin.eval(f"{admin.obj(player.dbref)}.hunger.value")) < 40
    assert "You finish the partially eaten apple." in player.send("eat apple")
    assert "There's nothing left of the apple to eat." in player.send("eat apple")


def test_fill_waterskin_and_drink(player, admin, room):
    creek = admin.create("world.physical.liquid.Water", "creek", room)
    admin.py(f"{admin.obj(creek)}.weight.value = 100000")
    admin.create("world.physical.liquid.LiquidContainer", "waterskin", room)
    admin.py(f"{admin.obj(player.dbref)}.thirst.value = 40")
    player.send("get waterskin")
    assert "You fill the waterskin from" in player.send("fill waterskin=creek")
    assert "full waterskin" in player.send("inventory")
    assert "You drink waterskin dry." in player.send("drink waterskin")
    assert float(admin.eval(f"{admin.obj(player.dbref)}.thirst.value")) == 20
    assert "You drink from creek until your thirst is quenched." in player.send("drink creek")
    assert float(admin.eval(f"{admin.obj(player.dbref)}.thirst.value")) == 0
    assert "You aren't thirsty." in player.send("drink creek")


def test_drinking_from_empty_container(player, admin, room):
    admin.create("world.physical.liquid.LiquidContainer", "waterskin", room)
    player.send("get waterskin")
    assert "waterskin is empty" in player.send("drink waterskin")


def test_emptying_empty_container(player, admin, room):
    admin.create("world.physical.liquid.LiquidContainer", "waterskin", room)
    player.send("get waterskin")
    assert "waterskin is already empty." in player.send("empty waterskin")


def test_emptying_container_on_the_floor(player, admin, room):
    creek = admin.create("world.physical.liquid.Water", "creek", room)
    admin.py(f"{admin.obj(creek)}.weight.value = 100000")
    admin.create("world.physical.liquid.LiquidContainer", "waterskin", room)
    player.send("get waterskin")
    player.send("fill waterskin=creek")
    assert "You empty the waterskin into the floor" in player.send("empty waterskin")
    assert "empty waterskin" in player.send("inventory")


def test_pouring_between_containers(player, admin, room):
    creek = admin.create("world.physical.liquid.Water", "creek", room)
    admin.py(f"{admin.obj(creek)}.weight.value = 100000")
    admin.create("world.physical.liquid.LiquidContainer", "waterskin", room)
    admin.create("world.physical.liquid.LiquidContainer", "flask", room)
    player.send("get waterskin")
    player.send("get flask")
    player.send("fill waterskin=creek")
    assert "You empty the waterskin into the flask" in player.send("empty waterskin=flask")
    inventory = player.send("inventory")
    assert "empty waterskin" in inventory
    assert "full flask" in inventory


def test_emptying_container_into_itself(player, admin, room):
    creek = admin.create("world.physical.liquid.Water", "creek", room)
    admin.py(f"{admin.obj(creek)}.weight.value = 100000")
    admin.create("world.physical.liquid.LiquidContainer", "waterskin", room)
    player.send("get waterskin")
    player.send("fill waterskin=creek")
    assert "into itself" in player.send("empty waterskin=waterskin")


def test_rest_and_stand(player):
    assert "You lie down to rest" in player.send("rest")
    assert "You stand up" in player.send("stand")


def test_dying_of_thirst(player, admin):
    admin.py(f"{admin.obj(player.dbref)}.thirst.value = 100")
    assert "collapse lifelessly" in player.read(quiet=0.5)
    assert "not available" in player.send("status")
