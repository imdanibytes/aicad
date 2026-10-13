<!-- Saved by the controller from the probe agent's returned text: the harness refused the agent's own write. -->
# Router probe (a): report

Build: `uv run aicad build parts/router.py --root . --timeout 900` gives `ok — 340 checks passed` (no warnings, about 3 minutes cold on a shared machine). `parts/router_stiffness.py` is a separate probe of `holds()`. It fails one of its three checks on purpose and is kept as evidence (see stuck point 3).

Rough tool-call counts: about 57 in total. About 40 ran aicad: about 15 were discovery (help, skills, catalog, the example) and about 25 were build, measure, render or export (13 full-machine builds).

## 1. What I built

A desktop CNC router with a moving gantry over a fixed spoilboard. It has 300 x 300mm of X/Y travel and 80mm of Z. The machine is 788 x 680 x 462mm and weighs 47.5kg on six rated Sorbothane feet.

Learning path: `aicad help`, then `aicad skill building-mechanisms` and `aicad help cutting/screws/structure/fdm`. The skill points to `examples/router`, which is a moving-table router. I copied its ball-screw stage (`lib/stage.py`) into the project and adapted it with an `own_slide` switch. I also reused its Z-plate, clamp-cap, X-plate and controller-tray classes. Everything else is this design's own: the dual-drive Y, the extrusion frame, the gantry uprights and brackets, the fixed spoilboard, the Y drag chain and its mount and tray, and the feet.

### Choices, each with its why

- **Spindle: the 52mm 500W DC spindle** (`DC52_500W`, ERM11 nut; catalog: 1.4kg, 3000 to 12000rpm, 190W at the cutter). I chose it over a trim router (65mm, about 1.8kg, 10000rpm minimum):
  - Its 3000rpm floor lets a 1/8in cutter take a real chip in aluminium. A trim router's minimum speed rubs small tools in aluminium.
  - ER11 collets in 1/8in and 6mm are cheap and accurate.
  - It is lighter on Z.
  - Its 48V supply is shared with the motor drivers.

  Its 190W caps the cut at 95N (`cutting_force(..., spindle=, rpm=)`), well over the design point.
- **Cutter: Carbide 3D #102**, 1/8in two-flute, 38.1mm long (catalog `c3d_102`), 20.1mm out of the nut (measured).
- **Kinematics: a moving gantry.** The work and an aluminium vice never ride an axis. The spoilboard bolts straight to the frame, and Y's load does not change with the job. The price is two Y screws and two motors, and 23.1kg of gantry on Y. The other option was a moving table (aicad's example). It needs one Y screw, but it carries the work and nearly doubles the depth.
- **Guides: MGN12 rails with MGN12H carriages**, four per axis. MGN15 is stiffer but needs larger beds. Supported rods sag and rack. aicad has no tip-deflection check that could say whether MGN12 is the weak link (stuck point 3).
- **Drives: SFU1204 ball screws on BK10/BF10 on every axis**, Misumi 25mm slit couplers (2N·m). Belts stretch under an aluminium cut, and a lead screw has more backlash and wears.
- **Motors: NEMA 23** (StepperOnline 23HS22-2804S, 1.2N·m) on 48V. A NEMA 17 cannot lift and accelerate Z's 3.5kg against 30N.
- **Frame:**
  - Four Misumi HFS5-4040 cross members, 700mm long (catalog), with the two machined 6061 Y beds bolted on top through T-nuts. Each bed is 53mm deep and is the stage's bed, lengthened to the front.
  - 4040 has two top slots on a 40mm face, which gives T-nut positions beside the ball screw. Laid flat, a 2080 has 1/14 the vertical stiffness (Iy 25600 against Ix 360000 mm⁴).
  - Feet: six 25 x 40 x 40 6061 blocks on the end taps of the front, middle-rear and rear members, with Sorbothane hemispheres stuck under them.
- **Z held unpowered by a 35N gas strut** (bought, not modelled). drives says the band that holds it is 32.2 to 37N.

