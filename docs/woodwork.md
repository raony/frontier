# Wood and building

`world/woodwork`: what grows, what is cut from it, and what is built.

## From tree to thing

| raw, from the land | with | worked into | used for |
|---|---|---|---|
| log (`fell tree`, 3 a tree) | axe | firewood (`split log`, 8), planks (`split log into planks`, 4) | cabins, chests |
| pole (`cut poles`, 3 a round) | anything sharp | | spears, bows, arrows, handles, frames, roofs |
| firewood (`chop wood`, 6 a tree; `search for firewood`) | axe / nothing | | fires, lean-tos |
| bark strips (`strip bark`) | anything sharp | fibres, then cord (`make`) | bowstrings, lashing |
| nettles, reeds (`search for fibres`) | nothing | fibres, then cord | the same |

Recipes for `make` are in `world/making.py`. `Tool.felling` and `Tool.lopping` set how fast a tool
fells trees and cuts poles (stone axe 1.0; steel axe 2.5 and 1.8; machete 0.6 and 3.0; stone knife
0 and 0.5).

## Kinds of wood

`species.py`. A biome lists its `woods` with how common each is; `growing_in(area)` picks two to four,
always the same for an area, and includes any its name or description speaks of. Where a biome's
`trees` is below 1 there is only brush: poles, no logs. Things made of wood keep its kind in `wood`:
it multiplies the `hunting_power` of spears (`shaft`) and bows (`bow`), how long a piece burns
(`burns`) and how long a building stands (`lasts`). The best wood at hand is used unless the
maker names one.

An area holds 12 trees and 30 rounds of saplings per point of `trees` (`cutting.TREES`,
`SAPLINGS`); they grow back in full over 720 and 120 days.

## Tools
`world/toolcare.py`. Every use goes through `use_tool(creature, tool, minutes)`, which wears down
`Tool.edge` (over `edge_hours` of work) and `Tool.soundness` (over `lasts_hours`). `keenness` slows
the work of a dull tool and `force` weakens its blow. `Sharpen` restores the edge at a small cost to
the tool, `Mend` replaces the parts in `mended_with`. `hone_first` sharpens a dull tool at the start
of a spell of work if there is something to do it with. New actions that use a tool should call
`hone_first` in `at_begin` and `use_tool` in `at_step`.

## Building

`building.py`. A `Blueprint` has `stages`, each with its materials, minutes of work and tool. `Build`
works half an hour at a time on a `BuildingSite`, which takes the materials of a stage when it is
begun and keeps the work done, so it can be left and taken up by anyone. To add something to
build, add a blueprint.

- With a `typeclass` the site turns into that object (lean-to, bed, chest).
- Without one it becomes a `Dwelling` (`structures.py`): a `LocalPlace` with no weather, air that is
  drawn `keeps_out` of the way from the outside to 12 C, fires that warm `holds_heat` times as much,
  and half the daylight.

Anything built is a `StandingMixin` (`standing.py`): it stands for `lasts_days` x the `lasts` of its wood,
sags from three quarters of that on, and then falls apart, leaving what was inside out in the open.
`repair` starts its time afresh.
