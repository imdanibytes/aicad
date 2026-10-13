<!-- Saved by the controller from the probe agent's returned text: the harness refused the agent's own write. -->
# Router probe b: report

Build: `uv run aicad build parts/router.py` → `ok — 200 checks passed, 3 warnings` (needs-fea on the carriages,
fixity-decides twice on the cutter's collet). About 75s cold on a quiet machine, 2 to 5 minutes when the machine was
shared (one build hit the default 120s timeout). `parts/toe_clamp.py` builds ok with no lints.

Rough counts: about 68 tool calls in all. About 49 ran aicad: about 18 for discovery (help, skill, catalog, the
public docstrings) and about 31 to build, measure, render and export. The rest were file reads, writes and edits.

## 1. What I built

A desktop CNC router with a **moving table and a fixed gantry**: Y moves the table, X runs along the gantry's beam,
and Z sits on X's plate. Each axis is a ball-screw stage, and one stage class is placed three times. That class is
`lib/stage.py`, copied from aicad's `examples/router` because the building-mechanisms skill sends a router there.
Travel is 300 x 300 x 80mm. The machine measures 622 x 588 x 530mm on its feet and weighs 40.9kg (aicad measure).

What I designed rather than copied, and why:

| Choice | Chosen | Why (and the alternative) |
|---|---|---|
| Kinematics | moving table, fixed gantry | One Y screw and one Y motor, so the gantry cannot rack. The gantry is the stiff part and never moves. It costs footprint. A moving gantry needs two Y screws or a cross shaft. |
| Guides | MGN12H, 4 carriages per axis | These are the stage's rails. MGN15H is stiffer: HIWIN gives Z0 rigidity of 87N/µm for an MGN15H (aicad catalog mgn15). I did not model per-axis rail stiffness, so I could not say whether the cut needs it (see stuck point 6). |
| Drives | SFU1204 on BK10/BF10, Misumi slit couplers | Efficiency 0.91, a 4mm lead and up to 0.05mm of play (THK, via `drives`). Belts stretch under a metal cut. A Tr8 lead screw has an efficiency of about 0.3 to 0.4 and nut backlash. |
| Motors | NEMA 23, StepperOnline 23HS22-2804S at 48V | `drives` passes Y and X by x1.1 at 100mm/s and 1000mm/s² against 25N. The NEMA 17 option is in the catalog, but I did not run `drives` on it (see stuck point 15). |
| Frame | **HFS5-4040 extrusion ladder**: 2 side rails (540) and 2 cross members (486.7), 8 HBLFSN5 corner brackets, every screw into an HNTT5 T-nut | You buy it cut to length, so there is no 585 x 534mm plate to send out (the example machines one), and the bed and uprights can be trimmed on their T-nuts. The beds, plates, uprights and spindle cradle stay as machined 6061 (`cnc`). |
| Spindle | **DC52 500W with ERM11** | The brief's 1/8in cutter needs an ER collet; a trim router's collet takes 1/4in or 8mm and would need a sleeve. Aluminium wants low rpm, and the DC52 runs 3000 to 12000rpm against the Makita's 10000 to 30000. It is 1.4kg against 1.8kg (aicad catalog spindle), and quieter. |
| Cutter | Carbide 3D #102 (1/8in, 2 flutes, 12.7mm flute) | The brief allows 1/8in or 6mm. The catalog has no 6mm cutter, only 1/4in (6.35mm) ones. |
| Cut | 25N design point | `cutting_force("hardwood", #102, fz 0.03, ap 3, ae 3.175)` gives 15.6N ±40%. MDF at ap 4 gives 11.6N. 6061 at ap 0.5, full slot, gives 4.8N (Kienzle, outside its measured chip range). I designed to 25N, the help's wood-roughing point. Each axis is driven against all 25N. |
| Z when unpowered | a 35N gas strut (bought, not modelled) | `drives` holding passes: 32.5 to 37.3N holds the 3.5kg Z. |
| Spoilboard and clamping | 340 x 340 x 12 MDF over the table's 6 x 6 grid of M6 taps (50mm pitch); printed PETG toe clamps (`parts/toe_clamp.py`) placed per job | Clamps go in the M6 grid, outside the toolpath. |
| Cables | igus 08.20.038 drag chain on X, lying on the beam's top | The table carries no cables. |
| Controller | a 100 x 75 board on a printed PETG tray (120 x 110 x 6) on the left rail's outer face, 2 x M4 into HNTT5-4 | Board holes are assumed: the MKS DLC32 pattern, as in the example. |
| Stance | 4 x Sorbothane 1.5in 70-duro hemispheres (PSA) under the rail ends | `feet_ok` gives 6.9 to 13.5kg per foot, inside the 6.35 to 13.6kg window. Stick-on feet suit an extrusion, which has no tapped hole for a stud. |

Changes forced by checks:

- **Cradle lowered 25.4mm.** With the 1/8in cutter, the tip sat 24.4mm above the spoilboard at Z's low end. A #102 sticks out 20mm against a #201's 45.5mm. Lowering the whole gantry to match left only 37mm of work clearance. Lowering the spindle's cradle on the Z plate instead (`CRADLE_DX`) keeps 60mm.
- **Y bed screws.** `screw_fits` found that no stock M5 fits the 14mm floor over a 6mm T-nut. I deepened the counterbore to 7.5mm, and an M5x12 now engages 5.5mm.
- **Foot-bracket and tray screws.** M5x12 and M4x10 bottomed out in the T-nuts; they are now M5x8 and M4x6.
- **Tray.** It first went in turned and hung below the frame, onto the desk. Then the board blocked a key. It is now 110 tall, with its screws along its lower edge.

### What the brief asked to show

1. **Each axis covers its full travel without collisions, reaching the spoilboard and clearing the work.**
   - `mech.turns(self, [x, y, z], allow=[(cutter, spoilboard, 2mm)])` passes. Each slide is swept over its range, X's drag chain is re-solved at every step, and the closest pairs are X's plate to its bed (2mm) and Y's table over its motor (1.8mm).
   - The tip goes from z 89 to 169: 1mm into the spoilboard (top at z 90) at Z's bottom, and 79mm above it at Z's top.
   - **Clearing the work is measured, not checked.** The lowest fixed parts are X's plate (z 150) and Z's bed (z 152.5), so work up to **60mm** thick passes under the gantry. aicad has no check for this (stuck point 2).
2. **The tip reaches the whole working area.** `mech.covers(cutter.tip, 300 x 300 at z 90, by=[x, y, z])` passes with 0mm to spare on each side. But see stuck point 1: the same check also passed when the tip was 24.4mm short of the board.

### What I could and could not check about whether it is up to the job

- **Motor torque, including Z lifting the spindle: checked** by `mech.drives` at 48V against 25N along each slide.
  - Y needs 148mN·m of 169 available at 1500rpm; X needs 154 of 169. Both pass at x1.1. That is thin: at the 100mm/s and 1000mm/s² I stated, the 25N design point is what eats the margin.
  - Z needs 86mN·m of 894 at 300rpm (x10.3). Z's 34.6N weight is less the 35N strut.
  - Speed passes x2.7 (DN limit). Thrust and stall thrust into the BK10 pass x1.8. The coupler passes x1.7.
- **Drive stiffness and backlash: reported, not checked.** `drives` prints "up to 0.05mm of play in a rolled nut" and ±0.05mm lead error per 300mm (C7). It computes no axial stiffness for the screw, the nut, the BK10's bearings or the coupler (the coupler's stiffness is in the catalog but not used here).
- **Tip deflection under the cut: partly checked.** I assumed 25N, from aicad's design points (Sienci's commentary on hobby routers: 25 to 30N wood roughing with 1/4in tools), above the 15.6N `cutting_force` estimate.
  - *The cutter alone*, held rigidly by the collet (`holds(cutter, supports=Support(spindle, "fixed"))`): **0.079mm at 25N, using 0.72 of the cutter's allowable stress.** I recheck it at the cuts it will actually take: 16N for wood (0.46 of allowable, about 0.05mm by linear scaling) and 5N for aluminium (0.15, about 0.016mm). Passing holds does not print the deflection, so the 16N and 5N figures are my scaling.
  - *The structure*: the Z plate, Z carriages and rails, Z bed, X plate, X carriages and rails, X beam and both uprights, at 25N: 0.0002mm with joints rigid (0.00115mm for the beam and uprights alone). This leaves out the rails' and carriages' contact compliance (carriages are "needs FEA"), the screw and nut, the BK10 bearings, the spindle body and its clamp (the spindle has no stiffness data), and the whole Y side under the table.
  - So the real tip deflection is the cutter's roughly 0.05mm, plus backlash up to 0.05mm, plus unmodelled compliance. aicad cannot add these up.
