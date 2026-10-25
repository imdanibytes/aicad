# Tapped holes on the left gantry upright (`router.left`, BOM P18)

The plate is 15 x 160 x 342.5 mm, 6061, cast plate. Its outer face is at model x = -250 and its inner face at x = -235.
In the shop frame (fab/parts/P18-left.step, drawing P18-left.pdf) X runs along the height (model z), Y = 260 - model y,
Z is the thickness. Face -Z (setup 2) is the outer face; face +Z (setup 1) is the inner face, toward the beam.

| feature | count | thread | depth | drilled from | shop X, Y (mm) | model (y, z) (mm) | takes |
|---|---|---|---|---|---|---|---|
| `bracket_taps_a` | 2 | M5x0.8, tap drill 4.2 | through (15) | outer face (-Z / model -x) | (24, 123), (24, 147) | (137, 24), (113, 24) | F12, the M5x16 from a foot bracket (P19) |
| `bracket_taps_b` | 2 | M5x0.8, tap drill 4.2 | through (15) | outer face | (24, 13), (24, 37) | (247, 24), (223, 24) | F12, M5x16 from the other foot bracket |
| `xsw_taps` | 2 | M4x0.7, tap drill 3.3 | through (15) | inner face (+Z / model +x) | (112, 124), (124, 124) | (136, 112), (136, 124) | F10, M4x40 from the X limit switch block (P23) |
| `drop mount` (clip `router.drop`) | 1 | M3x0.5, tap drill 2.5 | thread 6, drill 6 (blind) | inner face | (285, 55) | (205, 285) | F06, M3 for an HT_MB4A cable clip (length to suit: a gap in GAPS.md) |
| `zv mount` (clip `router.zv`) | 1 | M3x0.5, tap drill 2.5 | thread 6, drill 6 (blind) | inner face | (100, 55) | (205, 100) | F06, M3 for an HT_MB4A cable clip |

**Total: 8 tapped holes**: 4 x M5 through, 2 x M4 through, 2 x M3 blind 6 deep.
Not tapped: the 4 `bed_screws` (A1-A4) are M5 clearance, Ø5.5 through with a Ø10 x 5.2 counterbore from the outer face,
into X's bed (P07). The third clip on the inner face (`xl_clip`, an HT_MB3A) is adhesive, so it has no hole.

Note that the part's docstring says "four M5 taps on its outside for the two foot brackets" and is silent on the M4 and
M3 taps, which W3 and W2 added later. The hole table is the complete list.

## How I found them
1. `aicad export parts/router.py --format fab` (about 12 min cold), then read `out/fab/holes/P18-left.csv` (also in
   `holes.md`). That is the only place that lists all 12 holes with their kind, thread, depth and position, including
   the clip mount taps.
2. Cross-checked against the model: `aicad inspect parts/router.py left left.xsw_taps left.bracket_taps_a
   left.bracket_taps_b` gives the features and their points in model y and z (they match the table through the shop
   frame in bom.json: X = z, Y = 260 - y). `aicad measure ... left.xsw_taps.wall.diameter` gives 3.3 (the M4 tap
   drill) and `left.bracket_taps_a/b.wall.diameter` gives 4.2 (the M5 tap drill). Inspect does not print a hole's spec
   (its thread). It also does not list the clips' mount holes under `left`. Those two facts come only from the fab hole
   table (and from `lib/router_parts.py`, where `hole.tapped(M4)` and `hole.tapped(M5)` are written).

**A query for the designer before release:** the two M3 clip taps read "thread 6, drill 6". A blind tap usually needs
its drill about 0.5·D (1.5mm) past the full thread. The model's own rule ("every blind tapped hole is drilled 0.5·D past
its thread", in the router's docstring) does not seem to reach the holes that the clips cut. The base's other blind
taps read, for example, "thread 8, drill 9.5". I left the M3 holes as the model gives them and flag them here. Suggest
a drill depth of 7.5 with a full thread of 6.
