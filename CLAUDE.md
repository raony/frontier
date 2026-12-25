@AGENTS.md

## Environment
- Dependencies are managed with uv (`pyproject.toml` + `uv.lock`, Python pinned in
  `.python-version`). Run everything through `uv run`; add deps with `uv add <pkg>`.
- Run tests: `uv run evennia test --settings settings.py .` (or a dotted path such as
  `world.living.tests.test_food`). Never pass `-v`: it only prints the framework version.
- To run arbitrary Python against the game, use `uv run evennia shell -c "..."` instead of
  `python -c`, so Django and Evennia are initialized.
- Local dev superuser is `owner` / `123`. On a fresh database run
  `EVENNIA_SUPERUSER_USERNAME=owner EVENNIA_SUPERUSER_PASSWORD=123 uv run evennia start`;
  without those variables Evennia prompts for it and recurses forever when there is no TTY.

## Code style
- No inline or section comments (`# Check if...`, `# --- Lighting ---`). Code should be
  self-documenting; use docstrings, and comment only to explain a non-obvious *why*.
- Commands follow `docs/command-patterns.md`: `caller = self.caller`, `self.lhs`/`self.rhs`,
  `caller.search_item()`, `self.get_display_name(obj)`, `self.send_room_message()`,
  early returns for errors.
- Tests live in a `tests/` subpackage next to the code they cover and use Evennia's
  `EvenniaTest` / `EvenniaCommandTest` helpers (see `docs/testing.md`).
- Use Tags for categorical/state properties and Attributes (`AttributeProperty`) for values.
  Never store live object instances in Attributes; store ids. Avoid writing Attributes in
  `at_init` or during server startup.

## Testing workflow
Every change gets unit tests, an integration test and a manual check.

1. **Unit tests** (`uv run evennia test --settings settings.py .`): Evennia's test runner,
   in-process, fast feedback on handlers, typeclasses and command logic.
2. **Integration tests** (`uv run pytest`, 4 parallel workers each with its own server; `-n 0` to run serially): `integration/conftest.py` copies the game to a
   temp dir and boots a real, isolated server (own DB and random ports, so the dev server
   keeps running), then drives it over telnet. Fixtures:
   - `player` - fresh account standing in a fresh lit room (`room` fixture, a dbref)
   - `make_player(room)` - more players, e.g. to check what bystanders see
   - `admin` - superuser session for setup: `admin.create(typeclass, key, location)`,
     `admin.lit_room(key)`, `admin.exit(key, src, dst, typeclass)`, `admin.py(code)`,
     `admin.eval(expr)`, `admin.obj(dbref)` (expression resolving a dbref)
   - `client.send(cmd)` returns the cleaned response; `client.read(quiet=0.5)` collects
     messages caused by others.
   A test fails if the server logs a traceback while it runs. Known bugs are kept as
   `xfail(strict=True)` tests until fixed. `FRONTIER_KEEP_IT_DIR=1` keeps the temp game dir
   (and its `server/logs/`) for debugging.
3. **Manual testing** against the dev server: `uv run evennia start` (or `reload` after code
   changes), then script a session with `tools/mud.py`, which logs in, runs commands and
   prints the transcript:
   ```
   uv run python tools/mud.py "look" "get apple" ":wait 2" "inventory"
   uv run python tools/mud.py --register --user alice --password alice "look"
   uv run python tools/mud.py --user alice --password alice "east" ":expect Creek"
   ```
   Log in as `owner` for builder/`py` commands; use a regular account to see the player's
   perspective (superusers bypass locks). Check the happy path, error cases (no args,
   missing object, wrong type, invalid state) and `server/logs/server.log` for tracebacks.
   For local dev, `server/conf/secret_settings.py` (gitignored) can disable throttles:
   `CREATION_THROTTLE_LIMIT = None`, `LOGIN_THROTTLE_LIMIT = None`, `AUTH_PASSWORD_VALIDATORS = []`.

## Docs
- `docs/game-goal.md` - survival game design goals
- `docs/world-architecture.md` - `world/` package layout (living, physical, equipment)
- `docs/backlog.md` - working backlog (keep it current)
- `docs/playtest.md` - what is new since the owner's last playtest and how to try it
- `docs/architecture.md` - target architecture (body, handlers, systems)
- `docs/game-time.md` - in-game clock model, how to set it and how to test it
- `docs/climate.md` - seasons, weather, outdoor air
- `docs/woodwork.md` - kinds of wood, cutting, building in stages, dwellings
- `docs/actions.md` - timed actions (travel, forage): one at a time, interruptible
- `docs/geography.md` - region map, generated areas, local places, travel
- `docs/health-and-temperature.md` - conditions instead of HP, body heat, clothing layers
- `docs/command-patterns.md`, `docs/testing.md`, `docs/evennia-tags.md`, `docs/skills.md`
- `docs/llm-integration-plan.md` - not yet implemented plan for LLM-generated descriptions
