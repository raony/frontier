"""Hands first: picking up fills hands, containers hold the rest."""


def test_picking_up_fills_hands(player, admin, room):
    for key in ("stick", "stone", "twig"):
        admin.create("typeclasses.objects.Item", key, room)
    assert "You pick up a stick ░." in player.send("get stick")
    assert "You pick up a stone ░." in player.send("get stone")
    assert "Your hands are full." in player.send("get twig")
    inventory = player.send("inventory")
    assert "Right hand: a stick ░" in inventory
    assert "Left hand: a stone ░" in inventory


def test_heavy_item_takes_both_hands(player, admin, room):
    log = admin.create("typeclasses.objects.Item", "log", room)
    admin.py(f"{admin.obj(log)}.weight.value = 15000")
    assert "You pick up a log ▒." in player.send("get log")
    assert "Both hands: a log ▒" in player.send("inventory")


def test_too_heavy_to_lift(player, admin, room):
    boulder = admin.create("typeclasses.objects.Item", "boulder", room)
    admin.py(f"{admin.obj(boulder)}.weight.value = 50000")
    assert "boulder is too heavy for you to lift." in player.send("get boulder")


def test_backpack_frees_hands(player, admin, room):
    admin.create("typeclasses.objects.Backpack", "backpack", room)
    for key in ("stick", "stone", "twig"):
        admin.create("typeclasses.objects.Item", key, room)
    assert "You equip backpack." in player.send("wear backpack")
    player.send("get stick")
    assert "You put a stick in backpack." in player.send("put stick in backpack")
    assert "You put a stone in backpack." in player.send("put stone")
    player.send("get twig")
    inventory = player.send("inventory")
    assert "a backpack ░ (back)\n    a stick ░\n    a stone ░" in inventory
    assert "Right hand: a twig ░" in inventory


def test_take_out_of_container(player, admin, room):
    admin.create("typeclasses.objects.Backpack", "backpack", room)
    admin.create("typeclasses.objects.Food", "apple", room)
    player.send("wear backpack")
    player.send("put apple in backpack")
    assert "You take an apple ░ out of backpack." in player.send("get apple from backpack")
    assert "Right hand: an apple ░" in player.send("inventory")
    assert "There is no apple in backpack." in player.send("get apple from backpack")


def test_trouser_pockets_are_small(player, admin, room):
    admin.create("typeclasses.objects.Trousers", "trousers", room)
    for key in ("pebble", "coin", "button"):
        dbref = admin.create("typeclasses.objects.Item", key, room)
        admin.py(f"{admin.obj(dbref)}.volume.value = 150")
    player.send("wear trousers")
    player.send("put pebble in trousers")
    player.send("put coin in trousers")
    assert "trousers is full." in player.send("put button in trousers")


def test_nowhere_to_put(player, admin, room):
    admin.create("typeclasses.objects.Item", "stick", room)
    player.send("get stick")
    assert "You have nowhere to put stick." in player.send("put stick")


def test_cannot_put_container_in_itself(player, admin, room):
    admin.create("typeclasses.objects.ContainerItem", "sack", room)
    player.send("get sack")
    assert "You can't put sack inside itself." in player.send("put sack in sack")


def test_taking_off_needs_a_free_hand(player, admin, room):
    admin.create("typeclasses.objects.HeadItem", "hat", room)
    admin.create("typeclasses.objects.Item", "stick", room)
    admin.create("typeclasses.objects.Item", "stone", room)
    player.send("wear hat")
    player.send("get stick")
    player.send("get stone")
    assert "You need a free hand to take off hat." in player.send("remove hat")


def test_cannot_give_to_full_hands(make_player, admin, room):
    giver = make_player(room)
    receiver = make_player(room)
    for key in ("stick", "stone", "apple"):
        admin.create("typeclasses.objects.Item", key, room)
    receiver.send("get stick")
    receiver.send("get stone")
    giver.send("get apple")
    assert "has no free grip for apple." in giver.send(f"give apple to {receiver.name}")
    assert "Right hand: an apple" in giver.send("inventory")


def test_bulky_item_does_not_fit(player, admin, room):
    admin.create("typeclasses.objects.Backpack", "backpack", room)
    log = admin.create("typeclasses.objects.Item", "log", room)
    admin.py(f"{admin.obj(log)}.volume.value = 40000")
    player.send("wear backpack")
    assert "log is too big for backpack." in player.send("put log in backpack")


