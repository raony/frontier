# Game Time

All clock logic lives in `world/gameclock.py`. Do not call Evennia's `gametime` or
`custom_gametime` directly from game code.

## Model

```
game seconds = TIME_GAME_EPOCH + (runtime - gametime_offset) * TIME_FACTOR
```

- `runtime` is Evennia's accumulated server uptime. It persists across reloads and
  restarts and does **not** advance while the server is down, so the world freezes.
- `TIME_FACTOR = 6`: one real hour is six game hours; a game day lasts four real hours.
- Calendar (`settings.TIME_UNITS`): 60 s minutes, 60 min hours, 24 h days, 30-day
  months, 12-month years. Months and days are 1-based in `GameDateTime`.
- `TIME_GAME_EPOCH` is year 1, month 1, day 1, 06:00.
- `gametime_offset` is stored in Evennia's `ServerConfig`. Setting the clock only moves
  this offset, so it applies immediately, needs no reload and survives restarts.
  Never edit `TIME_GAME_EPOCH` to change the current time.

## API

- `gameclock.now() -> GameDateTime`
- `gameclock.set_now(GameDateTime(...))`, `gameclock.set_time_of_day(h, m, s)`: also
  restart the watch on the sky from the new moment.
- `gameclock.sunlight_level()`: 0 at night, 100 by day, linear ramps 05-07 and 18-20 when
  day and night are equal; `daylight_shift()` moves them with the season (up to two hours).
- `gameclock.describe_sun()`

## What depends on the clock

- Players read the hour from the sky with `time` (outdoors only; time keeping refines the
  guess) and the date with `date`, which works anywhere: people keep count of the days.
- `ExternalRoom` is a light source whose level is the sunlight level, so outdoor rooms
  are dark at night unless the moon lights them. Indoor `Room`s have no light of their own.
- `world/ingame_time.py` tells everyone awake outdoors what the sky does (`SKY_MOMENTS`):
  first light 05:30, sunrise 06:00, sun low 17:00, sunset 18:00, dusk 19:00, nightfall
  19:36 (when it gets too dark to see); hours of the equinox, shifted by the season. One persistent ticker compares the clock with its
  last look every `SKY_CHECK_SECONDS`; nothing is scheduled ahead, so no moment is lost to
  a late timer, a reload or a change of the clock.
- The moon (`world/moon.py`): a month is one cycle, new on the 1st, full on the 16th. It
  rises 48 minutes later each day (a full moon at dusk). From about the 11th to the 21st it
  gives enough light to see by on open land while it is well up; under trees half of it
  gets through, never enough. `time` tells its phase, and people outdoors are told when it
  starts or stops lighting the night. Looking out over the next mile (`look north`) needs
  the light of the sky: a torch or a campfire only shows what is close by.
- Metabolism ticks every `TICK_GAME_MINUTES` (10) of game time, through one shared
  `TICKER_HANDLER` subscription per creature (started at creation and on revival, removed
  on death). It runs on real time, so it is consistent with the clock but not affected by
  setting it.
- Timed actions (travel, forage; `docs/actions.md`) last game seconds converted with
  `TIME_FACTOR`.

## Commands

- `time` (players): describes the sun outdoors; `time_keeping` skill adds an estimate.
- `@settime HH:MM[:SS]`, `@setdatetime [Y-M-D HH:MM[:SS]]` (Builder): set or show.
- `@uptime` (Builder): Evennia's raw server/game time statistics.

## Testing

- Unit tests patch `evennia.utils.gametime.runtime` (see `world/tests/test_gameclock.py`)
  and `world.gameclock.now` for fixed moments. Tests out in generated areas call
  `keep_daylight(self)` (`world/geography/tests/daylight.py`) in `setUp`, so seeing,
  searching and noticing don't depend on the hour of the real clock.
- Integration tests use the `clock` fixture to change the time; it restores noon,
  which every session starts at so `ExternalRoom`s are lit. A 6-game-second wait is
  one real second, so events can be triggered by setting the time just before them.

## Showing lengths of time

Whenever the game tells a player how long something takes in game time it adds the real
time in brackets, using `gameclock.describe_span_and_real(game_seconds)`: "It will take
about 25 minutes (4 min real time)."
