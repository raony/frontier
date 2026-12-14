# Frontier

A survival-focused MUD built on [Evennia](https://www.evennia.com/). Players explore a
hex-based frontier world (each hex is roughly three miles across) while managing hunger,
thirst and tiredness under resource pressure.

## Setup

Requires [uv](https://docs.astral.sh/uv/). uv installs the pinned Python (3.14) and
Evennia into `.venv` automatically.

```bash
uv sync
uv run evennia migrate
EVENNIA_SUPERUSER_USERNAME=owner EVENNIA_SUPERUSER_PASSWORD=123 uv run evennia start
```

Connect with a MUD client or telnet to `localhost:4000`, or open the web client at
`http://localhost:4001`.

## Development

```bash
uv run evennia test --settings settings.py .   # run the test suite
uv run evennia reload                          # reload code into a running server
uv run evennia stop
```

See `docs/` for design goals, architecture and conventions.
