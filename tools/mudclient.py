"""Minimal telnet client for driving the MUD from scripts and tests.

Telnet option negotiation is refused (we never enable MCCP, GMCP, etc.) so the
stream stays plain text, and ANSI color codes are stripped from the output.
"""

from __future__ import annotations

import re
import select
import socket
import time

IAC = 255
DONT = 254
DO = 253
WONT = 252
WILL = 251
SB = 250
SE = 240

ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


class MudClientError(Exception):
    pass


class MudClient:
    """A blocking telnet connection to an Evennia server."""

    def __init__(self, host: str = "localhost", port: int = 4000, timeout: float = 10.0):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.sock.setblocking(False)
        self._pending = b""
        self.transcript: list[str] = []

    def __enter__(self) -> "MudClient":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def close(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass

    def _strip_telnet(self, data: bytes) -> bytes:
        """Remove telnet commands from data, refusing every option offered."""
        data = self._pending + data
        self._pending = b""
        out = bytearray()
        replies = bytearray()
        i = 0
        while i < len(data):
            byte = data[i]
            if byte != IAC:
                out.append(byte)
                i += 1
                continue
            if i + 1 >= len(data):
                self._pending = data[i:]
                break
            command = data[i + 1]
            if command == IAC:
                out.append(IAC)
                i += 2
            elif command in (DO, DONT, WILL, WONT):
                if i + 2 >= len(data):
                    self._pending = data[i:]
                    break
                option = data[i + 2]
                if command == DO:
                    replies += bytes([IAC, WONT, option])
                elif command == WILL:
                    replies += bytes([IAC, DONT, option])
                i += 3
            elif command == SB:
                end = data.find(bytes([IAC, SE]), i + 2)
                if end == -1:
                    self._pending = data[i:]
                    break
                i = end + 2
            else:
                i += 2
        if replies:
            self.sock.sendall(bytes(replies))
        return bytes(out)

    def _clean(self, raw: bytes) -> str:
        text = raw.decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "")
        return ANSI_RE.sub("", text)

    def read(self, quiet: float = 0.4, timeout: float | None = None, expect: str | None = None) -> str:
        """Read until no data arrives for `quiet` seconds.

        With `expect`, keep reading (ignoring quiet gaps) until the regex matches
        the cleaned output, then collect whatever follows within `quiet`.
        Raises MudClientError if `expect` is not seen before `timeout`.
        """
        timeout = self.timeout if timeout is None else timeout
        deadline = time.monotonic() + timeout
        pattern = re.compile(expect, re.S) if expect else None
        matched = pattern is None
        buffer = b""
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            wait = min(quiet, remaining) if matched else remaining
            ready, _, _ = select.select([self.sock], [], [], wait)
            if not ready:
                if matched:
                    break
                continue
            chunk = self.sock.recv(65536)
            if not chunk:
                raise MudClientError("connection closed by server")
            buffer += self._strip_telnet(chunk)
            if not matched and pattern.search(self._clean(buffer)):
                matched = True
        text = self._clean(buffer)
        if not matched:
            raise MudClientError(f"timed out waiting for {expect!r}; got:\n{text}")
        self.transcript.append(text)
        return text

    def send(self, command: str, quiet: float = 0.4, timeout: float | None = None, expect: str | None = None) -> str:
        """Send a command and return the text received in response."""
        self.transcript.append(f"> {command}\n")
        self.sock.sendall(command.encode("utf-8") + b"\r\n")
        return self.read(quiet=quiet, timeout=timeout, expect=expect)

    def quit(self) -> None:
        """Log out politely and close the connection."""
        try:
            self.sock.sendall(b"quit\r\n")
        except OSError:
            pass
        self.close()

    def login(self, username: str, password: str) -> str:
        self.read(expect=r"create <username>")
        output = self.send(f"connect {username} {password}", quiet=0.3)
        if "Incorrect" in output or "not found" in output.lower():
            raise MudClientError(f"login failed for {username}: {output}")
        return output

    def register(self, username: str, password: str) -> str:
        self.read(expect=r"create <username>")
        output = self.send(f"create {username} {password}", expect=r"intended|new account|\S", quiet=0.2)
        if "Is this what you intended" in output:
            output = self.send("y", expect=r"new account|\S", quiet=0.2)
        if "A new account" not in output:
            raise MudClientError(f"account creation failed for {username}: {output}")
        return self.send(f"connect {username} {password}", quiet=0.3)
