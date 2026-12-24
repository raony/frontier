"""Fixtures that boot a real, isolated Evennia server for integration tests.

The game directory is copied to a temporary folder so the test server gets its
own database, pid files, logs and ports, and never touches the dev server.
"""

from __future__ import annotations

import itertools
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

import pytest

from mudclient import MudClient

GAME_DIR = Path(__file__).resolve().parents[1]
GAME_PACKAGES = ["commands", "server", "typeclasses", "web", "world"]
IGNORED = shutil.ignore_patterns("__pycache__", "*.db3", "*.log", "*.log.*", "*.pid", "*.restart", "secret_settings.py")
ADMIN_USER = "owner"
ADMIN_PASSWORD = "integration"
EVENNIA = str(Path(sys.executable).parent / "evennia")

INTEGRATION_SETTINGS = """\
from server.conf.settings import *

TELNET_PORTS = [{telnet}]
AMP_PORT = {amp}
WEBSERVER_ENABLED = False
WEBSOCKET_CLIENT_ENABLED = False
SSL_ENABLED = False
SSH_ENABLED = False
MAX_CONNECTION_RATE = 100000
MAX_COMMAND_RATE = 100000
CREATION_THROTTLE_LIMIT = None
LOGIN_THROTTLE_LIMIT = None
AUTH_PASSWORD_VALIDATORS = []
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
"""


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@dataclass
class MudServer:
    game_dir: Path
    port: int
    host: str = "localhost"

    def evennia(self, *args: str, env: dict | None = None, timeout: float = 180) -> subprocess.CompletedProcess:
        return subprocess.run(
            [EVENNIA, "--settings", "integration_settings.py", *args],
            cwd=self.game_dir,
            env={**os.environ, **(env or {})},
            capture_output=True,
            text=True,
            timeout=timeout,
        )

    def connect(self) -> MudClient:
        return MudClient(self.host, self.port)

    def log(self) -> str:
        path = self.game_dir / "server" / "logs" / "server.log"
        return path.read_text() if path.exists() else ""


def wait_for_port(port: int, timeout: float = 60) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("localhost", port), timeout=1):
                return
        except OSError:
            time.sleep(0.3)
    raise RuntimeError(f"server did not open port {port} within {timeout}s")


