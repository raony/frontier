"""Being close to people and things out in a wide area."""

import pytest

FAST = "import world.actions.action as t; t.TIME_SCALE = 0.02"
NORMAL = "import world.actions.action as t; t.TIME_SCALE = 1.0"


@pytest.fixture
def outdoors(admin):
    admin.run("@worldmap")
    start = admin.eval("__import__('world.geography.places', fromlist=['x']).area_at(__import__('world.geography.lattice', fromlist=['x']).Hex(0, 0)).dbref")
    admin.py(FAST)
    admin.py("from typeclasses.light import Campfire; [fire.delete() for fire in Campfire.objects.all_family()]")
    yield start
    admin.py(NORMAL)


def test_meeting_someone_out_in_the_open(player, make_player, admin, outdoors):
    other = make_player(outdoors)
    admin.py(f"{admin.obj(player.dbref)}.move_to({admin.obj(outdoors)}, quiet=True)")
    other_name = admin.eval(f"{admin.obj(other.dbref)}.key")
    player_name = admin.eval(f"{admin.obj(player.dbref)}.key")
    stick = admin.create("typeclasses.objects.Item", "stick", player.dbref)

    assert "In the distance:" in player.send("look")
    player.send("drop stick")
    assert "drops a stick" in other.read()
    assert "stick" in player.send("look")
    seen = other.send("look")
    assert "stick" not in seen

    player.send("get stick")
    assert "too far away" in player.send(f"give stick to {other_name}")
    assert "You head toward" in player.send(f"approach {other_name}")
    player.read(expect="You come up to", timeout=15)
    assert "Here with you:" in player.send("look")
    assert "You give" in player.send(f"give stick to {other_name}")
    assert "You step away." in player.send("step away")
    assert player_name in other.send("look")


def test_throwing_something_and_going_after_it(player, admin, outdoors):
    admin.py(f"{admin.obj(player.dbref)}.move_to({admin.obj(outdoors)}, quiet=True)")
    admin.create("typeclasses.objects.Item", "stick", player.dbref)
    player.send("throw stick")
    assert "stick" in player.send("look")
    assert "too far away" in player.send("get stick")
    assert "You head toward" in player.send("approach stick")
    player.read(expect="You come up to", timeout=15)
    assert "You pick up" in player.send("get stick")


def test_searching_for_something_lost(player, admin, outdoors):
    admin.py(f"{admin.obj(player.dbref)}.move_to({admin.obj(outdoors)}, quiet=True)")
    admin.py("import world.geography.search as s; s.OPEN_LAND_CHANCE = 1.0")
    try:
        admin.create("typeclasses.objects.Item", "stick", player.dbref)
        player.send("throw stick")
        player.send("forage")
        player.send("stop")
        assert "You don't see stick." in player.send("get stick")
        assert "You start searching the area for stick." in player.send("search for stick")
        player.read(expect="You find", timeout=15)
        assert "You pick up" in player.send("get stick")
    finally:
        admin.py("import world.geography.search as s; s.OPEN_LAND_CHANCE = 0.5")


SHARP_EYES = "import world.geography.proximity as p; p.NOTICE = 10.0; p.MAX_NOTICE = 1.0"
NORMAL_EYES = "import world.geography.proximity as p; p.NOTICE = 1.0; p.MAX_NOTICE = 0.98"


def test_a_hare_bolts_when_it_sees_someone_and_can_be_spotted_again(player, admin, outdoors):
    admin.py(SHARP_EYES)
    admin.py("import world.geography.search as s; s.OPEN_LAND_CHANCE = 2.0")
    admin.py("import world.creatures.behavior as b, world.creatures.flee as f; b.MAX_SLIP = 1.0; f.LEAVES_AREA = 0.0")
    admin.py("import world.creatures.animals as a; a.Hare.elusiveness = 1.0")
    try:
        admin.py(f"{admin.obj(player.dbref)}.move_to({admin.obj(outdoors)}, quiet=True)")
        player.read(quiet=0.5)
        hare = admin.create("world.creatures.animals.Hare", "hare", outdoors)
        seen = player.read(expect="You lose sight of hare", timeout=15)
        assert "bolts away!" in seen
        assert "hare" not in player.send("look").split("Exits")[-1]
        admin.py(f"{admin.obj(hare)}.elusiveness = 0.01")
        player.send("search for hare")
        assert "You spot hare again." in player.read(expect="You spot hare again", timeout=15)
        assert "hare" in player.send("look")
    finally:
        admin.py(NORMAL_EYES)
        admin.py("import world.geography.search as s; s.OPEN_LAND_CHANCE = 0.5")
        admin.py("import world.creatures.behavior as b, world.creatures.flee as f; b.MAX_SLIP = 0.95; f.LEAVES_AREA = 0.5")
        admin.py("import world.creatures.animals as a; a.Hare.elusiveness = 0.7")


