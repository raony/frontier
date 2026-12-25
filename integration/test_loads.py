"""Stacks in the hands, bundles on the back and tools that wear, over a real connection."""

import pytest


@pytest.fixture
def quick(admin):
    admin.py("import world.actions.action as a, world.health.accidents as h; a.TIME_SCALE = 0.002; h.SLIP_PER_HOUR = 0")
    yield
    admin.py("import world.actions.action as a, world.health.accidents as h; a.TIME_SCALE = 1.0; h.SLIP_PER_HOUR = 0.03")


def lay_poles(admin, room, count):
    admin.py(
        "from evennia import create_object as co;"
        f" [co('typeclasses.timber.Pole', key='pole', location={admin.obj(room)}).set_wood('ash') for _ in range({count})]"
    )


def test_a_stack_from_the_ground_to_the_back(player, make_player, admin, room, quick):
    lay_poles(admin, room, 6)
    watcher = make_player(room)
    assert "You pick up five ash poles." in player.send("get 5 poles")
    assert f"{player.name.capitalize()} picks up five ash poles." in watcher.read(expect="picks up")
    assert "Both hands: five ash poles" in player.send("inventory")
    assert "You need a cord or some fibres" in player.send("tie poles")
    admin.create("typeclasses.tools.Cord", "cord", room)
    assert "You start tying a bundle." in player.send("tie poles")
    player.read(expect="You tie up a bundle of six ash poles", timeout=20)
    assert "You equip bundle of six ash poles." in player.send("wear bundle")
    inventory = player.send("inventory")
    assert "bundle of six ash poles" in inventory
    assert "Both hands" not in inventory
    assert "You untie bundle of six ash poles." in player.send("untie bundle")
    assert "six ash poles" in player.send("look")


def test_some_of_a_stack_changes_hands(player, make_player, admin, room):
    lay_poles(admin, room, 4)
    other = make_player(room)
    player.send("get all poles")
    assert f"You give two ash poles to {other.name}." in player.send(f"give 2 poles to {other.name}")
    assert "two ash poles" in other.send("inventory")
    assert "You drop two ash poles." in player.send("drop poles")
    assert "two ash poles" in player.send("look")


def test_a_dull_axe_is_sharpened_and_a_broken_one_mended(player, admin, room, quick):
    axe = admin.create("typeclasses.tools.StoneAxe", "stone axe", player.dbref)
    admin.py(f"{admin.obj(axe)}.edge = 0.1")
    assert "dull" in player.send("inventory")
    assert "You need a stone to sharpen it on." in player.send("sharpen axe")
    admin.create("typeclasses.tools.Stone", "stone", room)
    assert "You start sharpening stone axe." in player.send("sharpen axe")
    player.read(expect="You sharpen stone axe", timeout=20)
    assert "dull" not in player.send("inventory")
    admin.py(f"{admin.obj(axe)}.soundness = 0.0")
    assert "broken" in player.send("inventory")
    lay_poles(admin, room, 1)
    admin.create("typeclasses.tools.Cord", "cord", room)
    assert "You start mending stone axe." in player.send("repair axe")
    player.read(expect="You mend stone axe", timeout=20)
    assert "broken" not in player.send("inventory")