- **Frame stiffness: checked only in name.** `holds(rail_l, rail_r, cross_b, cross_f, loads="weight")` passes at 0.007mm with **0 joints**: the T-nut and bracket joints are not recognised. Adding the brackets to the path only adds "needs FEA" warnings. I cannot tell whether the stages' 30kg reached the cross members (stuck point 3).
- **Spindle mount grip: not checked.** Nothing in aicad rates a clamped cylinder's friction. My hand estimate, all assumed: four M5 8.8 at about 6N·m give about 6kN preload each (typical VDI 2230 figure), so about 24kN of clamp. At μ ≈ 0.15 that holds about 3.6kN axially, against 25N of cut and 14N of spindle weight.

## 2. Stuck points

1. **`covers` passed while saying the tip never reaches the board.**
   - Wanted: proof that the 1/8in tip reaches the spoilboard over the whole area.
   - Happened: the first build reported `pass covers(...) ... the tip stays 24.4mm to 104mm above its plane over these slides, never reaching it: lower it`. That is a pass with a failure in its text, and `by=` included Z. I only caught it by reading the full `--checks` line.
   - Would have helped: covers failing when the tip never meets the face along the slides in `by=`, or at least a warning.
2. **No check that the machine clears the work.**
   - Wanted: the brief's "the tool both reaching the spoilboard and clearing the work".
   - Did instead: `turns` only lets the cutter into the spoilboard, so I measured bounding boxes by hand: X plate at z 150, Z bed at 152.5, so 60mm.
   - Would have helped: a work envelope for `turns`, e.g. `allow=[(cutter, work, flute_l)]` with a stock height, or a `clears(height)` check.