def test_coming_upon_game_that_is_gone_once_out_of_sight(player, admin, room, outdoors):
    admin.py(
        f"[o.move_to({admin.obj(room)}, quiet=True) for o in {admin.obj(outdoors)}.contents "
        "if getattr(o, 'tracks_sight', False)]"
    )
    admin.py(f"{admin.obj(player.dbref)}.move_to({admin.obj(outdoors)}, quiet=True)")
    admin.py("import world.creatures.wildlife as w; w.SMALL_GAME_CHANCE = 1.0; w.BIG_GAME_CHANCE = 0.0")
    try:
        player.read(quiet=0.5)
        admin.py(f"__import__('world.creatures.wildlife', fromlist=['x']).come_upon_game({admin.obj(player.dbref)})")
        assert "You notice hare in the distance." in player.read(expect="in the distance", timeout=10)
        assert admin.eval(f"len([c for c in {admin.obj(outdoors)}.contents if c.tags.has('game', category='wildlife')])") == "1"
        admin.py(f"{admin.obj(player.dbref)}.move_to({admin.obj(room)}, quiet=True)")
        assert admin.eval(f"len([c for c in {admin.obj(outdoors)}.contents if c.tags.has('game', category='wildlife')])") == "0"
    finally:
        admin.py("import world.creatures.wildlife as w; w.SMALL_GAME_CHANCE = 0.08; w.BIG_GAME_CHANCE = 0.03")


def test_foraging_off_the_land(player, admin, outdoors):
    admin.py(f"{admin.obj(player.dbref)}.move_to({admin.obj(outdoors)}, quiet=True)")
    admin.py("import commands.forage as f; f.real_chance = f.success_chance; f.success_chance = lambda skill, quality: 1.0")
    player.send("rest")
    try:
        started = player.send("forage")
        assert "You stand up." in started
        assert "You start searching the area for something to eat." in started
        found = player.read(expect="You find", timeout=15)
        assert started.index("You start searching") < (started + found).index("Foraging X...........")
        assert any(food in found for food in ("berries", "onions", "greens", "eggs", "burdock"))
        assert 0.9 < float(admin.eval(f"{admin.obj(outdoors)}.land_forage.used")) <= 1.0
    finally:
        admin.py("import commands.forage as f; f.success_chance = f.real_chance")


SURE_FINDS = (
    "import world.geography.finds as f; f.LandFind.real_chance = f.LandFind.chance; "
    "f.LandFind.chance = lambda self, actor, dark=False: 1.0"
)
REAL_FINDS = "import world.geography.finds as f; f.LandFind.chance = f.LandFind.real_chance"


def test_water_and_firewood_from_the_land(player, admin, outdoors):
    me = admin.obj(player.dbref)
    admin.py(f"{me}.move_to({admin.obj(outdoors)}, quiet=True)")
    belt = admin.create("typeclasses.objects.Belt", "belt", player.dbref)
    admin.py(f"{me}.equipment.add({admin.obj(belt)})")
    pack = admin.create("typeclasses.objects.Backpack", "backpack", player.dbref)
    admin.py(f"b = {admin.obj(pack)}; b.move_to({me}, quiet=True, move_type='wear'); {me}.equipment.add(b)")
    admin.create("world.physical.liquid.Waterskin", "waterskin", player.dbref)
    admin.create("typeclasses.light.Tinderbox", "flint and steel", player.dbref)
    admin.py(f"{me}.thirst.value = 10")
    admin.py(SURE_FINDS)
    try:
        assert "You attach a waterskin to belt." in player.send("attach waterskin")
        assert "You put a flint and steel in backpack." in player.send("put flint in backpack")
        player.send("search for water")
        found = player.read(expect="You find", timeout=15)
        assert "creek" in found
        assert "You fill the waterskin" in player.send("fill waterskin=creek")
        assert "until your thirst is quenched" in player.send("drink waterskin")
        player.send("search for firewood")
        assert "of firewood." in player.read(expect="of firewood", timeout=15)
        assert "You put a piece of firewood in backpack." in player.send("put firewood in backpack")
        assert "You start building a fire." in player.send("build fire")
        player.read(expect="You build a campfire and light it.", timeout=15)
    finally:
        admin.py(REAL_FINDS)


