# Z axis (router.x.z), exploded: note

Picture: `z-axis-exploded.png`. Pose `-o x_pos=150mm -o y_pos=-150mm -o z_pos=-40mm` (Z's plate at its low end, where
every Z step is verified). Seen from the front left, motor end up, as Z stands on the machine.

## What aicad drew or checked
- **The order and each part's way on**: `aicad export parts/router.py --format fab` at the pose (6m47s), its
  `build-order.md` steps 17-34 (copied here as `build-order.md`), every step "verified": its screws reached with the
  key named, a straight way on, at the plate position named. The numbers 1-18 in the picture are those steps in order.
  Also run alone: `aicad build scratch/zplain.py --only build_order` (13s), the same 18 steps, the four carriages in
  another order.
- **The geometry**: every part is aicad's own body, rendered by `aicad render` (`scratch/zexplode.py`).
- **Where each number goes**: one `aicad render --highlight z.<part>` per part (the part drawn red); the label sits on
  the red pixels.

## What I did by hand
- **The explosion.** aicad has no exploded view. `scratch/zexplode.py` copies `Stage.build()` and pulls each child back
  from its seat by a distance I chose, against the "along" build-order.md gives it (in Z's own axes: +x up the travel
  toward the motor, +z out of the bed toward the plate). Children placed by `joint()` get the difference from their
  parent as a joint offset. Nothing checks that the offsets match the build order's directions: I matched them by
  reading the text.
- **The numbers and the list.** `scratch/annotate.py` (PIL) diffs each highlight render against the plain render and
  draws the callouts and the legend. The words in the legend are mine, from build-order.md and bom.md.

## Read before building
- Steps 10-11: build-order.md fits the screw, then the nut "along +x" onto it, but the BOM says the nut **comes with**
  the screw (B05 under "Comes with"). Run a ball nut off its screw and its balls fall out: fit the screw with the nut
  already on it, then bolt the nut's flange to the boss.
- The 35N gas strut that holds Z up unpowered (BOM `buy`) is not modelled: no step, no mount, no picture. Unpowered,
  Z's 3.55kg falls.
- Step 12: the BF10's two screws are driven with the plate moved to the middle (0mm), not at -40.
- Step 18: turn the motor 180deg on its square of screws first, so its lead points to its junction.
