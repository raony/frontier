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


def test_led_horse_follows_through_exits(make_player, admin, room):
    leader = make_player(room)
    creek = admin.lit_room("Creek")
    admin.exit("east", room, creek, "typeclasses.exits.EasyExit")
    admin.create("world.creatures.animals.Horse", "horse", room)
    assert "You take horse by the lead." in leader.send("lead horse")
    assert "horse (led by you)" in leader.send("look")
    leader.send("east")
    assert "horse (led by you)" in leader.send("look")
    assert "You let go of horse." in leader.send("release horse")
    assert "You are not leading horse." in leader.send("release horse")


def test_cannot_lead_players_or_stolen_animals(make_player, admin, room):
    first = make_player(room)
    second = make_player(room)
    admin.create("world.creatures.animals.Dog", "dog", room)
    assert "You can't lead" in first.send(f"lead {second.name}")
    first.send("lead dog")
    assert "dog is already being led." in second.send("lead dog")


def test_riding_a_horse(make_player, admin, room):
    rider = make_player(room)
    creek = admin.lit_room("Creek")
    watcher = make_player(creek)
    admin.exit("east", room, creek, "typeclasses.exits.HardExit")
    admin.create("world.creatures.animals.Horse", "horse", room)
    assert "You climb onto horse." in rider.send("mount horse")
    assert "You are riding horse. Dismount first." in rider.send("release horse")
    watcher.read(quiet=0.3)
    assert "Creek" in rider.send("east")
    arrival = watcher.read(quiet=0.5)
    assert f"{rider.name.capitalize()} rides in from Room" in arrival
    assert "Horse walks in" not in arrival
    assert "Tiredness: rested" in rider.send("status")
    assert "You climb down from horse." in rider.send("dismount")
    assert "You are not riding anything." in rider.send("dismount")


def test_cannot_ride_a_dog(player, admin, room):
    admin.create("world.creatures.animals.Dog", "dog", room)
    assert "You can't ride dog." in player.send("mount dog")


def test_fed_dog_follows_its_new_owner(make_player, admin, room):
    owner = make_player(room)
    creek = admin.lit_room("Creek")
    admin.exit("east", room, creek, "typeclasses.exits.EasyExit")
    admin.create("world.creatures.animals.Dog", "dog", room)
    admin.create("typeclasses.objects.Food", "meat", room)
    owner.send("get meat")
    given = owner.send("give meat to dog") + owner.read(quiet=0.5)
    assert given.index("You give") < given.index("Dog wolfs down the meat.")
    owner.send("east")
    assert "dog" in owner.send("look")


def test_dog_fetches_a_thrown_stick(make_player, admin, room):
    owner = make_player(room)
    field = admin.lit_room("Field")
    admin.exit("east", room, field, "typeclasses.exits.EasyExit")
    admin.exit("west", field, room, "typeclasses.exits.EasyExit")
    dog = admin.create("world.creatures.animals.Dog", "dog", room)
    admin.py(f"{admin.obj(dog)}.owner_id = {admin.obj(owner.dbref)}.id")
    admin.create("typeclasses.objects.Item", "stick", room)
    owner.send("get stick")
    assert "You throw a stick east." in owner.send("throw stick east")
    fetched = owner.read(quiet=0.5, timeout=15, expect="feet")
    assert "Dog walks away, heading for Field." in fetched
    assert "Dog drops stick at your feet." in fetched
    assert "stick" in owner.send("look")
