### Added

- A milled or turned part larger than the machine takes is warned of: `cnc-size` and `turn-size` (#318). The sizes are the shop's own, `[cnc] travel` and `[turn] swing` and `length` in `project.toml`, or by default the largest part Hubs takes: 2000 x 1500 x 200mm or 1500 x 800 x 500mm in a soft metal, plastic or wood, 1200 x 800 x 500mm in a hard metal, Ø431 x 990mm on a lathe. Of a cast or welded part machined afterwards, the milled faces are measured, and the whole part where it turns.