3. **Extrusion frames in `holds`.**
   - Wanted: the 4040 ladder's stiffness under the machine and the cut.
   - Happened: `holds` saw the four extrusions as "4 parts, 0 joints" and still passed. With the 8 HBLFSN5 brackets added it was 12 parts, 0 joints, and each bracket "not a beam: needs FEA". Joints through T-nuts in slots are not recognised, because the profile has no hole. I could not tell whether the Y stage's weight on the cross members was counted.
   - Would have helped: T-slot plus bracket joints in the frame model, using Misumi's bracket allowable (the catalog has 1176N), and a refusal or warning when the path's members are not connected.
4. **`screw_fits` takes one `into=` pattern, but T-nuts are one part each.**
   - Wanted: `screw_fits(M5, 12mm, through=bed.mount_taps, into=[four T-nuts])`.
   - Happened: the list was refused, and the refusal ended the rest of `checks()` (157 passed, 1 failed, and the checks after it never ran).
   - Did instead: subclassed the copied Bed to drill its four floor holes as four separate Holes (`split_mounts`), split each foot bracket's holes in two, and wrote one `screw_fits` per screw, pairing holes to nuts by hand.
   - Would have helped: `into=` taking several single-hole patterns, or a T-nut row helper.
5. **Placing T-nuts and brackets.**
   - The slot frames sit at mid-length. `joint(offset=(u, v, n))` flips u, and which of u and v runs along the profile differs between `axis="+x"` and `axis="+y"`. On the `+y` rail, `slot_y0` faces down and the top slots are `slot_-y*`.
   - I found all of this with about 6 test builds and measures.
   - Nothing checks that a T-nut sits in a slot. My tray's nuts first floated in the air 20mm below the rail with no error; I only found the tray was wrong when `reach` hit the desk.
   - Would have helped: `joint(slot, nut, along=)`, a nut-in-slot check, and stating the slot naming per axis in `help cutting`.
6. **Tip deflection cannot be composed.**
   - Wanted: the tip's deflection, adding the cutter, spindle, clamp, carriages, rails, screws and frame in series.
   - Happened:
     - The spindle is refused on a holds path (no stiffness data).
     - Carriages are "needs FEA", and the catalog's MGN rigidity (Z0, Z1 in N/µm) is not used.
     - Screw, nut and BK10 axial stiffness are not modelled.
     - Passing `holds` does not print the deflection.
   - Did instead: three separate `holds` calls (cutter alone, the structure, the beam) and a hand sum.
   - Would have helped: a `tip_deflection(cutter.tip, force, axes=[x, y, z])` that chains catalog stiffnesses, and passing holds printing the deflection.
