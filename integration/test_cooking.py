"""Cooking meat and boiling foul water over a campfire."""

import pytest


@pytest.fixture
def cook(player, admin, room):
    fire = admin.create("typeclasses.light.Campfire", "campfire", room)
    admin.py(f"{admin.obj(fire)}.kindle(36000)")
    admin.py("import world.actions.action as t; t.TIME_SCALE = 0.005")
    yield player
    admin.py("import world.actions.action as t; t.TIME_SCALE = 1.0")


def test_roast_and_eat(cook, admin):
    for _ in range(2):
        meat = admin.create("typeclasses.objects.Food", "raw venison", cook.dbref)
        admin.py(f"{admin.obj(meat)}.food.set_calories(600)")
    assert "over the fire" in cook.send("cook venison")
    cook.read(expect="You take 2 pieces of", timeout=15)
    assert "raw" not in cook.send("inventory")
    admin.py(f"{admin.obj(cook.dbref)}.hunger.value = 700")
    assert "You sit down to eat." in cook.send("eat all venison")
    assert "You finish eating." in cook.read(expect="finish eating", timeout=15)


def test_boil_foul_water_in_a_skin(cook, admin, room):
    admin.create("world.physical.liquid.WaterSource", "pool of dark water", room)
    admin.create("world.physical.liquid.Waterskin", "waterskin", cook.dbref)
    cook.send("fill waterskin = pool")
    assert "murky" in cook.send("look waterskin")
    assert "With a stone to heat" in cook.send("boil waterskin")
    admin.create("typeclasses.tools.Stone", "stone", room)
    cook.send("boil waterskin")
    assert "You boil the water in waterskin." in cook.read(expect="You boil", timeout=15)
    assert "murky" not in cook.send("look waterskin")


def test_foul_water_and_raw_meat_make_you_sick(player, admin):
    me = admin.obj(player.dbref)
    admin.py(f"{me}.illness.catch('stomach sickness', 0.7)")
    admin.py(f"[{me}.illness.tick(2) for _ in range(16)]")
    assert "Your stomach churns" in player.read(expect="churns")
    assert "Cramps twist your gut" in player.send("status")
