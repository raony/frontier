"""Eating, drinking, resting and dying."""

import pytest


def test_eating_reduces_hunger(player, admin, room):
    me = admin.obj(player.dbref)
    admin.py(f"{me}.stop_metabolism()")
    admin.py(f"{me}.hunger.value = 4300")
    assert "Hunger: starving" in player.send("status")
    apple = admin.create("typeclasses.objects.Food", "apple", room)
    admin.py(f"{admin.obj(apple)}.food.set_calories(250)")
    player.send("get apple")
    assert "You take a bite of the apple." in player.send("eat apple")
    assert float(admin.eval(f"{me}.hunger.gut")) == 150
    assert "You finish the" in player.send("eat apple")
    assert "There's nothing left of the apple to eat." in player.send("eat apple")
    assert "Hunger: very hungry" in player.send("status")


def test_a_full_stomach_takes_no_more(player, admin, room):
    me = admin.obj(player.dbref)
    admin.py(f"{me}.stop_metabolism()")
    admin.py(f"{me}.hunger.value = 5000; {me}.hunger.take_in(2500)")
    admin.create("typeclasses.objects.Food", "apple", room)
    player.send("get apple")
    assert "You are full; you can't eat any more just now." in player.send("eat apple")


def test_fill_waterskin_and_drink(player, admin, room):
    creek = admin.create("world.physical.liquid.Water", "creek", room)
    admin.py(f"{admin.obj(creek)}.weight.value = 100000")
    admin.create("world.physical.liquid.LiquidContainer", "waterskin", room)
    admin.py(f"{admin.obj(player.dbref)}.stop_metabolism()")
    me = admin.obj(player.dbref)
    admin.py(f"{me}.thirst.value = 3000")
    player.send("get waterskin")
    assert "You fill the waterskin from" in player.send("fill waterskin=creek")
    assert "full waterskin" in player.send("inventory")
    assert "You drink waterskin dry." in player.send("drink waterskin")
    assert float(admin.eval(f"{me}.thirst.gut")) == 1000
    assert "You drink from creek until your thirst is quenched." in player.send("drink creek")
    assert "You can't drink any more just now." in player.send("drink creek")
    status = player.send("status")
    assert "Thirst: quenched" in status
    assert "Your head pounds" in status
    assert "dehydrat" not in status
    admin.py(f"{me}.thirst.reset(); {me}.thirst.value = 500")
    assert "You drink from creek until your thirst is quenched." in player.send("drink creek")
    assert "You aren't thirsty." in player.send("drink creek")


def test_a_small_drink_leaves_you_thirsty(player, admin, room):
    puddle = admin.create("world.physical.liquid.Water", "puddle", room)
    admin.py(f"{admin.obj(puddle)}.weight.value = 200")
    me = admin.obj(player.dbref)
    admin.py(f"{me}.stop_metabolism(); {me}.thirst.value = 3000")
    drank = player.send("drink puddle")
    assert "You are still thirsty." in drank


def test_drinks_and_eats_from_what_is_carried(player, admin, room):
    admin.create("typeclasses.objects.Backpack", "backpack", room)
    player.send("wear backpack")
    skin = admin.create("world.physical.liquid.Waterskin", "waterskin", room)
    water = admin.create("world.physical.liquid.Water", "water", room)
    admin.py(f"{admin.obj(water)}.weight.value = 900; {admin.obj(water)}.move_to({admin.obj(skin)}, quiet=True)")
    nuts = admin.create("typeclasses.objects.Food", "hazelnuts", room)
    admin.py(f"{admin.obj(nuts)}.food.set_calories(1500)")
    player.send("store waterskin")
    player.send("store hazelnuts")
    me = admin.obj(player.dbref)
    admin.py(f"{me}.stop_metabolism(); {me}.thirst.value = 1000; {me}.hunger.value = 2000")
    admin.py(f"{me}.metabolism_tick(0.01)")
    cared = player.read(quiet=0.5)
    assert "You take a drink from waterskin" in cared
    assert "You eat some hazelnuts" in cared
    status = player.send("status")
    assert "Hunger: sated" in status
    assert "Thirst: quenched" in status