7. **The cut's design point does not fit a 1/8in cutter.**
   - The help's 25 to 30N is for 1/4in wood roughing. At 25N the #102 uses 72% of its allowable and bends 0.079mm, which `drives` never sees.
   - Did instead: drove the axes at 25N but checked the cutter at 16N (wood) and 5N (aluminium).
   - Would have helped: design points scaled to the cutter's diameter, or `drives(force=)` warning when the force overloads the cutter in the chain.
8. **Spindle grip is unchecked.** There is no clamp-friction or bore-grip check. I did a hand estimate (§1).
9. **Toe clamps cannot be checked in place.**
   - They are placed per job. In the assembly, `turns` would rightly flag them as collisions with the cutter.
   - `holds` on the clamp alone needs the work and a packer as supports.
   - Did instead: a separate part file, with the screw length worked out by hand.
   - Would have helped: a fixture or clamp concept that `turns` keeps clear of the toolpath area, and a clamp recipe.
10. **`measure` cannot name ports with a `-`.** `t.ry.slot_-y0.center` gave `bad-expression: unexpected character '-'`. I had to find those slots by jointing test nuts and measuring the nuts.
11. **Re-exporting nested parts for `holds`.** `holds(self.x.z.plate, ...)` was refused because `x` does not export it. I added four `self.port("z...", ...)` lines to XStage. The error named the exact fix, which was good.
12. **Build time.**
    - The whole machine took about 75s cold on a quiet machine but 2 to 5 minutes while others shared it.
    - One build died at the default 120s (`kernel-timeout ... drag_chain.moving_frame`) and needed `--timeout 600`.
    - An override such as `-o z_pos=40mm` would cost another full build, so I measured once and added the travel by hand.
13. **The docs disagree on CNC parts in `holds`.**
    - `help structure` says "Wood, sheet metal and CNC frames have no allowables here".
    - Yet 6061 plates passed with allowables, and the spindle refusal lists aluminium_6061 among the materials with data.
14. **Frame weight path is unclear.** `holds(..., loads="weight")` listed only the feet as "left off the path", so I could not see whether the stages' 30kg was applied.
15. **NEMA 17 is not an option for a 23-sized stage.** The stage and its motor plate are built around the NEMA 23 card. Comparing a NEMA 17 would mean another motor plate and coupler. I argued it from the margin instead of with `aicad compare`.

## 3. Commands that failed

Each line gives the command and the message, cut short.

- `aicad measure parts/xtest.py ... t.ry.slot_-y0.center` gave `error: bad-expression: unexpected character '-' at column 9`. A port with `-` cannot be addressed.
- `aicad measure ... t.` gave `bad-expression: expected a name`. This was my own shell slip.
- `aicad build parts/xtest.py` (a T-nut jointed hole to hole) gave `ambiguous-joint: b0.screws_b and n0.screws join at any turn; say which`.
- `aicad build parts/router.py` gave `bad-joint: joint() takes ports or datums, got the Holes 'screw_a'`. I had to declare a port for the Holes.
- `aicad build parts/router.py` gave `FAIL checks screw_fits into= takes a Holes made from hole.insert or hole.pilot or hole.tapped or hole.nut_trap, got [<...Holes object at 0x...>, ...]`, and the checks after it did not run.
- `aicad build parts/router.py` gave `unknown-param Bed: unknown parameter(s) ['split_mounts'] ... a plain class attribute, not a parameter ... vary a plain attribute with a subclass`. That was a clear fix.
- `aicad build parts/router.py` (default timeout) gave `kernel-timeout: the kernel did not finish within 120s while evaluating drag_chain.moving_frame`.
- `aicad build parts/router.py` gave `holds(...) router.x.z.plate is inside x, which does not export it: add self.port("plate", self.z.plate)`.
- `aicad build parts/router.py` gave `holds(...) x.z.spindle is spindle_dc52_500w, which has no stiffness or strength data in aicad ...: leave it off the path`.
- `aicad build parts/router.py` gave `holds(x.z.cutter) deflects 0.0788mm under the short loads, over 0.05mm even with its joints rigid`. This was a design finding, not a tool failure.

