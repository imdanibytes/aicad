# The whole router, exploded: note

Picture: `router-exploded.png`. Pose `-o x_pos=150mm -o y_pos=-150mm -o z_pos=-40mm`. Seen from the front left.
One level deep: Y and the gantry (X carrying Z) are pulled off whole, as they go on; Z's inside is
`z-axis-exploded.png`; Y's and X's insides are steps 1-16 and 35-53 of `build-order.md` (text only, no picture).

## What aicad drew or checked
- **The order and each way on**: the fab pack's `build-order.md` (copied here), router section, steps 54-68, every
  step "verified" (screws reached, a straight way on), the Y steps with the table at either end. Sub-assemblies first:
  Y (1-16), Z (17-34), X with Z (35-53), then the machine (54-68). Picture numbers 1-11 are steps 54-68 in order
  (the five feet are all "1"); 12 is the pack's "then fitted last" line.
- **The geometry**: every body is aicad's (`aicad render`, `scratch/routerexplode.py`); the labels sit on each part's
  `--highlight` pixels.
- **The tipping gantry** (below): `aicad measure parts/router.py "mass(x)" "bbox(x.mplate)"` at the pose: 20178g, centre
  of mass at (114.7, 113.4, 268.9)mm; the right upright spans x 229.7 to 244.7.

## What I did by hand
- **The explosion**: `scratch/routerexplode.py` copies `Router.build()` with each direct child moved by a distance I
  chose, against its "along" in build-order.md; the cables are left out (aicad routes them for the assembled pose
  only) and the clips stay with the part they are screwed to. No check that the moves follow the directions.
- **The numbers, the list and the warnings**: `scratch/annotate.py`, words mine.
- **The tipping call**: aicad gave the mass and the centre; comparing it with the upright's footprint is mine.

## Read before building
- **Steps 61-64 (picture 4-7): prop the gantry.** It goes on with no screw, standing on its right upright alone, its
  centre of mass 115mm inboard of that upright: it falls over toward the left. Hold the beam's left end up (its underside
  is 212.5mm over the base: `aicad measure "bbox(x.bed)"`) until the left upright (7) and its brackets (8, 9) are screwed down. build-order.md
  only says "Not checked: what remains held up".
- The feet go on first and the base is lowered onto their studs: in practice screw the studs into the base's M6 taps
  with the base on its edge.
- In the X section, step 43 fits the whole Z axis to X's plate before X's own ball screw, nut and supports (steps 47-51)
  and before X's motor plate (the right upright, step 44).
- The ball nut "comes with" each screw (BOM) but each section fits it as its own step after the screw (steps 15, 27,
  50): fit the screw with its nut on.
- Not modelled, so not in any step: the 35N gas strut on Z, the drag chain's two mounting brackets and the three 48V
  stepper drivers (BOM `buy` lines). The clips' 8 M3 screws are "length to suit" (GAPS.md).
