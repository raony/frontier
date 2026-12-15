"""Picking up, carrying, storing, holding and wearing items."""

import pytest


def test_get_and_drop(player, admin, room):
    admin.create("typeclasses.objects.Item", "stick", room)
    assert "You pick up a stick" in player.send("get stick")
    assert "stick" in player.send("inventory")
    assert "You drop a stick" in player.send("drop stick")
    assert "Right hand: nothing" in player.send("inventory")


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
    assert "You put a stick in backpack." in player.send("store stick=backpack")
    assert "stick" in player.send("look backpack")


def test_equip_hat(player, admin, room):
    admin.create("typeclasses.objects.HeadItem", "hat", room)
    player.send("get hat")
    assert "You equip hat." in player.send("equip hat")
    assert "a hat ░ (head)" in player.send("inventory")


def test_equip_picks_up_item_from_floor(player, admin, room):
    admin.create("typeclasses.objects.HeadItem", "hat", room)
    assert "You equip hat." in player.send("wear hat")
    assert "a hat ░ (head)" in player.send("inventory")


def test_equip_twice(player, admin, room):
    admin.create("typeclasses.objects.HeadItem", "hat", room)
    player.send("equip hat")
    assert "You are already wearing hat." in player.send("equip hat")


def test_equip_occupied_slot(player, admin, room):
    admin.create("typeclasses.objects.HeadItem", "hat", room)
    admin.create("typeclasses.objects.HeadItem", "helmet", room)
    player.send("equip hat")
    assert "You are already wearing hat on your head." in player.send("equip helmet")


def test_equip_non_wearable(player, admin, room):
    admin.create("typeclasses.objects.Item", "stick", room)
    assert "You can't equip stick." in player.send("equip stick")


def test_equip_missing_item(player):
    assert "You don't see hat." in player.send("equip hat")
    assert "Equip what?" in player.send("equip")


def test_equip_held_item_frees_hand(player, admin, room):
    admin.create("typeclasses.objects.HeadItem", "hat", room)
    player.send("hold hat")
    player.send("equip hat")
    inventory = player.send("inventory")
    assert "a hat ░ (head)" in inventory
    assert "Right hand: nothing" in inventory


def test_unequip_hat(player, admin, room):
    admin.create("typeclasses.objects.HeadItem", "hat", room)
    player.send("equip hat")
    assert "You take off hat." in player.send("unequip hat")
    assert "Right hand: a hat ░" in player.send("inventory")
    admin.create("typeclasses.objects.HeadItem", "helmet", room)
    assert "You equip helmet." in player.send("equip helmet")


def test_unequip_item_not_worn(player, admin, room):
    admin.create("typeclasses.objects.HeadItem", "hat", room)
    player.send("get hat")
    assert "You are not wearing hat." in player.send("remove hat")
    assert "Unequip what?" in player.send("unequip")


def test_others_see_equip(make_player, admin, room):
    actor = make_player(room)
    watcher = make_player(room)
    admin.create("typeclasses.objects.HeadItem", "hat", room)
    actor.send("equip hat")
    assert f"{actor.name.capitalize()} equips hat." in watcher.read(quiet=0.5)


def test_cannot_drop_worn_item(player, admin, room):
    admin.create("typeclasses.objects.HeadItem", "hat", room)
    player.send("equip hat")
    assert "You are wearing hat. Take it off first." in player.send("drop hat")
    player.send("remove hat")
    assert "You drop a hat." in player.send("drop hat")
    admin.create("typeclasses.objects.HeadItem", "helmet", room)
    assert "You equip helmet." in player.send("equip helmet")


def test_hold_stick_in_dominant_hand(player, admin, room):
    admin.create("typeclasses.objects.Item", "stick", room)
    player.send("get stick")
    assert "You are already holding stick." in player.send("hold stick")
    assert "You hold stick in your left hand." in player.send("hold/left stick")
    assert "You hold stick in your right hand." in player.send("hold/right stick")
    assert "Right hand: a stick ░" in player.send("inventory")


def test_hold_picks_up_item_from_floor(player, admin, room):
    admin.create("typeclasses.objects.Item", "stick", room)
    assert "You hold stick in your right hand." in player.send("hold stick")
    assert "Right hand: a stick ░" in player.send("inventory")


def test_hold_second_item_uses_off_hand(player, admin, room):
    admin.create("typeclasses.objects.Item", "stick", room)
    admin.create("typeclasses.objects.Item", "stone", room)
    player.send("hold stick")
    assert "You hold stone in your left hand." in player.send("hold stone")


def test_hold_with_both_hands(player, admin, room):
    admin.create("typeclasses.objects.Item", "log", room)
    assert "You hold log with both hands" in player.send("hold/both log")
    assert "Both hands: a log ░" in player.send("inventory")


def test_switching_held_item_to_both_hands(player, admin, room):
    admin.create("typeclasses.objects.Item", "stick", room)
    player.send("hold stick")
    assert "You hold stick with both hands." in player.send("hold/both stick")


def test_others_see_item_being_held(make_player, admin, room):
    actor = make_player(room)
    watcher = make_player(room)
    admin.create("typeclasses.objects.Item", "stick", room)
    actor.send("hold stick")
    assert f"{actor.name.capitalize()} holds stick in their right hand." in watcher.read(quiet=0.5)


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
    assert "You hold stone in your right hand." in player.send("hold stone")


def test_room_lists_pairs_and_heaps(player, admin, room):
    admin.create("typeclasses.objects.FeetItem", "boots", room)
    berries = admin.create("typeclasses.objects.Food", "blackberries", room)
    admin.py(f"{admin.obj(berries)}.tags.add('plural', category='grammar')")
    seen = player.send("look")
    assert "a pair of boots" in seen
    assert "some blackberries" in seen
