# Playtest notes

What changed since the last playtest (December 17, 2026) and how to try each thing in the
game. Newest work is at the bottom. Remove what has been tested.

Handy for testing (as `owner`): `@settime 17:55` moves the clock, `reset alice` makes her
well again, `py import world.actions.action as a; a.TIME_SCALE = 0.05` makes every action
20 times faster (put it back to `1.0` afterwards).

## 1. The sky tells you the time of day
Before, a single sunset message at 18:00 could come late, and nothing told you it was
getting dark. Now, awake and outdoors (also while busy), you are told of first light
(05:30), sunrise (06:00), the sun getting low (17:00), sunset (18:00), dusk (19:00) and
nightfall (19:36, when it gets too dark to see).

- Try: start `search for firewood`, then as owner `@settime 17:59:50`.
- Expect within seconds: "The sun sets beyond the western horizon."
- `@settime 19:35:50` gives "Night falls." and `look` is then too dark.

## 2. Do anything for a while
One shared mechanism now, so every repeatable action takes a time at the end: a length
(`2h`, `90m`, `for 3 hours`) or a moment (`until dusk`, `until dawn`, `until noon`,
`until sunset`, `until dark`, `until midnight`).

- `forage until dusk`, `search for firewood 2h` (fills your hands, then piles the wood at
  your feet), `search for water 4h` (stops as soon as it finds some).
- `rest 2h`: "You mean to rest for about 2 hours (20 min real time).", then you get up by
  yourself. `rest` again while lying down, with a time, sets the time.
- `sleep until dawn` or `sleep 6h`: you are up when the time comes (within ten game
  minutes), or awake earlier if you have slept enough.