def test_drinking_from_empty_container(player, admin, room):
    admin.create("world.physical.liquid.LiquidContainer", "waterskin", room)
    player.send("get waterskin")
    assert "waterskin is empty" in player.send("drink waterskin")


def test_emptying_empty_container(player, admin, room):
    admin.create("world.physical.liquid.LiquidContainer", "waterskin", room)
    player.send("get waterskin")
    assert "waterskin is already empty." in player.send("empty waterskin")


def test_emptying_container_on_the_floor(player, admin, room):
    creek = admin.create("world.physical.liquid.Water", "creek", room)
    admin.py(f"{admin.obj(creek)}.weight.value = 100000")
    admin.create("world.physical.liquid.LiquidContainer", "waterskin", room)
    player.send("get waterskin")
    player.send("fill waterskin=creek")
    assert "You empty the waterskin into the floor" in player.send("empty waterskin")
    assert "empty waterskin" in player.send("inventory")


def test_pouring_between_containers(player, admin, room):
    creek = admin.create("world.physical.liquid.Water", "creek", room)
    admin.py(f"{admin.obj(creek)}.weight.value = 100000")
    admin.create("world.physical.liquid.LiquidContainer", "waterskin", room)
    admin.create("world.physical.liquid.LiquidContainer", "flask", room)
    player.send("get waterskin")
    player.send("get flask")
    player.send("fill waterskin=creek")
    assert "You empty the waterskin into the flask" in player.send("empty waterskin=flask")
    inventory = player.send("inventory")
    assert "empty waterskin" in inventory
    assert "full flask" in inventory


def test_emptying_container_into_itself(player, admin, room):
    creek = admin.create("world.physical.liquid.Water", "creek", room)
    admin.py(f"{admin.obj(creek)}.weight.value = 100000")
    admin.create("world.physical.liquid.LiquidContainer", "waterskin", room)
    player.send("get waterskin")
    player.send("fill waterskin=creek")
    assert "into itself" in player.send("empty waterskin=waterskin")


def test_rest_and_stand(player):
    assert "You lie down to rest" in player.send("rest")
    assert "You stand up" in player.send("stand")


def test_rest_for_a_while_then_get_up(player, admin):
    me = admin.obj(player.dbref)
    rested = player.send("rest 2h")
    assert "You lie down to rest." in rested
    assert "You mean to rest for about 2 hours (20 min real time)." in rested
    admin.py(f"from world import gameclock; {me}.lie_until(gameclock.now_seconds() - 1); {me}.metabolism_tick(0.01)")
    assert "You stand up." in player.read(quiet=0.5)
    assert "You are already standing." in player.send("stand")


def test_sleep_until_dawn(player, admin):
    admin.run("@setdatetime 1-1-1 12:00", expect="It is now")
    admin.py(f"{admin.obj(player.dbref)}.sleep.value = 20")
    asleep = player.send("sleep until dawn")
    assert "You mean to sleep for about 17 and a half hours" in asleep
    assert "fall asleep." in asleep


def test_sleep_and_wake(player, admin):
    me = admin.obj(player.dbref)
    assert "You aren't sleepy enough" in player.send("sleep")
    admin.py(f"{me}.sleep.value = 20")
    assert "Sleep: drowsy" in player.send("status")
    assert "You lie down and fall asleep." in player.send("sleep")
    assert "You are asleep." in player.send("status")
    woke = player.send("wake")
    assert woke.index("You wake up.") < woke.index("You stand up.")


def test_worn_out_you_cannot_wake_at_will(player, admin):
    me = admin.obj(player.dbref)
    admin.py(f"{me}.stop_metabolism(); {me}.sleep.value = 40")
    player.send("sleep")
    assert "You are too tired to wake." in player.send("wake")
    admin.py(f"{me}.sleep.value = 20")
    assert "You wake up." in player.send("wake")