def test_heavy_item_tears_the_pouch(player, admin, room):
    admin.create("typeclasses.objects.BeltPouch", "pouch", room)
    ingot = admin.create("typeclasses.objects.Item", "ingot", room)
    admin.py(f"{admin.obj(ingot)}.weight.value = 2000")
    player.send("wear pouch")
    assert "ingot is too heavy for pouch." in player.send("put ingot in pouch")


def test_bulky_item_needs_both_hands(player, admin, room):
    mattress = admin.create("typeclasses.objects.Item", "mattress", room)
    admin.py(f"{admin.obj(mattress)}.volume.value = 20000")
    player.send("get mattress")
    assert "Both hands: a mattress" in player.send("inventory")


def test_give_hands_an_item_over(make_player, admin, room):
    giver = make_player(room)
    receiver = make_player(room)
    admin.create("typeclasses.objects.Item", "stick", room)
    giver.send("get stick")
    assert f"You give a stick to {receiver.name}." in giver.send(f"give stick to {receiver.name}")
    assert f"{giver.name.capitalize()} gives a stick to you." in receiver.read(quiet=0.5)
    assert "Right hand: a stick" in receiver.send("inventory")
    assert "You aren't carrying stick." in giver.send(f"give stick to {receiver.name}")


def test_drop_takes_the_item_out_of_its_container_first(player, admin, room):
    admin.create("typeclasses.objects.Backpack", "backpack", room)
    admin.create("typeclasses.objects.Item", "stick", room)
    player.send("wear backpack")
    player.send("get stick")
    player.send("put stick in backpack")
    dropped = player.send("drop stick")
    assert "You take a stick ░ out of backpack." in dropped
    assert "You drop a stick." in dropped
    assert "stick" in player.send("look")


def test_drop_needs_a_free_hand_to_reach_into_a_container(player, admin, room):
    admin.create("typeclasses.objects.Backpack", "backpack", room)
    for key in ("stick", "stone", "twig"):
        admin.create("typeclasses.objects.Item", key, room)
    player.send("wear backpack")
    player.send("get stick")
    player.send("put stick in backpack")
    player.send("get stone")
    player.send("get twig")
    assert "Your hands are full." in player.send("drop stick")


def test_give_and_throw_reach_into_containers(make_player, admin, room):
    giver = make_player(room)
    receiver = make_player(room)
    admin.create("typeclasses.objects.Trousers", "trousers", room)
    admin.create("typeclasses.objects.Item", "coin", room)
    giver.send("wear trousers")
    giver.send("get coin")
    giver.send("put coin in trousers")
    given = giver.send(f"give coin to {receiver.name}")
    assert "You take a coin ░ out of trousers." in given
    assert f"You give a coin to {receiver.name}." in given
    assert "You aren't carrying ghost." in giver.send("drop ghost")


def test_all_store_and_get_from_anywhere(player, admin, room):
    admin.create("typeclasses.objects.Backpack", "backpack", room)
    for _ in range(3):
        admin.create("typeclasses.light.Firewood", "firewood", room)
    player.send("wear backpack")
    stored = player.send("put all firewood in backpack")
    assert stored.count("You put a piece of firewood in backpack.") == 3
    assert "You take a piece of firewood" in player.send("get firewood")
    assert "You put a piece of firewood in backpack." in player.send("store firewood")
    dropped = player.send("drop all firewood")
    assert dropped.count("You drop a piece of firewood.") == 3
    assert "You pick up a piece of firewood" in player.send("get firewood")
    assert "You put a piece of firewood in backpack." in player.send("store firewood")


def test_put_leaves_what_is_already_packed(player, admin, room):
    admin.create("typeclasses.objects.Backpack", "backpack", room)
    admin.create("typeclasses.light.Firewood", "firewood", room)
    player.send("wear backpack")
    assert "You put a piece of firewood in backpack." in player.send("put firewood")
    assert "You have already put away firewood." in player.send("put firewood")
    assert "firewood is already in backpack." in player.send("put firewood in backpack")
    admin.create("typeclasses.light.Firewood", "firewood", room)
    moved = player.send("put firewood in backpack")
    assert "You pick up a piece of firewood" in moved
    assert "You put a piece of firewood in backpack." in moved
