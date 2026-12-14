"""Picking up, carrying, storing, holding and wearing items."""

import pytest


def test_get_and_drop(player, admin, room):
    admin.create("typeclasses.objects.Item", "stick", room)
    assert "You pick up a stick" in player.send("get stick")
    assert "stick" in player.send("inventory")
    assert "You drop a stick" in player.send("drop stick")
    assert "You are not carrying anything" in player.send("inventory")


def test_others_see_item_pickup(make_player, admin, room):
    actor = make_player(room)
    watcher = make_player(room)
    admin.create("typeclasses.objects.Item", "stick", room)
    actor.send("get stick")
    assert f"{actor.name.capitalize()} picks up a stick" in watcher.read(quiet=0.5)


def test_store_item_in_container(player, admin, room):
    admin.create("typeclasses.objects.Item", "stick", room)
    admin.create("typeclasses.objects.ContainerItem", "backpack", room)
    player.send("get stick")
    player.send("get backpack")
    assert "You store stick in backpack" in player.send("store stick=backpack")
    assert "stick" in player.send("look backpack")


def test_equip_hat(player, admin, room):
    admin.create("typeclasses.objects.HeadItem", "hat", room)
    player.send("get hat")
    assert "You equip hat" in player.send("equip hat")
    assert "hat ░ (head)" in player.send("inventory")


@pytest.mark.xfail(reason="CmdUnequip is not registered in any cmdset", strict=True)
def test_unequip_hat(player, admin, room):
    admin.create("typeclasses.objects.HeadItem", "hat", room)
    player.send("get hat")
    player.send("equip hat")
    assert "You unequip hat" in player.send("unequip hat")


@pytest.mark.xfail(reason="hold is locked behind a 'holder' tag new characters do not get", strict=True)
def test_hold_stick(player, admin, room):
    admin.create("typeclasses.objects.Item", "stick", room)
    player.send("get stick")
    assert "not available" not in player.send("hold stick")