def test_thirst_wakes_you_and_a_friend_can_shake_you_awake(player, admin, room, make_player):
    me = admin.obj(player.dbref)
    admin.py(f"{me}.stop_metabolism(); {me}.sleep.value = 20")
    player.send("sleep")
    admin.py(f"{me}.thirst.value = 2000; {me}.metabolism_tick(0.01)")
    woke = player.read(quiet=0.5)
    assert "You wake up." in woke
    assert "Your mouth is parched." in woke
    admin.py(f"{me}.sleep.value = 30")
    player.send("sleep")
    friend = make_player(room)
    friend.send(f"wake {player.name}")
    assert "You wake up." in player.read(quiet=0.5)


def test_asleep_you_notice_nothing_and_can_only_wake(player, admin, room, make_player):
    me = admin.obj(player.dbref)
    admin.py(f"{me}.stop_metabolism(); {me}.sleep.value = 20")
    other = make_player(room)
    player.send("sleep")
    player.read(quiet=0.3)
    other.send("say hello there")
    other.send("drop all")
    assert "hello there" not in player.read(quiet=0.5)
    assert "You are asleep. (Type 'wake' to wake up.)" in player.send("look")
    assert "You are asleep." in player.send("north")
    assert "You are asleep." in player.send("inventory")
    assert "You wake up." in player.send("wake")
    assert "You are asleep" not in player.send("look")
    other.send("say awake now?")
    assert "awake now?" in player.read(quiet=0.5)


def test_dying_of_thirst(player, admin):
    admin.py(f"{admin.obj(player.dbref)}.thirst.value = 9000")
    assert "collapse lifelessly" in player.read(quiet=0.5)
    assert "not available" in player.send("status")


@pytest.fixture
def berry_bush(admin, room):
    bush = admin.create("typeclasses.resources.Resource", "bush", room)
    admin.py(f"{admin.obj(bush)}.db.yields = 'blackberries'; {admin.obj(bush)}.db.quality = 3; {admin.obj(bush)}.db.abundance = 5")
    return bush


def test_foraging_takes_time(player, admin, room, berry_bush):
    admin.py("import world.actions.action as a; a.TIME_SCALE = 0.01")
    try:
        started = "You start searching the area for something to eat."
        assert started in player.send("forage", expect=started)
        found = player.read(expect="You find blackberries|find nothing this time", timeout=15)
        assert "You find" in found or "nothing this time" in found
        assert "You aren't doing anything." in player.send("stop")
    finally:
        admin.py("import world.actions.action as a; a.TIME_SCALE = 1.0")


def test_foraging_for_a_while(player, admin, room, berry_bush):
    admin.create("typeclasses.objects.Backpack", "backpack", room)
    player.send("wear backpack")
    me = admin.obj(player.dbref)
    admin.py(f"{admin.obj(berry_bush)}.db.abundance = 50")
    admin.py(
        "import world.actions.action as a; a.TIME_SCALE = 0.01; "
        "import commands.forage as f; f.real_chance = f.success_chance; f.success_chance = lambda skill, quality: 1.0"
    )
    try:
        started = player.send("forage 2h")
        assert "You mean to keep at it for about 2 hours (20 min real time)." in started
        first = player.read(expect="You put blackberries", timeout=15)
        assert "You find blackberries" in first
        second = player.read(expect="You put blackberries", timeout=15)
        assert "You find blackberries" in second
        admin.py(f"from world import gameclock; {me}.actions.current.until = gameclock.now_seconds()")
        assert "You finish foraging." in player.read(expect="You finish foraging", timeout=15)
        assert "You aren't doing anything." in player.send("stop")
    finally:
        admin.py(
            "import world.actions.action as a; a.TIME_SCALE = 1.0; "
            "import commands.forage as f; f.success_chance = f.real_chance"
        )


def test_stop_or_walk_off_gives_up_foraging(player, admin, room, berry_bush):
    elsewhere = admin.lit_room("Elsewhere")
    admin.exit("east", room, elsewhere)
    player.send("forage")
    assert "You stop foraging." in player.send("stop")
    player.send("forage")
    assert "You stop foraging." in player.send("east")
