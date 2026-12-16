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
    admin.py(f"{admin.obj(player.dbref)}.stop_metabolism()")
    admin.py(f"{admin.obj(player.dbref)}.thirst.value = 40")
    player.send("get waterskin")
    assert "You fill the waterskin from" in player.send("fill waterskin=creek")
    assert "full waterskin" in player.send("inventory")
    drank = player.send("drink waterskin")
    assert "You drink waterskin dry." in drank
    assert "You are still thirsty." in drank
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


@pytest.fixture
def berry_bush(admin, room):
    bush = admin.create("typeclasses.resources.Resource", "bush", room)
    admin.py(f"{admin.obj(bush)}.db.yields = 'blackberries'; {admin.obj(bush)}.db.quality = 3; {admin.obj(bush)}.db.abundance = 5")
    return bush


def test_foraging_takes_time(player, admin, room, berry_bush):
    admin.py("import world.actions.action as a; a.TIME_SCALE = 0.01")
    try:
        assert "You start searching the area for something to eat." in player.send("forage")
        found = player.read(expect="You find blackberries|find nothing this time", timeout=15)
        assert "You find" in found or "nothing this time" in found
        assert "You aren't doing anything." in player.send("stop")
    finally:
        admin.py("import world.actions.action as a; a.TIME_SCALE = 1.0")


def test_stop_or_walk_off_gives_up_foraging(player, admin, room, berry_bush):
    elsewhere = admin.lit_room("Elsewhere")
    admin.exit("east", room, elsewhere)
    player.send("forage")
    assert "You stop foraging." in player.send("stop")
    player.send("forage")
    assert "You stop foraging." in player.send("east")