def test_gathering_firewood_for_a_while(player, admin, outdoors):
    admin.py(f"{admin.obj(player.dbref)}.move_to({admin.obj(outdoors)}, quiet=True)")
    me = admin.obj(player.dbref)
    admin.py(SURE_FINDS)
    try:
        started = player.send("search for firewood 2h")
        assert "You start searching the area for firewood." in started
        assert "You mean to keep at it for about 2 hours (20 min real time)." in started
        player.read(expect="of firewood", timeout=15)
        player.read(expect="of firewood", timeout=15)
        admin.py(f"from world import gameclock; {me}.actions.current.until = gameclock.now_seconds()")
        assert "You finish searching." in player.read(expect="You finish searching", timeout=15)
    finally:
        admin.py(REAL_FINDS)


def test_a_single_step_into_the_next_area(player, admin, outdoors):
    admin.py(f"{admin.obj(player.dbref)}.move_to({admin.obj(outdoors)}, quiet=True)")
    assert "There's no way due east from here" in player.send("east")
    started = player.send("se")
    assert "You head off southeast." in started
    assert "It will take about" in started
    assert "real time)." in started
    arrived = player.read(expect="Exits:", timeout=20)
    assert "Walking southeast X" in started + arrived
    assert admin.eval(f"{admin.obj(player.dbref)}.location.cell.key()") != admin.eval(f"{admin.obj(outdoors)}.cell.key()")
    start_name = admin.eval(f"{admin.obj(outdoors)}.key")
    assert f"northwest (to {start_name})" in player.send("look")


def test_mark_a_spot_and_travel_back_to_it(player, admin, outdoors):
    admin.py(f"{admin.obj(player.dbref)}.move_to({admin.obj(outdoors)}, quiet=True)")
    spring = admin.create("world.physical.liquid.WaterSource", "spring", outdoors)
    assert "You mark spring as base." in player.send("mark spring as base")
    assert "You mark the spot where you stand as camp." in player.send("mark here as camp")
    assert "camp (your mark)" in player.send("look")
    listed = player.send("mark")
    assert "base: spring," in listed
    assert "camp:" in listed
    player.send("se")
    player.read(expect="Exits:", timeout=20)
    started = player.send("travel base")
    assert "You set off toward base." in started
    assert "at a walk." in started
    came = player.read(expect="You come up to spring", timeout=30)
    assert "You arrive at" in came
    assert admin.eval(f"{admin.obj(player.dbref)}.location.id") == admin.eval(f"{admin.obj(outdoors)}.id")
    assert admin.eval(
        f"__import__('world.geography.proximity', fromlist=['x']).together({admin.obj(player.dbref)}, {admin.obj(spring)})"
    ) == "True"
    assert "You forget the mark camp." in player.send("unmark camp")
    assert "camp (your mark)" not in player.send("look")


def test_goes_for_known_water_in_the_middle_of_a_long_task(player, admin, outdoors):
    me = admin.obj(player.dbref)
    admin.py(f"{me}.move_to({admin.obj(outdoors)}, quiet=True); {me}.stop_metabolism()")
    admin.py("[s.delete() for s in __import__('world.physical.liquid', fromlist=['x']).WaterSource.objects.all()]")
    admin.create("world.physical.liquid.Waterskin", "waterskin", player.dbref)
    player.send("se")
    player.read(expect="Exits:", timeout=20)
    beyond = admin.eval(f"{me}.location.dbref")
    admin.create("world.physical.liquid.WaterSource", "pool", beyond)
    player.send("mark pool as well")
    player.send("nw")
    player.read(expect="Exits:", timeout=20)
    log = admin.create("typeclasses.light.Firewood", "firewood", player.dbref)
    player.send("drop firewood")
    admin.py("import world.actions.seek as s; s.real_random = s.random; s.random = lambda: 1.0")
    try:
        player.send("search for firewood 20h")
        admin.py(f"{me}.thirst.value = 1500; {me}.metabolism_tick(0.01)")
        trip = player.read(expect="You go back to searching", timeout=60)
        for told in ("You set off to fetch water.", "You take a drink from pool.", "You fill waterskin from pool."):
            assert told in trip
        assert "firewood" in player.send("look")
        assert "You stop searching." in player.send("stop")
    finally:
        admin.py("import world.actions.seek as s; s.random = s.real_random")


def test_what_you_leave_in_an_area_you_can_go_back_to(player, admin, outdoors):
    admin.py(f"{admin.obj(player.dbref)}.move_to({admin.obj(outdoors)}, quiet=True)")
    for _ in range(2):
        admin.create("typeclasses.light.Firewood", "firewood", player.dbref)
        player.send("drop firewood")
    player.send("step away")
    seen = player.send("look")
    assert "In the distance:" in seen
    assert "(2)" in seen
    player.send("approach firewood")
    player.read(expect="You come up to", timeout=15)
    assert "In the distance: firewood" not in player.send("look")
