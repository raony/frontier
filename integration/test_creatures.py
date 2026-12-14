"""Dogs and horses."""


def test_dog_carries_a_stick_in_its_mouth(player, admin, room):
    admin.create("world.creatures.animals.Dog", "dog", room)
    admin.create("typeclasses.objects.Item", "stick", room)
    player.send("get stick")
    player.send("give stick to dog")
    assert "stick ░ (mouth)" in player.send("look dog")


def test_horse_carries_saddlebags(player, admin, room):
    admin.create("world.creatures.animals.Horse", "horse", room)
    admin.create("typeclasses.objects.Saddlebags", "saddlebags", room)
    admin.create("typeclasses.objects.Item", "supplies", room)
    assert "You put saddlebags on horse." in player.send("equip saddlebags on horse")
    player.send("get supplies")
    assert "You put a supplies in saddlebags." in player.send("put supplies in saddlebags")
    assert "You take a supplies ░ out of saddlebags." in player.send("get supplies from saddlebags")
    player.send("drop supplies")
    assert "You take saddlebags off horse." in player.send("unequip saddlebags from horse")
    assert "Right hand: a pair of saddlebags" in player.send("inventory")
    assert "horse is not wearing saddlebags." in player.send("unequip saddlebags from horse")


def test_horse_cannot_wear_a_hat(player, admin, room):
    admin.create("world.creatures.animals.Horse", "horse", room)
    admin.create("typeclasses.objects.HeadItem", "hat", room)
    assert "hat doesn't fit horse." in player.send("equip hat on horse")


def test_cannot_dress_other_players(make_player, admin, room):
    dresser = make_player(room)
    other = make_player(room)
    admin.create("typeclasses.objects.HeadItem", "hat", room)
    assert "can dress themselves." in dresser.send(f"equip hat on {other.name}")


def test_dog_cannot_take_a_log(player, admin, room):
    admin.create("world.creatures.animals.Dog", "dog", room)
    log = admin.create("typeclasses.objects.Item", "log", room)
    admin.py(f"{admin.obj(log)}.weight.value = 5000")
    player.send("get log")
    assert "dog can't hold log." in player.send("give log to dog")
