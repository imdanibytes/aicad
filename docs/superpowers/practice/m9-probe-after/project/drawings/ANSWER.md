# Tapped holes on the left gantry upright (`router.left`, drawing router-P18)

The upright is a 342.5 x 160 x 15 mm 6061 plate. Shop frame (as on drawing P18 and in `holes/P18-left.csv`):
X along its height (0 = the bottom edge that stands on the base), Y across its 160 mm width, Z through its 15 mm
thickness. **+Z (setup 1) is the inner face** (toward the machine, x = -235 in the model); **-Z (setup 2) is the
outer face** (x = -250, where the four Ø5.5 counterbored bed screws go in).

Eight of its twelve holes are tapped:

| holes | feature | count | thread | depth | from face | positions X, Y (mm) | screw going in |
|---|---|---|---|---|---|---|---|
| B1, B2 | `xsw_taps` (X limit-switch block) | 2 | M4x0.7, tap drill Ø3.3 | through | +Z (inner) | (112, 124), (124, 124) | F10 ISO 4762 M4x40 |
| C1, C2 | `bracket_taps_a` (front foot bracket) | 2 | M5x0.8, tap drill Ø4.2 | through | -Z (outer) | (24, 123), (24, 147) | F12 ISO 4762 M5x16 |
| D1, D2 | `bracket_taps_b` (rear foot bracket) | 2 | M5x0.8, tap drill Ø4.2 | through | -Z (outer) | (24, 13), (24, 37) | F12 ISO 4762 M5x16 |
| E1 | cable clip `drop` mount (HT_MB4A) | 1 | M3x0.5, tap drill Ø2.5 | thread 6, drill 6 (blind) | +Z (inner) | (285, 55) | F06 M3, length to suit |
| F1 | cable clip `zv` mount (HT_MB4A) | 1 | M3x0.5, tap drill Ø2.5 | thread 6, drill 6 (blind) | +Z (inner) | (100, 55) | F06 M3, length to suit |

So: **4x M5x0.8 through** (outer face, the two foot brackets), **2x M4x0.7 through** (inner face, the X switch
block) and **2x M3x0.5, 6 deep blind** (inner face, two cable-clip mounts). The other four holes (A1-A4) are
Ø5.5 through, counterbored Ø10 x 5.2 from the outer face, not tapped.

Positions are to ISO 2768-m (the title block's general tolerance).

## Caution for the shop: the two M3 blind taps

E1 and F1 have the drill depth equal to the thread depth (thread 6, drill 6). A tap cannot cut full thread to
the bottom of its drill; the rest of this project drills 0.5·D past every blind thread (e.g. M3 x 8 drilled 9.5).
Either drill them about 7.5 deep (15 mm plate: 7.5 mm wall left) or accept about 5 mm of full thread. This comes
from the clip mounts, which the model generates from the clip spec, not from the part's own `tap()` helper; I did
not change it.

## How I found them

1. `aicad inspect parts/router.py left left.bed_screws left.xsw_taps left.bracket_taps_a left.bracket_taps_b`:
   lists the upright's own four `Holes` features and their points, but not the thread (it shows roles and faces,
   not the hole spec) and **not the two clip-mount M3 taps at all**, since those belong to the clips. Reading
   `lib/router_parts.py` (class `Upright`) gave `hole.tapped(M4)` / `hole.tapped(M5)` `.through(...)`.
   Its docstring says "four M5 taps"; it misses the two M4 and two M3.
2. `aicad drawing parts/router.py --part left` (drawing P18): every hole is called out on the sheet
   (`2x M4x0.7 THRU, tap drill Ø3.3 THRU`, `2x M5x0.8 THRU ... from -Z (far side)`, `M3x0.5 ↓6, tap drill Ø2.5 ↓6`)
   with ordinates from the shop origin. This is where the M3 clip taps first appeared.
3. `aicad export parts/router.py --format fab` (into `scratch/fabout/`): `holes/P18-left.csv`, the hole table
   above, with face, setup, exact positions, depth and the screw's BOM id. Copied to `drawings/holes/`.
