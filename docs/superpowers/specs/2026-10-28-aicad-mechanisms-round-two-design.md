# Mechanisms, round two (2026-10-28)

Plan rev 2, item 7 (Daniel, 2026-10-28: "all of it"): design linkages and flexures in the model, not only check
them. Sources: the folding chair's findings 1-4 and the flexure gripper's 3-7
(`docs/superpowers/practice/2026-10-28-chair-linkage-findings.md`, `...-gripper-flexure-findings.md`). It builds on
simulation mode (`aicad sim`, b52aae6), whose probes the flex kit's new drives and stops feed.

## Linkages (`aicad.kits.mech`)

- **Synthesis: `mech.Linkage.synthesise`** (`kits/mech/synthesis.py`, pure numpy).
  - Four-bars through two or three precision positions.
  - **Function generation** (`turns=`, `input=`, `output=`): two links already pinned to the ground and their turns
    together at each position. **Motion generation** (`poses=`, `pins=`, `centres=`): a coupler's poses.
  - **Burmester's construction.** A moving pin's places, seen from the link it turns on, lie on a circle. With two
    positions its centre is on their perpendicular bisector, anywhere in a region (a box, or a line of places
    `mech.Along(p, q)`). With three it is their circumcentre.
  - **The search.** Pins are searched on a grid over their regions, then twice more on a grid a third as fine around
    the best. Every candidate is run through its whole motion, coarsely first; the best 400 are run again at 120
    samples.
  - **Drops:** a candidate that will not reach (a link too short, or a toggle); one that reaches a position only on
    the other branch; one whose input runs the wrong way through the positions; one that comes too close to an
    `mech.Avoid(link, p, q, clear, of=)` (a segment on any link, kept clear of the pins or the coupler bar).
  - **Ranking:** by the least transmission angle over the motion, then by clearance. `least=` refuses a poor best.
  - **What it returns.** Each `FourBar` gives its pins, lengths, Grashof class, transmission angle and where it is
    least, and its clearance. `Synthesis.text()` gives the ranking and the drop counts. Nothing found is
    `bad-linkage`, naming the counts.
- **Catches: `mech.Catch(name, a, pa, b, at=, normal=None, parts=, gap=0.5mm, engage=3deg)`**, given as
  `Linkage(catches=[...])`. A catch holds the linkage at a drive angle: a stop with `normal=` (it holds one way), else
  a latch (a snap clip or detent, which holds both ways by its shape). `turns` leaves its parts to `mech.holds`,
  which yields:
  - **seats:** each pair stands closer than `gap` at `at` and does not touch (a one-step `RigidSweep` with
    `engaged=`);
  - **clear:** the pairs swept, continuous, over the range but `engage` either side of `at`. This closes the chair's
    `rides` gap: a pad that hit a leg partway through the fold went unseen;
  - **holds:** a stop sits at an end of the range, and turning into the range opens it along its normal. A latch is
    said to hold both ways, its detent force not modelled.

  `rides=` stays for pairs that touch over the whole range.
- **`mech.folds(self, lk, at=, thickness=, length=, width=)`** (`Folds`, measured by `kernel/linkage_checks.py`).
  Every body is meshed (a copy), its link moved to the pose, and seen in the linkage's plane. The thickness is the
  outline's least width (the convex hull, by rotating calipers), the length the extent square to it, and the width
  the extent along the normal. The built pose's size is reported beside it.
- **`mech.transmission(lk, pin, between=(p, q), least=40deg)`**: the least transmission angle at a pin over the
  range, against a floor.
- **`linkage_sweep`** (`kits/mech/checks.py`): `turns`' linkage sweep over any stretch of the range and any pairs,
  its rate bound scaled to the stretch. `holds` uses it.

### The chair

- **The strut's pins.** `examples/chair` synthesises them at import (`STRUT`, 0.1s): `d` on the seat rail's axis,
  `c` on a line 30mm off the rear legs' axis, `d` kept 50mm off the back and 30mm off both legs over the fold. The
  seat now folds exactly along the back (98.8deg; the hand script's pins gave 97.8). The least transmission angle is
  34.6deg, against the hand script's 30.5.
- **The open stop.** The open stop's pads are a `Catch`, so they are now swept from 3deg to the fold's end.
- **The fold clip.** A bought spring-steel tube clip on each front leg (`FoldClip`, its mouth 88% of the tube) holds
  the folded chair. The rear legs snap into it in the last 6deg. It is 1.18mm clear at 80.6deg.
- **Folded size.** `folds` reads 174 thick x 1003 long x 644mm wide, against an intake limit of 180mm (489.9 x 863.3
  x 644.3 as built). The old intake's "about 120mm" was an assumption the model now corrects: the front frame's 28deg
  bend sets the folded thickness.

## Flexures (`aicad.kits.flex`)

See the Outcome: built in parallel, on the flex kit's solver, checks and the gripper.

## Write-up

`docs/superpowers/research/2026-10-28-spatial-linkages-and-out-of-plane-flexures.md`: what spatial linkages and
out-of-plane flexures would take (not built).

## Outcome

(filled at close)
