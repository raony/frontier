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

## Manual testing
After code changes, start or reload the server (`uv run evennia start` / `uv run evennia reload`, or
`reload` in-game), connect via telnet to `localhost:4000` and check: `look`, `inventory`,
`ex <obj>` to inspect attributes/tags, the command itself, and its error cases (no args,
missing object, wrong object type, invalid state).

## Docs
- `docs/game-goal.md` - survival game design goals
- `docs/world-architecture.md` - `world/` package layout (living, physical, equipment)
- `docs/command-patterns.md`, `docs/testing.md`, `docs/evennia-tags.md`, `docs/skills.md`
- `docs/llm-integration-plan.md` - not yet implemented plan for LLM-generated descriptions
