# Mould tooling (plan rev 2, item 8): findings

The test object is `examples/junction_box`, an ABS junction box base with:
- a two-plate mould with a stepped parting surface;
- a slide for the cable entry;
- a lifter for the lid's catch;
- ribs (`Rib`);
- screw bosses cored from both ends.

The fab pack cuts its mould: the two halves, the slide, the lifter and the parting surface, with the pieces and the part
filling the block (1247.3 of 1247.3 cm3).

## What it closes

| finding | source | what now answers it |
|---|---|---|
| vise 4 | no cores, no parting surface | `Parting.plane` / `Parting.stepped`; `cored()` already; core pins read for every moulded bore |
| tire 7 | no mould output | `mould/` in the fab pack: segments, side plates, the core's share, `mould.md` |
| mouse 6 | no parting surface, side actions, lifters, shrinkage, sink; core-pin holes left out of the draft lint | `Mould.two_plate(parting=)`, `self.slide`, `self.lifter`, `[mould] shrinkage`, `mould-sink`, `mould-core-pin` |
| drill 5, 6 | no parting surface, slide or lifter model, sink lint, ribs | as above, and `Rib` with `mould-rib` |

## What the new lints found on the earlier examples

The new lints found these, and they stay visible because they are true of the models:

- **Drill.**
  - The bosses are solid below their pilots: 10mm across on a 2mm wall, so they sink the face opposite (`mould-sink`, 5 x the wall).
  - The pilots' pins are 12mm deep, 5 x their 2.4mm, and straight.
  - The clearance holes' pins are straight (`mould-core-pin`).
  - The test, the docstring and this note record them.
- **Mouse.**
  - The two posts over the switches are solid, 4.7mm across at their roots on the 1.8mm wall, so they sink the buttons (`mould-sink`, 2.6 x the wall).
  - The wheel's axle hole is a straight `Holes` pin (`mould-core-pin`).
  - The test and the docstring record both.
- **Tire.** Its findings are unchanged. A segmented tire's bores are not read as pins: only a two-plate mould's are.

## Tuning the lints against false findings

- **Raised lettering.** The drill's "AICAD" letters at first read as ribs: 78 places, up to 42mm "thick". The strokes of a raised letter meet in concave corners as short as the letters are proud. The sink lint now reads only corners at least the wall's thickness long, and features standing at least half the wall. It reads no bumps and no letters.
- **Rib ends.** A rib's end read as a rib 30mm thick. The thickness is now the least chord across the stand, not the chord along it.
- **Convex rounds.** A convex round between a moulded face and its neighbour read as a corner. Blends whose midpoint lies inside the material are now skipped.
- **Shading rays.** The rays start 1mm off the face. A face's own exit is skipped only when the face leans back by less than 30deg. This was tuned on fixtures, which keep a box's open inside clean and read a block's back draft above a high parting plane.

## Cost

- The junction box builds in about 10s and its fab pack in about 34s on the 4-CPU cloud box. The mould pieces' booleans take most of that.
- The router has no moulded part, so its build is unchanged.

## Stuck points

- **A stray solid in the multi-tool cut.** Cutting the half drawn along the pull with the part, the shadow prisms and a slide piece left a stray solid about the part's volume. The slide piece had been made by cutting the part out of the slide's prism, so its faces were coincident with the part's.
  - The fix: the slide's raw prism (block-trimmed) is the cutting tool, and the faces the slide forms are left out of the shadow.
  - A synthetic pure-OCP repro (a box shell, a coned entry, its prism, the shadow) did not reproduce it, so there is no OCCT entry. The 410-419 block is unused.
- **Two lifter actions under one name** overwrote each other's piece. Actions are now grouped by kind and name.