The cut: `cutting_force("hardwood", EndMill("C3D_102"), fz=0.04, ap=3, ae=3.175)` gives 20.9N ±40%. MDF at fz 0.05, ap 4 gives 11.6N. A 6061 slot at fz 0.02, ap 0.5 gives 6.6N. The design point is 30N: the top of the hardwood spread and aicad's 25 to 30N wood-roughing point. Every axis is driven against it.

### The pieces

**Machined 6061 (send-out):**
- Two Y beds with their motor plates.
- Two gantry plates (Y), with bracket taps and the chain mount's side taps.
- The X beam (X's bed).
- X's motor plate, which is also the right upright and runs down to the right Y plate.
- The left upright.
- Four foot brackets: one inside and one outside each upright.
- The X plate.
- The Z bed and Z motor plate.
- The Z plate, with its spindle cradle moved 22mm down the plate.
- Two clamp caps.
- Six foot blocks.
- The Y chain's tray: a 60 x 8 flat bar.

**MDF:** the spoilboard, 360 x 360 x 25. It has a 6 x 6 grid of M6 knife-thread inserts at 50mm pitch for clamps, and is held by six M5 into T-nuts.

**Printed PETG:**
- The controller tray, with M3 heat-set inserts for the 100 x 75 board, on T-nuts in the rear member.
- The Y chain's mount on the left gantry plate.

**Bought:**
- 3 + 1 SFU1204 ball screws with nuts, BK10s and BF10s.
- 4 slit couplers and 4 23HS22-2804S motors.
- 8 MGN12 rails and 16 MGN12H carriages.
- The DC52 spindle and the #102 cutter.
- Two igus 08.20.038 drag chains.
- Four 700mm HFS5-4040 members and 42 HNTT5 T-nuts.
- Six Sorbothane 150_70 feet, a 35N gas strut, and a 100 x 75 controller (MKS DLC32 hole pattern, assumed).

### Layout

The members' top is at z = 0, and the spindle sits on x = 0 and, mid-travel, y = 0.

- The Y beds' axes are at x = ±255, with their rails at z 53.
- The gantry plates' tops are at z 78. The uprights stand there at y 100 to 260 behind the spindle.
- The X beam runs between the uprights, with its rails' plane at y 134 and its centre at z 204.1.
- The spoilboard's top is at z 25.

Measured with `aicad measure`:
- The tip is at z 24 at Z's low end (1mm into the board) and at z 104 at Z's top (79mm over the board).
- Z's bed bottoms at z 84.1, so work up to about 59mm thick passes under the head.

### What aicad checks pass (340)

**1. Each axis over its full travel.** `mech.turns(self, [x, y, z], allow=[(cutter, spoilboard, 2mm)])` passes:
- Each pair is swept along each slide, with both drag chains re-solved at every step.
- The closest approach is X's plate to its bed at 2mm.
- The tip goes 1mm into the board at Z's low end, and is 79mm over it at the top.

**2. The tip reaches the whole working area.** `mech.covers(cutter.tip, 300 x 300 at z 25, by=[x, y, z])` passes with 0mm to spare on every side. See stuck point 2: this check also "passed" when the tip could not reach the board at all.

**Motor torque (`mech.drives`, 48V, force=30N):**

| Axis | Needed | Available | Margin | Moving mass |
|---|---|---|---|---|
| X | 161mN·m at 1500rpm | 169mN·m | x1.1 | 10.3kg |
| Y, each motor | 157mN·m at 800mm/s² | 169mN·m | x1.1 | all 23.1kg (stuck point 1) |
| Z | 93.4mN·m at 300rpm | 894mN·m | x9.6 | 3.5kg |

The other drives results:
- **Speed:** critical speeds of 10,499rpm and above; the DN limit is 4,082rpm against 1500rpm.
- **Thrust:** a stalled motor puts 1.72kN into a 3.1kN BK10 (x1.8), and 1.2N·m against a 2N·m coupler (x1.7).
- **Holding:** Z is held by the strut.

**Screws:** `screw_fits` and `reach` pass on every screw. That covers the rails, carriages, nuts, BK10 and BF10, the motors, the couplers' clamp screws, the bed-to-frame T-nuts, the spoilboard, the uprights, the brackets, the foot blocks, the chain tray and mount, the controller tray and the board. The inner brackets' down screws need a ball-end key under the beam (reach named this fix).

**Other checks:**
- The NEMA 23 card is followed on each motor plate.
- `feet_ok`: 47.5kg, 6.69 to 9.06kg per foot, within 6.35 to 13.6kg.
- The spoilboard inserts' wall is checked.

### What I could and could not check about whether it is up to the job

- **Motor torque, including Z lifting the spindle: checked** (above). Y is checked conservatively, because each motor is charged with the whole gantry.
- **Drive stiffness and backlash: not checked.** drives only reports up to 0.05mm of nut play and ±0.05mm per 300mm of lead error (C7). There is no axial stiffness for the screw, nut, BK10 or coupler, and no lost motion under 30N.
- **Tip deflection under the cut: not checked.** I assumed 30N, from `cutting_force` and aicad's design points. `holds(x.bed, loads=Load(cutter.tip, 30N))` passes with "no load reaches the path: nothing to hold". A holds on the uprights and beam passes and moves its loads only 0.001 to 0.004mm. That is the frame beams alone: the carriages, rails, ball nut, spindle bearings, collet and cutter are not in the model.
- **Frame stiffness: partly checked.** The gantry portal (left upright, beam, X motor plate) holds with 30N at the tip. `holds(member1, member2, loads="weight")` failed with "the path is not connected", because the members join only through the beds and T-nuts. I did not chase the whole frame path.
- **Spindle mount grip: not checked.** screw_fits rates the caps' M5 for engagement only. There is no check of the clamp's friction (screw preload x μ) against the cutting force and the spindle's torque.

## 2. Stuck points

1. **A two-motor (gantry) axis.**
   - Wanted: one Y motion driven by two screws and two motors, with each motor charged half the gantry and the two screws checked as synchronised.
   - What happened:
     - aicad refused a machine-level `mech.Slide` over a part inside a sub-assembly ("the Slide is made inside router.yl, not one it exports"). So I had to pull the Y plates, carriages and nuts out of the Y-side stage class and place them at machine level (a `own_slide=False` hack in the copied stage).
     - `drives` then charges each motor with all 23.1kg. At 1000mm/s² each motor was short (183 needed against 169 mN·m), so I dropped Y's acceleration to 800mm/s².
     - Nothing models racking or the screws drifting out of step.
   - Would help: `drives(..., share=2)` or `mech.Slide(..., drives=[pair_l, pair_r])` that splits the mass and checks that both are present; and a Slide able to move parts from two sibling sub-assemblies.

2. **`mech.covers` passed when the tip never reached the board.**
   - Wanted: covers to fail when the tip cannot reach the area's plane.
   - What happened:
     - My first beam height was wrong by 50mm (I got a cutter-length correction's sign wrong).
     - covers, with `by=[x, y, z]`, still said `pass`. Its own message said "the tip stays 49.8mm to 130mm above its plane over these slides, never reaching it", and reported Z as "no travel across the area".
     - turns also passed, because nothing touched.
     - I found the error only by `aicad measure x.cutter.tip -o z_pos=-40mm`.
   - Would help: covers failing (not passing with a note) when the tip stays off the plane; and a check that the tip reaches the board at Z's low end (turns' allow= reads it as "may", not "must").

3. **Tip deflection and stiffness chain.**
   - Wanted: how far the tip moves under 30N, from cutter to frame.
   - What happened: holds is a frame of beams. Guides and carriages "stay off the path", and screws and nuts have no axial stiffness. A load at the tip with only the beam on the path "passes" with nothing to hold, and that silent pass is misleading.
   - Would help: a tip-to-ground stiffness chain from catalogue data, made of:
     - the MGN12H's moment stiffness;
     - the SFU1204 nut's and the BK10's axial stiffness;
     - the coupler's torsional stiffness;
     - the DC52's bearings;
     - the cutter as a cantilever (which holds already has, at 0.8D).

4. **Drive stiffness and backlash.**
   - Wanted: lost motion at the tip under 30N reversing.
   - What I got: only the reported nut play and lead error.
   - Would help: the same chain as stuck point 3, along each axis.

5. **Spindle mount grip.**
   - Wanted: the clamp band's friction against the cut.
   - What I got: nothing models a clamp's preload. I recorded it as unchecked.
   - Would help: a `clamp_ok(caps, spindle, screws=, torque=)` check.

6. **T-nuts against hole groups.**
   - Wanted: `screw_fits(M5, 12mm, through=bed.frame_screws, into=self.nuts_l)` for 16 screws into 16 T-nuts.
   - What happened: a part pattern was refused, a T-nut's port was refused (`screws` is a pattern port; the Holes is `thread`), and "16 through holes and 1 into hole" was refused.
   - What I did: a helper that makes one `Holes` per screw (42 Holes features) and one screw_fits each.
   - Would help: screw_fits pairing a hole pattern with a part pattern's holes by position.

7. **A drag chain on a printed, split tray.**
   - Wanted: the Y chain's tray printed in PETG and `fdm.split` in five, which is the brief's "large printed pieces must be split".
   - What happened: `DragChain(tray=)` refused the Split ("a child part like tray=self.beam").
   - What I did: a 60 x 8 6061 bar. That design has no split printed part left.
   - Would help: tray= taking a Split, or a list of parts.

8. **Where the spindle is clamped.**
   - Wanted: to clamp the DC52 higher up its body, for more stickout.
   - What happened: the model's clamp band is fixed at the body's z = 0, with `nose=` as a measured parameter, so a larger nose lengthens the modelled spindle.
   - What I did: moved the cradle 22mm down the Z plate. That also cost me a 25mm spoilboard (from 18mm): at 18mm the X plate's lower edge hit the left gantry plate at X -150, which turns found.
   - Would help: `Spindle(..., clamp_at=)` along a plain cylindrical body.

9. **Spoilboard work-holding hardware.**
   - Wanted: M6 knife-thread or tee-nut inserts for MDF.
   - What happened: the catalogue has heat-set inserts only.
   - What I did: a custom `Insert("M6_WOOD", hole 8mm, 12mm deep, 2mm wall)`, all assumed. aicad's spoilboard also has no wood-strength data.

10. **Drag chain ends.**
    - Wanted: to screw the chain's end links to the mount.
    - What happened: the chain has no mounting holes.
    - What I did: drew the mount against the measured end (ychain.moving at y 220, z 93.65). X's chain moving end is not mounted at all, as in the example.

11. **Mass and CG.**
    - What happened: at 47.5kg with the centre of mass 136mm behind centre, four Newport feet were over (14.7kg), and four Sorbothane feet would be over too. Six feet on members at y -160, 165 and 330 left the front ones under.
    - What I did: moved the front member to y -120.
    - This worked well. feet_ok's message gave the per-foot numbers to iterate on.

## 3. Commands that failed

1. `aicad build parts/router.py`: `unknown-param: YSide: unknown parameter(s) ['mount_xs']`. A tuple class attribute is not a parameter. I used a class constant instead.
2. `aicad build`: `turns slide: router.yl.plate is inside yl, which does not export this motion` (stuck point 1).
3. `aicad build`: `screw_fits into= takes a Holes ..., got <PartPattern router.nuts_l: 16 x TNut>` (stuck point 6).
4. `aicad build`: `import-error: cannot import name 'fdm' from 'aicad'`. `aicad help fdm` shows `fdm.split` without its import. It is `from aicad.kits import fdm`, which I found in `aicad help api`.
5. `aicad build`: `bad-part: DragChain(...) tray is the part its lower run rests on, a child part like tray=self.beam, got Split(...)` (stuck point 7).
6. `aicad build` (default timeout): `kernel-timeout: the kernel did not finish within 120s while running checks() of router.x.z`. Every later build used `--timeout 900`, and a full build took 2.5 to 3 minutes.
7. `aicad build`: `router.nuts_l[0] has no feature, part, or port 'holes' (... ports: slot, screws)`. Then `screw_fits ... got port router.nuts_l[0].screws (a pattern port ...): self.nuts_l[0].thread`.
8. `aicad build`: `16 through holes (router.yl.bed.frame_screws) and 1 into hole (router.nuts_l[0].thread): each screw needs one of each` (x42).
9. `aicad build`: `screw_fits(M5x12) engages only 3.2mm < 5mm; no stock length fits ... M5x16 bottoms out 1.2mm in router.nuts_l[0].thread`. This is a real design catch: a T-nut gives 6mm of thread under a 14mm floor. I fixed it with a 7.2mm counterbore. Similar fixes went on the spoilboard (14.5mm counterbore, M5x16), the tray (M4x6) and the brackets (M5x12).
10. `aicad build`: `reach(brk_li.down) ... blocked by x.bed`. Fixed with `tool=ball_key()`, as its message suggested.
11. `aicad build`: `turns: router.pl and router.x.plate touch or overlap at x.plate -150mm` after I lowered the beam. Fixed with the 25mm spoilboard.
12. `aicad measure ... "n2.screws.axis"` gave `not-measurable: a pattern port (a frame): measure its center or normal`. `"beam.end_a.count"` gave `not-measurable: ... is a feature; measure one of its faces`.
13. `aicad build parts/router_stiffness.py`: `holds(member1, member2)` gave `the path is not connected`. That is expected; it is kept as evidence.

Design check failures I iterated on, not command errors:
- drives Y short at 1000mm/s².
- feet_ok over 12kg with four Newport feet.
- The chain tray's 6mm bar was too thin for a counterbore ("under seat 0.8mm").

## 4. Renders and exports

All paths are under this project, in `out/`.

### Renders

| File | What it shows |
|---|---|
| `out/router-iso.png`, `out/router-front.png`, `out/router-top.png` | Mid-travel |
| `out/extreme/router-iso.png`, `out/extreme/router-front.png` | X -150, Y +150, Z -40: the tip on the board at the corner |

### Machining files (STEP, `aicad export --format step --each`, in `out/machine/`)

| File | Part |
|---|---|
| `router.yl.bed.step`, `router.yr.bed.step` | Y beds, 6061 |
| `router.yl.mplate.step`, `router.yr.mplate.step` | Y motor plates |
| `router.pl.step`, `router.pr.step` | Gantry plates (Y) |
| `router.x.bed.step` | The X beam |
| `router.x.mplate.step` | X motor plate, which is also the right upright |
| `router.left.step` | Left upright |
| `router.brk_lo.step`, `router.brk_li.step`, `router.brk_ro.step`, `router.brk_ri.step` | Foot brackets |
| `router.x.plate.step` | X plate |
| `router.x.z.bed.step`, `router.x.z.mplate.step`, `router.x.z.plate.step` | Z bed, Z motor plate, Z plate with cradle |
| `router.x.z.cap_a.step`, `router.x.z.cap_b.step` | Clamp caps |
| `router.blocks_l.step`, `router.blocks_r.step` | Foot blocks, 3 of each |
| `router.ctray.step` | Y chain tray bar |
| `router.spoil.step` | MDF spoilboard: cut on the machine itself, or by a shop |

### Print files (in `out/print/`)

| File | Part |
|---|---|
| `router.tray.3mf` (and `.step`) | Controller tray, PETG, printed flat with the standoffs up |
| `router.cmount.3mf` (and `.step`) | Y chain mount, PETG, `print_direction` -x |

### Not exported

The four HFS5-4040 cross members are bought in: a cut list of 4 x 700mm with tapped ends. All the other bought parts are skipped by export as "process none".
