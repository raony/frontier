# Climate: seasons, weather, air

Everything here is in `world/climate/`. Nothing about the weather is stored: it is a
function of the place and the game time, so it survives reloads and clock changes.

## Seasons (`seasons.py`)

The year has twelve months of thirty days and starts with spring: spring is months 1-3,
summer 4-6, autumn 7-9, winter 10-12. A season lasts 15 real days.

- **Day length** (`gameclock.daylight_shift`): the sun rises at 6:00 and sets at 18:00 at
  the start of the year, 4:00 and 20:00 as summer begins, 8:00 and 16:00 as winter does.
  Sky messages, `until dusk` and the light all follow it.
- **Warmth** (`warmth`): warmest a month into summer, coldest a month into winter.
- **Forage** (`world/geography/forage.py`): the land yields 0.8 of its quality in spring,
  1.0 in summer, 1.2 in autumn, 0.4 in winter (`Biome.by_season`; coast and marsh vary
  less), and less still under snow. What is found changes too (`IN_SEASON`).

## Air (`outdoors.py`)

`location.air` is the temperature of a place: for areas and the outdoor places in them it
comes from the biome and the weather, for hand-built rooms it is `temperature`.

    biome mean + season_swing x warmth + warm or cold spell (up to 5)
      + day_swing by the hour (less under clouds; warmest at 15:00) - 2 while it rains

| | early spring | early summer | midwinter |
|---|---|---|---|
| plains, day / night | 11 / 3 | 26 / 16 | 7 / -3 |
| forest | 9 / 3 | 22 / 15 | 5 / -2 |
| mountains | 1 / -7 | 15 / 5 | -4 / -13 |

A creature feels `felt_temperature`: that air, plus the fires it is right by, plus up to 5
degrees of sunshine. Wind thins the layer of still air around the body (`thermal.air_layer`).

## Weather (`weather.py`)

Smooth noise over the map and time gives each region a wetness and a wind; it drifts east,
so neighbouring regions share fronts. The wettest part of the time, as large as the
season's share (spring 16%, summer 10%, autumn 20%, winter 18%) times the biome's `rain`,
is rain; the time around it is cloudy. Below 1.5 C it snows. Snow on the ground adds up
what fell and melted over the last twelve days, slows walking (twice as long at 40 cm) and
buries forage.

What gets to someone (`outdoors.reaching`): trees catch part of the rain (`canopy`), an
overhang all of it, a hollow or thicket most of the wind (`LocalPlaceKind.rain`, `.wind`),
and so do things with `lets_in` that they are by.

Effects: clouds dim the sun and hide the moon and the sun's place (`time`); steady rain
stops anyone building a fire in the open and puts out embers, a downpour puts out flames.

`watch.py` runs every 20 seconds and tells players outdoors when the rain, snow or wind
changes.

## Commands

- `weather`: what the sky is doing. `look` shows it too; `date` names the season.
- `@weather <clear|cloudy|drizzle|rain|storm|windy>` (builders) holds the weather still
  everywhere, `@weather free` lets it change again, `@weather` shows the numbers here.
- `@temperature <celsius>` fixes the air of one place, `@temperature free` releases it.

## Testing

`keep_daylight` in unit tests holds a clear summer noon. Integration tests run with the
weather held at `clear`; hold something else and put `clear` back when done.
