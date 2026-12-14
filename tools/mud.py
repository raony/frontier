"""Run a sequence of commands against a running MUD and print the transcript.

Usage:
  uv run python tools/mud.py [options] "look" "get apple" ":wait 2" "inventory"
  uv run python tools/mud.py --register --user tester --password secret123 "look"
  uv run python tools/mud.py --file script.txt

Lines starting with ':' are client directives:
  :wait <seconds>      sleep, then print whatever arrived meanwhile
  :expect <regex>      fail (exit 1) unless the previous output matches
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mudclient import MudClient, MudClientError


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("commands", nargs="*", help="commands to send, in order")
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", type=int, default=4000)
    parser.add_argument("--user", default="owner")
    parser.add_argument("--password", default="123")
    parser.add_argument("--register", action="store_true", help="create the account before logging in")
    parser.add_argument("--file", type=Path, help="read commands from a file, one per line")
    parser.add_argument("--quiet", type=float, default=0.5, help="seconds of silence that end a response")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    commands = list(args.commands)
    if args.file:
        commands += [line.rstrip("\n") for line in args.file.read_text().splitlines() if line.strip()]

    try:
        client = MudClient(args.host, args.port)
    except OSError as err:
        print(f"Cannot connect to {args.host}:{args.port}: {err}. Is the server running?", file=sys.stderr)
        return 2

    with client:
        try:
            if args.register:
                print(client.register(args.user, args.password).strip())
            else:
                print(client.login(args.user, args.password).strip())
            last_output = ""
            for command in commands:
                if command.startswith(":wait"):
                    seconds = float(command.split(maxsplit=1)[1])
                    time.sleep(seconds)
                    last_output = client.read(quiet=0.2)
                    print(f"\n:: waited {seconds}s\n{last_output.rstrip()}")
                elif command.startswith(":expect"):
                    regex = command.split(maxsplit=1)[1]
                    if not re.search(regex, last_output):
                        print(f"\n:: EXPECTATION FAILED: {regex!r}", file=sys.stderr)
                        return 1
                    print(f":: ok {regex!r}")
                else:
                    last_output = client.send(command, quiet=args.quiet)
                    print(f"\n> {command}\n{last_output.rstrip()}")
            client.quit()
        except MudClientError as err:
            print(f"\n:: ERROR: {err}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
