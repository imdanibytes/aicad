# Z axis (router.x.z): exploded view

Pose: `-o x_pos=150mm -o y_pos=-150mm -o z_pos=-40mm`. Pictures: `z-axis-explode.png` (from front-right-above,
every part but carriage 5 numbered) and `z-axis-explode-underside.png` (from front-left-below, all 18 numbered).

## Order the parts go on

Numbers are the picture's. The pack's `build-order.md` numbers the same steps 17 to 34 (picture N = pack N+16);
the whole-machine picture numbers them 8.9.N. Screw ids are `bom.csv`'s (pack in `scratch/fab/fab/`).

| # | part | way on (world axes, picture) | fastened with |
|---|------|------------------------------|---------------|
| 1 | bed (the U-channel; stays put, not numbered in the picture) | — | nothing yet: held by step 43 of X |
| 2, 3 | rails[1], rails[0] (MGN12, 240mm) | onto the bed's face, along +y | 10 x M3x10 each (F03), 2.5mm key |
| 4–7 | carriages[3], [2], [1], [0] (MGN12H) | slid onto the rail ends: 4, 6 from the top, 5, 7 from the bottom | none |
| 8 | plate (the spindle carriage plate) | onto the carriages, along +y | 16 x M3x12 (F04), driven before anything goes on the plate |
| 9 | bk (BK10 fixed support, top) | along +y | 4 x M6x40 (F13), 5mm key |
| 10 | screw (SFU1204, 198mm) | up through the bed into the BK10, from below | none |
| 11 | nut (SFU1204 flange nut) | up the screw, from below | 6 x M4x20 (F08) into the plate's flange taps, ball-end key |
| 12 | bf (BF10 floating support, bottom) | up onto the screw end | 2 x M6x40 (F13); drive them with the plate at mid-travel |
| 13 | coupler | down onto the screw's top journal | its own 2 clamp screws (comes with) |
| 14 | spindle with the cutter in its collet | into the cradle, along +y | none: held by the caps |
| 15, 16 | cap_b, cap_a | over the spindle, along +y | 2 x M5x40 each (F12), 4mm key |
| 17 | mplate (motor plate) | down onto the bed's top end | 4 x M5x20 (F11), 4mm key |
| 18 | motor (NEMA 23) | down onto the mplate, shaft into the coupler | 4 x M4x16 (F07); turn it 180deg on its screw square so its lead points to its junction |

## What aicad drew or checked

- Drew both pictures: `aicad render parts/router.py --part x.z --explode --steps --views from+x-y+z,from-x-y-z
  --size 1400x1050 ...`. Each part is pulled along the way its build step was verified to come off, numbered by
  step, with the legend (way off, travel) printed in the picture.
- Checked the order: `build_order` (declared in the stage, `order=[spindle, cap_b, cap_a, mplate, motor]`) verified
  every step: a straight way on, each step's screws reached with the key named, at plate -40mm (BF10's screws at 0mm).
- The screws per step, the step note on the motor's turn and the BF10 screws' plate position come from the fab
  pack's `build-order.md` (`aicad export parts/router.py --format fab`), not from the render.

## What I did by hand

- Chose the two views (the default iso, front and top hide 5 to 9 of the 18 steps; `scratch/z1/`).
- Wrote this table by joining the render's legend with the pack's `build-order.md` (different numbering), and added
  step 1 (the bed), which the picture neither numbers nor lists.
- Not drawn: the 35N gas strut that holds Z up unpowered (a `buy()` line, not modelled, no step), the screws
  themselves, and Z's cables.
