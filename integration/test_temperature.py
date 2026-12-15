"""Air temperature, clothing layers and body heat."""


def core(admin, player):
    return float(admin.eval(f"{admin.obj(player.dbref)}.thermal.core"))


def pass_hours(admin, player, hours):
    admin.py(f"[{admin.obj(player.dbref)}.metabolism_tick(1/6) for _ in range({int(hours * 6)})]")


def test_cold_places_say_so_and_a_fire_warms_them(player, admin, room):
    admin.py(f"{admin.obj(room)}.temperature = -5")
    assert "It is freezing here." in player.send("look")
    assert "Air: freezing, and you feel freezing" in player.send("status")
    fire = admin.create("typeclasses.light.Campfire", "campfire", room)
    admin.py(f"f = {admin.obj(fire)}; f.light.add_fuel(36000); f.light.light()")
    assert "It is cold here." in player.send("look")


def test_naked_in_the_cold_shivers_and_clothes_help(make_player, admin, room):
    admin.py(f"{admin.obj(room)}.temperature = 0")
    naked = make_player(room)
    dressed = make_player(room)
    for typeclass, key in (
        ("Shirt", "shirt"),
        ("Sweater", "sweater"),
        ("Coat", "coat"),
        ("Trousers", "trousers"),
        ("HeadItem", "hat"),
        ("HandsItem", "mittens"),
        ("FeetItem", "boots"),
    ):
        admin.create(f"typeclasses.objects.{typeclass}", key, room)
        dressed.send(f"wear {key}")

    pass_hours(admin, naked, 2)
    pass_hours(admin, dressed, 2)
    assert "You start to shiver." in naked.read()
    assert "You are shivering." in naked.send("status")
    assert core(admin, dressed) > core(admin, naked)
    assert "shivering" not in dressed.send("status")


def test_layers_go_on_inside_out(player, admin, room):
    admin.create("typeclasses.objects.Shirt", "shirt", room)
    admin.create("typeclasses.objects.Coat", "coat", room)
    player.send("wear coat")
    assert "coat is in the way. Take it off first to put shirt on underneath." in player.send("wear shirt")
    player.send("remove coat")
    player.send("drop coat")
    player.send("wear shirt")
    player.send("get coat")
    assert "You equip coat." in player.send("wear coat")
    assert "coat is over it. Take that off first." in player.send("remove shirt")
    assert "It looks very warm." in player.send("look coat")


def test_severe_hypothermia_knocks_out_and_kills(player, admin, room):
    admin.py(f"{admin.obj(room)}.temperature = -20")
    admin.py(f"{admin.obj(player.dbref)}.thermal.core = 27.5")
    assert "everything goes dark" in player.read()
    assert "You are out cold." in player.send("stand")
    pass_hours(admin, player, 4)
    assert admin.eval(f"{admin.obj(player.dbref)}.is_dead") == "True"


def test_builders_see_the_numbers(admin, room):
    admin.py(f"me.move_to({admin.obj(room)}, quiet=True)")
    output = admin.run("@temperature -3")
    assert "Air: -3.0 C" in output
    assert "core 37.00 C" in output
