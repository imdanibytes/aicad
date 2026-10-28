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

Built on the flex kit's solver (`structure/flexure.py`), its checks (`kernel/flexures.py`) and `flex_rules.py`.

- **A rotary drive: `m.crank(body, centre=, pin=, slot=(dx, dy) | None, turn=(lo, hi), torque=)`.** A crank (a servo's
  horn) turns about `centre` on the ground, counter-clockwise about the part's z, within 90deg of rest. Its pin rides
  in a slot of the body (a Scotch yoke) or is pinned to it (`slot=None`). The pose is an `Angle`; the solve gives the
  torque the crank must give, the energy's slope along the turn (tested), which `flex drive` checks against `torque=`.
  The pose keyword is now `flex.make(self, m, pose=)`; `travel=` stays as the same keyword.
- **A force-controlled drive: `m.drive(body, at=, along=, load=(lo, hi))`.** A cylinder, solenoid or spring gives a
  force; the travel is the result, which `flex drive` reports. The pose is a `Force`, and since it depends on the
  modulus, `make` solves it at the part's material.
- **Hard stops: `m.stop(name, body, at=, along=, gap=, against=None)`**, solved as contact by an active set inside the
  Newton solve (inactive while open; an active constraint whose force pushes, once closed). The clearance check lets
  a closed stop's two pieces touch, and fails them if they stand apart when it closes.
- **A guide: `m.guide(body, at=, along=)`**, a ground pin in a slot that turns with the body, frictionless, its side
  force reported. Two guides on one body must be spaced along their slots to hold its turn (two at one point are
  singular).
- **Tapered leaves: `m.leaf(..., t=(t_ends, t_middle))`**, linear from each end to the middle. Each element is solved
  at its compliance-equivalent section and its stress read at each node's own; print and buckling use the thinnest
  section (assumed, conservative).
- **Notch hinges: `m.notch(name, a, b, at=, along=, t=, r=, shape="circular" | "elliptical")`**, `r=(along, across)`
  for an ellipse. Solved as a leaf of varying section along the notch's profile: its stiffness matches Paros and
  Weisbord's exact form within 0.5% (checked against the integral it comes from) and the thin-hinge form within 7% for
  t/r up to 0.5. Its stress is times `flex_rules.kt_notch`: Kt = 0.325 + (2.7t + 5.4R)/(t + 8R) (the SNU
  flexure-design notes; within 2.5% of (1 + t/2R)^(9/20)), for an ellipse at its curvature radius at the neck, a²/b
  (an assumption from Chen, Wang and Liu 2014's abstract). Drawn with true arcs at rest, offset splines when bent.
- **Probes:** `flex.probes` adds `crank torque`, `drive travel`, `<stop> force` and `<body> guide force`.
- **Solver fixes found on the way:** the step march could stop about 1e-12 short of its target unconverged (forces up
  to 1e-4 off); the stall search now brackets from the contact on the signed effort (the old secant drove the 30mm grip
  onto a buckled branch at 47 MPa); each solve runs BLAS on one thread (threaded, a 105-square solve was 400 times
  slower on the shared box).

### The gripper

The servo's horn is now `m.crank` (±14deg, a torque limit of half the stall, 0.0885 N·m). Two pins pressed into a
widened bracket plate guide the shuttle (unguided, the 30mm grip found no equilibrium), and the guide slots' ends are
stops 3mm out, 0.58mm past the servo's range. All 20 checks pass at rest, open and closed: stress 8.07 against 18.8
MPa; fatigue 7.27 against 7.39 MPa (tight: one guide pin's sideways drift had made it fail at 7.46); buckling 4.54 N
against half of 10.7 N; clearance 3.06mm; the drive at most 0.0307 N·m. Jaws 19.2 / 28 / 36.1mm; the 20mm object
gripped at 1.64 N a jaw and the 30mm at 2.76 N, the crank stalling on both; the guides' side force 0.57 N, both stops
open. The cold build is 27.8s (29s before).

## Write-up

`docs/superpowers/research/2026-10-28-spatial-linkages-and-out-of-plane-flexures.md`: what spatial linkages and
out-of-plane flexures would take (not built).

## Outcome

Done 2026-10-28 (branch `claude/project-thread-5m2bd3`, pushed straight to master). Every ask of the brief is built
but the spatial ones, which are written up. The chair's findings 1-4 and the gripper's 3, 5, 6 and 7 are closed. No
OpenCascade issues came up (430-439 unused).

Tests: `tests/mech/test_synthesis.py`, `test_holding.py`, `test_fuzz_synthesis.py`, `test_fuzz_holding.py`,
`tests/test_chair.py` (the strut synthesised, both ends held, the fold under 180mm), and the flex kit's in
`tests/structure/test_flexure.py`, `test_flex_rules.py`, `test_fuzz_flexure.py`, `tests/kernel/test_flexures.py` and
`tests/test_gripper.py`.

Carry-overs:
- spatial linkages and out-of-plane flexures (the write-up's plan: the spatial linkage first, its test object the
  X-frame quad chair);
- a latch's detent force (what it takes to open by hand), and the fold clip's spring as a part that bends;
- synthesis past three positions (four and five by Burmester's curves), path generation, and six-bars;
- friction in the flex kit (jaws, slots, stops), the stops' own compliance, and shear in short notches;
- the elliptical notch's Kt from the full Chen, Wang and Liu paper rather than its abstract; fatigue data past one
  PETG paper.
