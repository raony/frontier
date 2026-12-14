"""Losing body parts changes what a creature can hold and wear."""


def sever(admin, player, part):
    return admin.run(f"@sever {player.name} = {part}", expect="loses|has no")


def test_lost_hand_drops_held_item(make_player, admin, room):
    player = make_player(room)
    watcher = make_player(room)
    admin.create("typeclasses.objects.Item", "stick", room)
    player.send("hold/left stick")
    sever(admin, player, "left arm")
    assert f"{player.name.capitalize()}'s stick falls to the ground." in watcher.read(quiet=0.5)
    assert "stick" in player.send("look")
    assert "stick" not in player.send("inventory")


def test_one_handed_player_can_only_hold_one_item(player, admin, room):
    sever(admin, player, "left hand")
    admin.create("typeclasses.objects.Item", "stick", room)
    admin.create("typeclasses.objects.Item", "stone", room)
    assert "You hold stick in your right hand." in player.send("hold stick")
    assert "You have no free hands." in player.send("hold stone")
    assert "You can't hold anything with 'left'." in player.send("hold/left stone")


def test_handless_player_cannot_hold(player, admin, room):
    sever(admin, player, "left arm")
    sever(admin, player, "right arm")
    admin.create("typeclasses.objects.Item", "stick", room)
    assert "You have nothing to hold things with." in player.send("hold stick")


def test_boots_need_both_feet(player, admin, room):
    admin.create("typeclasses.objects.FeetItem", "boots", room)
    player.send("wear boots")
    sever(admin, player, "right foot")
    assert "boots no longer fits you." in player.read(quiet=0.5)
    assert "Right hand: a pair of boots" in player.send("inventory")
    assert "You can't wear boots without your feet." in player.send("wear boots")


def test_missing_parts_show_in_description(make_player, admin, room):
    player = make_player(room)
    watcher = make_player(room)
    sever(admin, player, "left leg")
    assert "You are missing your left leg." in player.send("look me")
    assert f"{player.name.capitalize()} is missing a left leg." in watcher.send(f"look {player.name}")


def test_restoring_the_body(player, admin, room):
    sever(admin, player, "left arm")
    admin.run(f"@restorebody {player.name}", expect="restored")
    admin.create("typeclasses.objects.Item", "stick", room)
    assert "You hold stick in your left hand." in player.send("hold/left stick")


def test_losing_the_head_kills(player, admin):
    sever(admin, player, "head")
    assert "collapse lifelessly" in player.read(quiet=0.5)


def test_blind_player_cannot_look(player, admin):
    sever(admin, player, "left eye")
    sever(admin, player, "right eye")
    assert "You can't see anything." in player.send("look")


def test_blind_player_hears_eating(make_player, admin, room):
    blind = make_player(room)
    eater = make_player(room)
    sever(admin, blind, "left eye")
    sever(admin, blind, "right eye")
    blind.read(quiet=0.3)
    admin.create("typeclasses.objects.Food", "apple", room)
    eater.send("eat apple")
    heard = blind.read(quiet=0.5)
    assert "You hear eating sounds." in heard
    assert "bite" not in heard
