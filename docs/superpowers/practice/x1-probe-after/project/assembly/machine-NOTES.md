# Whole machine: exploded view

Pose: `-o x_pos=150mm -o y_pos=-150mm -o z_pos=-40mm`. Pictures:
- `machine-explode-top-level.png`: the machine's own steps only, each axis moving whole (`--explode-depth 1`,
  `--explode 1.5`). Start here.
- `machine-explode.png`: every level pulled apart, Y numbered 7.N, X 8.N, Z 8.9.N (the Z picture's N).

## Order (the top level; each axis is built on the bench first, see build-order-from-fab.md)

| picture | pack | part | way on | fastened with |
|---------|------|------|--------|---------------|
| (none) | 54–58 | feet[0..4] (5 feet) | set down | the pack says "no screw holds it"; each foot's own M6 stud (F15, comes with B01) screws into the base. At the bench: base upside down, screw the feet in, turn it over |
| 6 | 59 | base, with the cable clips on it (`foot`, `x_cable_c1`, `x_corner`, `x_drop`, `x_left`, `y_back`) | down onto the feet | none listed; clip screws: length to suit (GAPS) |
| 7 | 60 | Y axis (built: pack 1–16) | down | 8 x M5x16 (F10) into the base; four with the table at -150mm, four at +150mm |
| 8 | 61 | X axis with Z on it and its right upright (built: pack 17–53) | down | **none**: it stands free until steps 9–10 |
| 9, 10 | 62, 63 | brackets_r[0], [1] (right foot brackets) | down | 2 x M5x16 across (F10) + 2 x M5x12 down (F09) each |
| 11 | 64 | left upright, with its cable clip `drop` | along +x onto X's beam end | 4 x M5x20 (F11) |
| 12, 13 | 65, 66 | brackets_l[0], [1] | down | as 9, 10 |
| 14 | 67 | electronics tray | down | 4 x M4x10 (F06); heat-set inserts in the tray first |
| 15 | 68 | controller board | down | 4 x M3x8 (F02) into the inserts |
| — | — | cables and leads (sp, x, y, z cables and leads) | last | not drawn, not ordered |

## What aicad drew or checked

- Drew both pictures with `aicad render parts/router.py --explode [1.5] [--explode-depth 1] --steps
  --views from+x-y+z --size 1600x1200 ...`, from the four verified build orders (root, Y, X, Z).
- `aicad export ... --format fab` verified all 68 steps and wrote `build-order.md` (copied here), with each step's
  screws, key and position, and the three step notes.

## What I did by hand

- Picked the view and the two depths; wrote the table above by joining the render legend's numbers (6, 7.3, 8.9.4)
  with the pack's (1–68): the two never agree and neither says how to map them.
- Added steps 54–58 (the five feet): the render neither draws them apart nor lists them; its legend starts at 6.
- Flagged what the render reports itself: it draws X's ball screw through the left upright and X's BK10 through
  X's plate (`overlaps in the exploded view`), and hides all seven cables.