def wait_until_ready(server: "MudServer", timeout: float = 60) -> None:
    """Wait for the restart that follows Evennia's initial setup to finish."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        log = server.log()
        setup_done = log.find("Initial setup complete")
        if setup_done != -1 and "successfully restarted" in log[setup_done:]:
            return
        time.sleep(0.3)
    raise RuntimeError(f"server not ready within {timeout}s:\n{server.log()[-3000:]}")


@pytest.fixture(scope="session")
def mud_server():
    tmp = Path(tempfile.mkdtemp(prefix="frontier-it-"))
    for package in GAME_PACKAGES:
        shutil.copytree(GAME_DIR / package, tmp / package, ignore=IGNORED)
    (tmp / "server" / "logs").mkdir(exist_ok=True)
    server = MudServer(game_dir=tmp, port=free_port())
    (tmp / "server" / "conf" / "integration_settings.py").write_text(
        INTEGRATION_SETTINGS.format(telnet=server.port, amp=free_port())
    )

    migrate = server.evennia("migrate")
    if migrate.returncode != 0:
        raise RuntimeError(f"migrate failed:\n{migrate.stdout}\n{migrate.stderr}")
    start = server.evennia(
        "start",
        env={"EVENNIA_SUPERUSER_USERNAME": ADMIN_USER, "EVENNIA_SUPERUSER_PASSWORD": ADMIN_PASSWORD},
    )
    if start.returncode != 0:
        raise RuntimeError(f"start failed:\n{start.stdout}\n{start.stderr}")
    try:
        wait_for_port(server.port)
        wait_until_ready(server)
        yield server
    finally:
        server.evennia("stop", timeout=60)
        if os.environ.get("FRONTIER_KEEP_IT_DIR"):
            print(f"\nIntegration game dir kept at {tmp}")
        else:
            shutil.rmtree(tmp, ignore_errors=True)


@pytest.fixture(scope="session")
def admin_session(mud_server):
    client = mud_server.connect()
    client.login(ADMIN_USER, ADMIN_PASSWORD)
    client.send("@settime 12:00", expect="It is now")
    client.send("@weather clear", expect="weather")
    client.send("py import world.geography.noticing as n, world.health.accidents as h; n.UNTRAINED = 10; h.FALL_PER_MILE = {}")
    yield client
    client.quit()


class Admin:
    """Builder-side helper used to set up scenarios through in-game commands."""

    def __init__(self, client: MudClient):
        self.client = client

    def run(self, command: str, **kwargs) -> str:
        return self.client.send(command, **kwargs)

    def py(self, code: str) -> str:
        """Run a single line of Python on the server via the `py` command."""
        return self.client.send(f"py {code}", expect=r">>> .*\n", quiet=0.15)

    def eval(self, expression: str) -> str:
        """Evaluate an expression on the server and return its printed value."""
        head, tail = uuid.uuid4().hex[:4], uuid.uuid4().hex[:4]
        marker = head + tail
        output = self.client.send(
            f"py print('<{head}' + '{tail}>' + str({expression}) + '</{head}' + '{tail}>')",
            expect=f"</{marker}>|Traceback|Error",
            quiet=0.05,
        )
        start = output.find(f"<{marker}>")
        end = output.find(f"</{marker}>")
        if start == -1 or end == -1:
            raise AssertionError(f"could not evaluate {expression!r}:\n{output}")
        return output[start + len(marker) + 2 : end]

    def create(self, typeclass: str, key: str, location: str) -> str:
        """Create an object at `location` (a dbref) and return its dbref."""
        return self.eval(
            f"evennia.create_object('{typeclass}', key='{key}', location=evennia.search_object('{location}')[0]).dbref"
        )

    def lit_room(self, key: str) -> str:
        """Create an outdoor room, lit by the sun (the session clock is kept at noon)."""
        return self.eval(f"evennia.create_object('typeclasses.rooms.ExternalRoom', key='{key}').dbref")

    def dark_room(self, key: str) -> str:
        """Create an indoor room with no light."""
        return self.eval(f"evennia.create_object('typeclasses.rooms.Room', key='{key}').dbref")

    def set_time(self, clock: str) -> str:
        return self.run(f"@settime {clock}", expect="It is now|must|Use")

    def exit(self, key: str, source: str, destination: str, typeclass: str = "typeclasses.exits.Exit") -> str:
        """Create a one-way exit and return its dbref."""
        return self.eval(
            f"evennia.create_object('{typeclass}', key='{key}', location=evennia.search_object('{source}')[0], "
            f"destination=evennia.search_object('{destination}')[0]).dbref"
        )

    def obj(self, dbref: str) -> str:
        """Python expression that resolves `dbref` on the server, for use in py/eval."""
        return f"evennia.search_object('{dbref}')[0]"

    def teleport(self, target: str, destination: str) -> str:
        return self.py(f"evennia.search_object('{target}')[0].move_to(evennia.search_object('{destination}')[0], quiet=True)")


@pytest.fixture
def admin(admin_session):
    return Admin(admin_session)


@pytest.fixture
def clock(admin):
    """Lets a test move the game clock; noon is restored afterwards."""
    yield admin
    admin.set_time("12:00")


_counter = itertools.count(1)


@pytest.fixture
def make_player(mud_server, admin):
    """Factory: create a fresh account, log it in and place it in `room` (a dbref)."""
    clients: list[MudClient] = []

    def factory(room: str | None = None, name: str | None = None) -> MudClient:
        name = name or f"tester{next(_counter)}{uuid.uuid4().hex[:4]}"
        client = mud_server.connect()
        client.register(name, "password")
        client.name = name
        client.dbref = admin.eval(f"evennia.search_object('{name}', typeclass='typeclasses.characters.Character')[0].dbref")
        if room:
            admin.teleport(client.dbref, room)
            client.read(quiet=0.3)
        clients.append(client)
        return client

    yield factory
    for client in clients:
        client.quit()


@pytest.fixture
def room(admin, request):
    """A fresh lit room, unique to the test."""
    return admin.lit_room(f"Room {request.node.name}"[:60])


@pytest.fixture
def player(make_player, room):
    """A fresh player standing in a fresh lit room."""
    return make_player(room)


@pytest.fixture(autouse=True)
def no_server_tracebacks(mud_server):
    """Fail any test during which the server logged a traceback."""
    log_size = len(mud_server.log())
    yield
    new_log = mud_server.log()[log_size:]
    if "Traceback" in new_log:
        pytest.fail(f"server logged a traceback during the test:\n{new_log[-3000:]}")