Design failures that checks caught (the tool helping), each fixed:

- `screw_fits(M5x16) ... bottoms out; no stock length fits: M5x12 engages 3.2mm < 5mm` (the Y bed onto T-nuts).
- `M5x12 ... bottoms out; M5x8 engages 5.2mm` (the foot brackets).
- `M4x10 ... bottoms out` (the tray).
- `reach(tray...) blocked by the desk under the feet` (the tray was turned the wrong way).
- `reach(tray.holes_b) blocked by board ... fix: an access hole` (the board covered a screw).

## 4. Renders and exports

All are under `docs/superpowers/practice/router-probe-after/b/project/out/`.

Renders:
- `router-iso.png`
- `router-from+x-y+z.png`
- `router-front.png`
- `router-left.png`

Each made piece and its file. Machined pieces come from `aicad export parts/router.py --format 3mf --each`, which writes each machined part's STEP:

| Piece | Process, material | File |
|---|---|---|
| Y bed (floor and ribs, 4 counterbored M5 to the cross members) | cnc 6061 | `out/machine/router.y.bed.step` |
| Y table, 340 x 340 with the M6 grid | cnc 6061 | `out/machine/router.y.plate.step` |
| Y motor plate | cnc 6061 | `out/machine/router.y.mplate.step` |
| X beam (X bed) | cnc 6061 | `out/machine/router.x.bed.step` |
| X plate | cnc 6061 | `out/machine/router.x.plate.step` |
| X motor plate, which is the right upright | cnc 6061 | `out/machine/router.x.mplate.step` |
| Left upright | cnc 6061 | `out/machine/router.left.step` |
| Z bed | cnc 6061 | `out/machine/router.x.z.bed.step` |
| Z plate with the spindle cradle (lowered 25.4mm) | cnc 6061 | `out/machine/router.x.z.plate.step` |
| Z motor plate | cnc 6061 | `out/machine/router.x.z.mplate.step` |
| Spindle caps (2) | cnc 6061 | `out/machine/router.x.z.cap_a.step`, `router.x.z.cap_b.step` |
| Foot brackets (2 left, 2 right) | cnc 6061 | `out/machine/router.brackets_l.step`, `router.brackets_r.step` |
| Spoilboard | MDF, cut on the machine itself | `out/machine/router.y.spoil.step` |
| Controller tray | fdm PETG, 120 x 110, fits the bed whole | `out/print/router.tray.3mf` |
| Toe clamp (print 4) | fdm PETG, on its side | `out/print/toe_clamp.3mf` |

No printed piece is larger than the 220 x 220 bed, so none needed `fdm.split`.

Bought, not exported:
- Misumi HFS5-4040: 2 at 540mm and 2 at 486.7mm, cut to length, no extra machining.
- 8 HBLFSN5 brackets, 30 HNTT5-5 and 2 HNTT5-4 T-nuts.
- Drive parts: 3 SFU1204 (428, 410 and 198mm) with nuts, 3 BK10 and 3 BF10, 3 slit couplers, 3 23HS22-2804S.
- Guides: 6 MGN12 rails (2 at 500, 2 at 450, 2 at 240) and 12 MGN12H.
- Spindle and cutter: the DC52 500W and a #102.
- igus 08.20.038 drag chain, 4 Sorbothane 1.5in 70-duro hemispheres, a 35N gas strut, M3 to M6 screws, M3 heat-set inserts.

Source files:
- `parts/router.py`: the machine and its docstring.
- `parts/toe_clamp.py`.
- `lib/stage.py`: copied from examples/router, with `split_mounts` added to Bed.
- `lib/router_parts.py`: copied from examples/router, with a new ControllerTray, ToeClamp, split foot-bracket holes and `CRADLE_DX`.

---

Files are in `/Users/danibytes/workspace/aicad/docs/superpowers/practice/router-probe-after/b/project/`:
- parts/router.py
- parts/toe_clamp.py
- lib/stage.py
- lib/router_parts.py
- out/router-iso.png
- out/router-from+x-y+z.png
- out/router-front.png
- out/router-left.png
- out/machine/*.step
- out/print/router.tray.3mf
- out/print/toe_clamp.3mf
