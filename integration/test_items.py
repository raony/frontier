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


def test_hold_stick_in_main_hand(player, admin, room):
    admin.create("typeclasses.objects.Item", "stick", room)
    player.send("get stick")
    assert "You hold stick with main hand" in player.send("hold stick")
    assert "stick (main hand)" in player.send("inventory")


def test_hold_picks_up_item_from_floor(player, admin, room):
    admin.create("typeclasses.objects.Item", "stick", room)
    assert "You hold stick with main hand" in player.send("hold stick")
    assert "stick (main hand)" in player.send("inventory")


def test_hold_second_item_uses_off_hand(player, admin, room):
    admin.create("typeclasses.objects.Item", "stick", room)
    admin.create("typeclasses.objects.Item", "stone", room)
    player.send("hold stick")
    assert "You hold stone with off hand" in player.send("hold stone")


def test_hold_with_both_hands(player, admin, room):
    admin.create("typeclasses.objects.Item", "log", room)
    assert "You hold log with both hands" in player.send("hold/both log")
    assert "log (both hands)" in player.send("inventory")


def test_switching_held_item_to_both_hands(player, admin, room):
    admin.create("typeclasses.objects.Item", "stick", room)
    player.send("hold stick")
    assert "You hold stick with both hands." in player.send("hold/both stick")


def test_others_see_item_being_held(make_player, admin, room):
    actor = make_player(room)
    watcher = make_player(room)
    admin.create("typeclasses.objects.Item", "stick", room)
    actor.send("hold stick")
    assert f"{actor.name.capitalize()} holds stick with main hand." in watcher.read(quiet=0.5)


def test_hold_without_free_hands(player, admin, room):
    for key in ("stick", "stone", "branch"):
        admin.create("typeclasses.objects.Item", key, room)
    player.send("hold stick")
    player.send("hold stone")
    assert "You have no free hands" in player.send("hold branch")


def test_hold_too_heavy_item(player, admin, room):
    boulder = admin.create("typeclasses.objects.Item", "boulder", room)
    admin.py(f"{admin.obj(boulder)}.weight.value = 50000")
    assert "too heavy for you to hold" in player.send("hold boulder")


def test_hold_non_holdable_object(player, admin, room):
    admin.create("typeclasses.objects.Object", "statue", room)
    assert "You can't hold statue" in player.send("hold statue")


def test_hold_without_argument(player):
    assert "Hold what?" in player.send("hold")


def test_dropping_held_item_frees_hand(player, admin, room):
    admin.create("typeclasses.objects.Item", "stick", room)
    player.send("hold stick")
    player.send("drop stick")
    admin.create("typeclasses.objects.Item", "stone", room)
    assert "You hold stone with main hand" in player.send("hold stone")
