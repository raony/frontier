# Timed actions

Some things take game time: travelling a mile, searching for food, and later building,
crafting and cooking. They all go through `world.actions`.

## Model

- An `Action` is a persistent Evennia Script stored on its actor under the key `action`.
  It survives a server reload, and a creature only ever has one.
- It runs in steps:
  - `at_begin()` checks that the action can start and returns the game seconds until
    the first step. It raises `ActionFailed("message")` to refuse.
  - `at_step()` does the work and returns the game seconds until the next step, or
    `None` when the action is done. It can also raise `ActionFailed`.
  - Foraging takes one step. A journey takes one step per mile.
- Durations are game seconds. `real_seconds()` converts them with `TIME_FACTOR`.
  `world.actions.action.TIME_SCALE` speeds every action up in tests.
- A step is split into up to `BAR_WIDTH` (12) ticks. Each tick sends the actor a
  progress prompt such as `Travelling north ....X.......`. Prompts are sent without a
  line end, so clients that keep the prompt in place (Mudlet, the Evennia webclient)
  show the X moving. `finish_step()` runs the remaining ticks at once (for tests).
- `Walk` crosses one exit that takes time (`Exit.travel_seconds(mover)`; base exits
  take `travel_minutes`, 0 by default). The exit command starts it; `Travel` is a
  series of walks.
- `creature.actions` is the `ActionHandler`:
  - `start(ActionClass, **attributes)` begins an action, interrupting the current one;
  - `current` and `busy` report what the creature is doing;
  - `interrupt()` stops it.
- `ActorMixin`, the first base of `Creature`, interrupts the current action when the
  creature:
  - walks off on its own (`at_post_move`). Moves the action makes itself go through
    `Action.traverse` and don't count;
  - lies down to rest, including when it passes out;
  - dies. Dying stops the action silently.
- Each step also checks that the actor is still where the action left it, and is not
  resting, unconscious or dead.
- An interruption is announced to the room as "X stops <noun>." (`Action.noun`). Override
  `at_interrupt` to clean up.
- A `strenuous` action (the default) counts as activity, so it tires the creature and
  makes body heat like walking does.

## What busy creatures may still do

Looking, `status`, `inventory`, talking, shouting, eating a bite, drinking and handling what is in
hand or in reach don't interrupt an action. Starting another action, moving, lying down,
passing out, being attacked or dying does. Talking gives away someone who hides.

## Seeking

`world.actions.seek.Seek` is the common ground of looking for something: foraging
(`commands/forage.py`), searching for things lost to sight (`world/geography/search.py`)
and, later, hunting. A seek takes `minutes` and `effort`. When the time is up it looks
over `candidates()` and finds the first that passes `chance(candidate)`, which works from
skill (`skill_value`, 0 untrained to 3 master) and the land. `at_found` handles the
find; otherwise the seeker is told `nothing_found`. `ensure_possible` refuses to start or
finish (hands full, too dark).

## Commands

- `stop` / `halt`: give up the current action.
- An exit that takes time: "You head off north." then the progress prompt, then the
  move.

## Rest breaks, stints and looking after yourself

- **Rest breaks.** After a step of strenuous work, a creature at `BREAK_TIRED` (25,
  "tired") or more sits down (`on_break`), rests `BREAK_MINUTES` at a time until below
  `RESTED_BELOW` (10, "fresh") or until it stands up on its own, then goes back to the
  work. Journeys rest the same way between legs. A break isn't strenuous, and the prompt
  shows "Resting".
- **Stints.** Any action can be kept up for a while. Given `until` (absolute game
  seconds) it starts another round (`at_begin` again) each time one is done, as long as
  a round still fits in the time left, then says "You finish <noun>.". An action only has
  to describe one round. `raise RoundFailed(...)` for a round that came to nothing but
  may go better next time; any other `ActionFailed` (hands full, picked clean) ends the
  stint. Override `wants_more` to stop early (a lost thing found is found).
- **Commands take the time off the end of their arguments** with
  `gameclock.split_span` (`2h`, `for 90 minutes`, `until dusk`, `until dawn`...) and start
  the action with `commands.spans.start_for`. `forage 4h`, `search for firewood until
  dusk`. `rest 2h` and `sleep until dawn` are states, not actions: `lie_until` gets you up
  on the first metabolism tick after the time.
- **Sleep.** After a step, a creature that is drowsy (16 hours owed) at night, or sleepy
  (24) at any hour, lies down to sleep and goes on with the work after waking. It is the
  same kind of break (`on_break` with `sleeping`).
- **Looking after yourself** (`world/living/selfcare.py`), on every metabolism tick of a
  person who is awake: thirsty, they drink from the water they are by (and fill their
  skins) or from water carried anywhere; hungry, they eat from carried food until the
  hunger passes; tired with nothing to do and nobody at the keyboard for `IDLE_SECONDS`,
  they sit down to rest.
- **Fetching water** (`world/geography/fetch_water.py`): thirsty on a stint with nothing
  left to drink, a person puts the work aside (`Action.plan`), travels to the nearest fresh
  water they know (up to `FARTHEST_MINUTES` of walking one way), drinks, fills every skin,
  comes back to where they were (and to the pile they left there) and takes the work up
  again (`Action.resume`). `stop` on the way drops both. People know the water they found,
  marked or saw on entering an area in the light (`memory.known_water`).

## Adding an action

```python
class BuildShelter(Action):
    noun = "building a shelter"

    def at_begin(self):
        if not self.actor.location.tags.has("outdoors"):
            raise ActionFailed("There is no room for a shelter here.")
        return 45 * 60

    def at_step(self):
        ...
        return None
```

The command calls `caller.actions.start(BuildShelter)`, catches `ActionFailed`, and
announces the start. The outcome is announced from `at_step`.

## Why these mechanisms

| Need | Mechanism | Why |
|---|---|---|
| Steps of an action | One persistent Script per busy creature | Each step needs its own timing, and the action has to survive a reload |
| Metabolism | `TICKER_HANDLER` | Every creature ticks at the same interval, so one shared timer serves them all. Simultaneous ticks are invisible because they change only internal state |
| Animal wandering | One Script per animal | Each animal has its own phase. With a shared ticker, animals would visibly move at the same moment |
| Fuel left in a light | Computed when someone looks, from the game time it was lit | Nothing has to run while the light burns |
| Burning out | One Script for the light | Fires the burn-out message at the right moment |
| Short reactions (a dog fetching) | `utils.delay` | Losing one to a reload doesn't matter |
