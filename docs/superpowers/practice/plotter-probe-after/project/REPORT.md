# Plotter after-probe: report

*The probe agent was refused writing this file, so it returned the report as text; the controller saved it here (2026-10-11), verbatim.*

Project: `docs/superpowers/practice/plotter-probe-after/project/`. Main part: `parts/plotter.py` (the machine, 25 printed pieces). Second part: `parts/controller_open.py` (the controller with its cover off). `scratch/` holds a small reproduction of one aicad bug (stuck point 2).

## 1. What I built

**A moving-bed pen plotter.** The A4 sheet rides on a 240 x 320 x 5mm board on two 8mm rods (x = +-75) and four LM8UU, driven along Y (+-145mm, 290mm) by a GT2 belt under the board's middle. The pen carriage runs along X (+-102mm, 204mm) on two more 8mm rods and four LM8UU on a fixed gantry, driven by its own belt; an SG90 lifts the pen 4.82mm (30deg of horn) and gravity lowers it. The pen sleeve takes 8 to 12mm pens: a 12.4mm bore, plus 12mm adapters with a 10.4mm or an 8.4mm bore (the 10mm one is in the assembly). Both belts are open GT2 belts in printed tooth clamps, each tensioned by an idler slider locked with an M3x25 pull screw. The 60 x 55mm controller sits on four standoffs in a tray on the back tile, under a printed cover (two M3). The base is five 10mm PETG tiles in a plus shape joined by half-lap seams (14 M3 flat-head screws into captive nuts), on six 3M Bumpon feet. Overall 474 x 545 x 220mm (x, y, z), 474 x 610mm of reach with the bed's travel; 4.83kg complete, about 3.2kg of printed PETG solid (less with infill).

**Why this kinematic.** The only moving masses are the bed, 474g, and the pen carriage, 258g (from `drives`). A moving gantry would also move the carriage, both X rods, both uprights and the motor (about 0.9 to 1.2kg from `aicad measure mass()` of those parts), two to three times the inertia, on rods 150mm apart driven from one side (racking). The cost is footprint. I did not model the alternative as a second design (stuck point 10).
**Why rods and LM8UU, not MGN12.** Cheaper, and the catalog parts are there; the rods sag 0.023mm (X) and 0.079mm (Y) simply supported against aicad's 0.1mm judgement; an MGN12 rail wants a flat mounting face that printed tiles do not give.

**Final `aicad build` result line:** `ok — 167 checks passed, 3 info` (the 3 info are unused ports). The build ends with the skills building-mechanisms, designing-an-object, designing-for-fdm, fitting-parts, housing-electronics and working-to-a-standard. I answered each of their Check items in the file's docstring.

**`aicad test`:** `ok — 2 parts passed` (parts/controller_open.py: 6 checks passed, 2 info; parts/plotter.py: 167 checks passed, 3 info).

**Build time of the final assembly:** cold 55.5s, cached 53.7s (the cache saved about 2s: the time is the checks, mainly the four `turns` sweeps; every `build`, `measure`, `render` and `export` of the assembly takes 53 to 61s). No single command passed 2 minutes. The default `--timeout` is 120s, so a machine half as fast would hit `kernel-timeout`.

**Call counts (rough):** about 75 tool calls, about 85 aicad invocations: about 26 catalog queries (many in loops), about 22 help/skill/card reads, about 16 whole-machine builds, and the rest small ones (measure, render, export, test). The first full build of the machine came at about call 34 and had 2 failures; after that every build was a fix round.

### Bought-in parts

| Part | Qty | Dimensions used | Where each number came from |
|---|---|---|---|
| NEMA 17 stepper, 40mm body | 2 | flange 42.3 square, screws on 31 square (M3, 4.5mm deep), pilot Ø22 x 2, shaft Ø5 x 24 with a 15mm flat, 280g, 0.48N·m holding, pull-out 0.69 of holding at 300rpm | aicad catalog `nema17` and card `nema_motor` (MOONS, Trinamic QSH4218, Novanta); torque from aicad's numbers.md (MOONS MS17) |
| GT2 20T pulley, 6mm belt, 5mm bore | 2 | pitch Ø12.73, OD 12.22, face 7, flange Ø16 x 1, hub Ø16 x 5.5, M3 grub | aicad catalog `pulley` (GT2 profile; NopSCADlib, Misumi; marked typical: check your part) |
| GT2 20T idler, 3mm bore, flanged | 2 | OD 12.22, face 6.5, flange Ø18 x 1 | aicad catalog `idler` (TinyTronics, NopSCADlib; typical) |
| GT2 6mm belt | 820mm X + 792mm Y to cut (900 + 800 as sold by the 100mm) | 1.38mm thick, 2mm pitch, EA 16.9kN, 11g/m | aicad catalog `belt` (Gates tables); lengths from `belt_ok` |
| 8mm steel rod | 2 x 324mm (X), 2 x 404mm (Y) | Ø8, E 200GPa | aicad catalog `rod` (ROD8); E from aicad (typical) |
| LM8UU | 8 | 8 x 15 x 24, groove pitch 17.5 | aicad catalog `lm8uu` (MYT p. 8) |
| SG90 servo + single horn | 1 | body 22.7 x 12.2, case 27 tall, tab holes 27.1 apart, 0.177N·m stall, 9g | aicad catalog `sg90` (TowerPro, MCAD); the horn's sizes are aicad's labelled assumed values |
| 3M Bumpon SJ5003 rubber feet | 6 | Ø11.2 x 5.1 | aicad catalog `foot` |
| M3 heat-set inserts | 42 | hole Ø4.0, 5.7mm long (6.7mm hole) | aicad catalog `M3_HEATSET` |
| M3 socket screws | M3x8 x 34, M3x12 x 8, M3x10 x 2, M3x25 x 2 | head Ø5.5 x 3 | aicad catalog `M3` (ISO 4762); lengths chosen with `screw_fits` |
| M3 countersunk screws | M3x10 x 20 | head Ø6.72 x 1.86, 90deg | aicad catalog `M3_FLAT` (ISO 10642) |
| M3 hex nuts | 16 | 5.5 AF x 2.4 | aicad catalog `M3` (ISO 4032) |
| M2 screws | M2x8 x 2 | | aicad catalog `M2` |
| M3 grub screws | 2 (sleeve; the pulleys bring their own) | | aicad `set_screw(M3)` |
| Controller board | 1 | 60 x 55 x 1.6, 14mm of components, four Ø3.2 holes 3.5mm in from the corners | 60 x 55 given by the brief; thickness, 14mm and the hole pattern **assumed** (the brief gives none) |
| Plywood bed board | 1 | 240 x 320 x 5, 0.6g/cm3 | **assumed** (my choice); density aicad's `plywood` |
| A4 sheet | 1 | 210 x 297 x 0.1 | ISO 216 size; thickness assumed; density 0.8g/cm3 assumed in project.toml |
| Pen | 1 | Ø10 x 130 | **assumed** (the brief takes 8 to 12mm) |
| Not modelled | | idler axle bolts, horn screw, wiring, end stops, power supply, paper clips | no aicad part for them |

### What the aicad checks showed about the motors, belts and frame

- **Motors, `mech.drives`:** X needs 29.4mN·m at 300rpm (x2 safety factor) against 331 available (x11.3), inertia ratio 1.8; Y needs 36mN·m against 331 (x9.2), ratio 3.4; the limit is 10 open loop; no warning. Belt pull 1.7 and 2.2N against Gates' 173N rating. Racking yaw on the bushings 0.33 and 0.37N against 265N. Inputs are 2000mm/s² and 200mm/s (declared, typical of hobby plotters) and the moved masses it measured (258g and 474g).
- **Belts, `mech.belt_ok` on both:** 10 teeth in mesh on the 180deg wrap (at least 6), 20-tooth smallest wrap, both clamps 8 teeth (at least 6) and in line with their spans, belt length changes 0mm over each stroke so 0N of tension change; the tensioner's 12mm of travel takes up 24mm of belt against 8.2mm needed (2mm tooth, 2.1mm stretch at Gates' 44.5N, 2 x 2mm slack). `tension` info: the longest spans, 394mm (X) and 380mm (Y), pluck at 81 and 84Hz at 44.5N (the tune-up number). Length to cut 820mm (X) and 792mm (Y).
- **Rods, `mech.sag`:** X 0.0227mm, Y 0.0791mm mid-span simply supported (0.0053 and 0.0187mm with fixed ends) against 0.1mm.
- **Servo, `mech.lifts`:** 1.94mN·m needed, 88.5mN·m usable (half the stall, unverified): x46; the pen rises 4.82mm.
- **Frame, none by aicad.** aicad checks no structure. What it did check about the frame: `min_wall()` on every printed part, `exceeds-build-volume` (all pieces at most 212 x 177 x 130mm in print pose), `screw_fits` on 70 screws (the length reaches the insert or nut and does not bottom), `reach` on every screw, `no_interference` between neighbours, and the two-axis `turns` sweeps clearing every part, the closest being 0.5mm (pen over board). My own estimates, which aicad did not check and which use my memory of PETG (E about 1.5GPa, an M3 insert pulling out at 150 to 300N): at Gates' general 44.5N per span the belt pulls the X motor pulley with 89N, 131mm above the base; the portal of two 14 x 50mm legs sways about 0.3mm (F·h³/24EI) and puts about 200N across the pulling leg's two M3 inserts. That is inside what an insert holds, but not by a large factor.

### Things that worked well

The reference `plotter_axis` example and `aicad help belts` made the belts, tensioners, servo lift and rods nearly copy-and-adapt; `mech.turns` over both axes at once is exactly the "full travel without collisions" evidence the brief asks for; `reach` caught five real access problems I would not have seen (section 3); a belt clamp can open downward on a face under the bed (n = -z) with no change.

## 2. Stuck points

Each: what I wanted, what I had to do, what would have helped. Ranked by cost to me.

1. **Frame stiffness and the load paths.** Wanted: to show the frame is stiff enough (a 130mm tower carrying a belt pull, 10mm tiles on half-lap seams, M3 inserts in PETG). Had to: estimate by hand (section 1) and say so. Would have helped: a `deflects(part, load=, at=)` check (a beam or plate estimate from the part's own geometry and material), and an insert/screw pull-out figure in `screw_fits` (`load=` on a port is read only by lints about layers).
2. **`mech.drives` fails with "the kernel failed to measure this check (division by zero)" when the axis is an Assembly nested in another and turned 90deg.** Wanted: write the Y axis once in the X axis's frame and place it with `.at(turn=90deg)`. Had to: write every Y part in world coordinates, each child turned itself (`.at(..., turn=90deg)`), which works. Reproduction: `scratch/nest90.py` fails, `scratch/nest0.py` (turn 0) passes; both nest `scratch/y1.py`. Would have helped: the fix, or a clear error naming the nested assembly.
3. **Splitting a large printed piece.** Wanted: design the base as one plate and split it into printable pieces with keyed seams. Had to: design five tiles by hand as unions of `Box` slabs (a full body plus half-thickness tongues), 14 seam screws, five tile classes made by `type(...)` from lists of slabs and points, and check by hand that the tongues do not overlap at the corners. `Split` cuts a face but makes no joint; the wood kit's `rebate` is wood-only. Would have helped: an FDM seam helper (lap, dovetail or pin), and `aicad inspect` listing each piece's print-pose size so I need not parse STLs.
4. **`reach()` cannot take a part off, and cannot ask "reachable in any of these poses".** Wanted: the cover's board screws checked with the cover off, and the paper (a loose sheet laid on last) not to count. Had to: a second main part `parts/controller_open.py` for the four board screws, and a `sheet_t` parameter (0 leaves the sheet out). Also picked, per screw, which bed position opens its side (`at=ys.to(145)` or `-145`) by reading failures. Would have helped: `reach(..., without=[cover])` and `at=any_of([...])`.
5. **Every command re-runs every check, 53 to 61s each; the build cache saved about 2s.** Wanted: render, measure and export in seconds (I made about 20 of them), a build without the sweeps while fixing a screw. Had to: wait. `aicad measure` also prints the whole check failure list after the answer. Would have helped: `--no-checks`, and a cache for `turns` and `reach` keyed by the parts they touch.
6. **Hole specs and print orientation.** Wanted: an M3 counterbore and a Ø22 motor pilot in a part that prints on its side (axis horizontal) to be teardrops. Had to: drop the counterbore for a plain clearance hole (a seat is never a teardrop: `potential-overhang` over a 6.2mm round top), and write `hole.bore(22*mm, fit="slide")` for the pilot because `Holes(22.3*mm, teardrop=True)` is refused (bad-hole) and the card's `pilot_hole()` returns a number, not a spec. Would have helped: `nema_motor.pilot_hole()` returning a hole spec; a counterbore that grows a flat roof instead of a lint.
7. **A face split by a later feature cannot take holes.** `foot.top` split by `post` gave `reference-cardinality` (4 parts); I added a `Datum.offset(self.origin, h)` per part and drilled through that. Wanted: `Holes(at=...).through(face)` to take the point and use the face's plane. Would have helped: that, or the error offering the exact datum line.
8. **Reach is conservative by design (Ø20 hand, 56mm key).** Wanted: screws 5 to 8mm from a wall. Had to: move every foot screw 12mm clear of its tower (the motor bridge's feet continue the legs out the +y end to get it), put the Y pulley's two grub screws at 135deg to dodge two rod holders, move the seam screws off the belt's line. The error text always named the fix, which saved time; the cost was geometry. A ball-end key (`tool=ball_key()`) would have cleared several; I chose not to assume one.
9. **A pen range, 8 to 12mm, cannot be stated.** Wanted: the sleeve checked for any pen from 8 to 12mm. Had to: one pen (Ø10), a 12.4mm bore, a 10.4mm adapter in the model and an 8.4mm adapter exported with `-o inner=8mm`. Would have helped: a parameter-sweep check without a build per value.
10. **Kinematic options cannot be compared cheaply.** `aicad compare` takes parameters or files, so comparing a moving bed with a moving gantry is a whole second design. I compared by `aicad measure mass()` of the parts a gantry would also move, and by reasoning, and said so. The designing-an-object `options` item wants both modelled.
11. **A grub screw's tip breaks into a bore; the pilot check calls that a failure.** The sleeve's M3 grubs stop 0.7mm short of the bore (`min_wall` 0.8mm) and the docstring says the tip breaks the skin. Would have helped: a hole role for "set screw into a bore".
12. **Sibling imports.** `from y1 import ...` in a project file fails (`No module named 'y1'`); the working form `from parts.pcb import ...` appears only in the README's enclosure example. No help page on projects.
13. **`mech.Slide(range=, at=)` coordinates** are absolute, not from the part's nominal pose: found from the stroke's message ("Slide(carriage, -126 to 94mm)") after I had offset the gantry; neither `help belts` nor the skill says.
14. **Missing parts.** No idler axle bolt, horn screw, end stop, power inlet or paper clip, so those screws are in no reach check ("every screw reachable" is proved for the 70 modelled ones). The feet are adhesive.
15. **Rods can walk out axially.** The floating ends are free; there is no check or part for a retaining feature.
16. **Pen contact.** There is no "pen on paper" relation: the pen tip is 0.5mm over the board (0.4mm over the sheet) and `turns` checks that distance, not the pen's force.

## 3. Commands that failed

(Design failures that aicad correctly reported are included; each was fixed.)

| Command | Failure |
|---|---|
| `aicad build scratch/nest.py` | `import-error ModuleNotFoundError: No module named 'y1'` (stuck 12) |
| `aicad build scratch/nest.py` (the Y axis nested, turned 90deg) | `FAIL drives(motor): the kernel failed to measure this check (division by zero)`; turned 0deg and in world coordinates it passes (stuck 2) |
| `aicad build parts/plotter.py` (1st) | `reference-cardinality plotter.hold_fl.foot.top: expected 1 face, got 2 (split by 'plotter.hold_fl.post')`, 4 parts (stuck 7) |
| `aicad build parts/plotter.py` | `bad-point xyz(y=-22.5mm) on foot_top: x lies in the face's plane, so give it` (a datum takes both in-plane coordinates) |
| `aicad build parts/plotter.py` | `bad-hole teardrop= applies to a hole spec: Holes(22.3mm) is cut round` (stuck 6) |
| `aicad build parts/plotter.py` (1st full build) | `FAIL turns(clamp)` and `turns(carriage, clamp)`: at clamp -145mm the board touches hold_fl (post 72mm, board underside 69.5): post cut to 67mm |
| `aicad build parts/plotter.py` | `reach(ypulley.grub_a, grub_b)` blocked by hold_fr at 180deg, by hold_fl at 90 and 270deg: turned the pulley 135deg (found with `-o ypulley_turn=45deg/135deg`) |
| `aicad build parts/plotter.py` | `reach(servo.tab_holes)` blocked by the sleeve (a 9mm-radius tube, 8mm from the tab screw's line): back to an 8mm tube |
| `aicad build parts/plotter.py` | `reach(tile_c.seam_yf/yb)` blocked by the belt (screws at x 0 under its band): moved to x +-22 and +-38 |
| `aicad build parts/plotter.py` | `no_interference b: expected a child Part like self.lid` for a list of two parts: one call each |
| `aicad build parts/plotter.py` | `min_wall` 0.3mm in the controller tray (6.7mm insert hole in a 7mm standoff + floor): standoff 6mm |
| `aicad build parts/plotter.py` | `pilot wall 0mm < 1.5mm` on the sleeve's grub holes, then `min_wall 0.5mm`: stop 0.7mm short (stuck 11) |
| `aicad measure` with the sheet on | `reach(board.screws_*)` blocked by the paper over the heads: `sheet_t` default 0 (stuck 4) |
| shell | two `sed -i` edits failed on BSD sed (not aicad); Python used for edits afterwards |

## 4. Renders and exports

All under `project/out/` (STL, STEP and 3MF are git-ignored by the project's `.gitignore`; the PNGs are not).

**Renders (PNG, 1400 x 1000):**
- `out/renders/rest/plotter-from+x-y+z.png`, `plotter-from-x+y+z.png`, `plotter-front.png`, `plotter-top.png`: the machine at rest, the sheet laid on (`-o sheet_t=0.1mm`).
- `out/renders/corner-back-right/` and `out/renders/corner-front-left/` (`from+x-y+z`, `top`): the pen at two opposite corners of the drawing area (`-o travel_x=+-102mm -o travel_y=+-145mm`).
- `out/renders/section-pen-down/plotter-from+x-y+z-section-yz.png` and `section-pen-up/...`: a `yz:0` section through the pen, the clamp under the bed and the Y belt, pen down and with the horn at 30deg (`-o lift=30deg`).

**Other exports:** `out/plotter.step` (the whole assembly, 4.1MB, `aicad export parts/plotter.py --format step`).

**Print files** (`aicad export parts/plotter.py --format stl --each`, one STL per printed piece in its print pose, in `out/print/`, plus `out/print_8mm_adapter/pen_adapter.stl` from `parts/plotter.py:PenAdapter -o inner=8mm`). Size in the print pose, x by y by z mm; the print bed is 220 x 220 x 250.

| File | Qty | Size in print pose | Printed |
|---|---|---|---|
| `plotter.tile_f.stl` (front tile) | 1 | 208 x 177 x 10 | flat |
| `plotter.tile_b.stl` (back tile) | 1 | 208 x 177 x 10 | flat |
| `plotter.tile_c.stl` (centre tile) | 1 | 144 x 174 x 10 | upside down, so its upper seam tongues lie on the bed |
| `plotter.arm_l.stl` | 1 | 212 x 108 x 10 | flat (the longest piece: 212 of 220) |
| `plotter.arm_r.stl` | 1 | 166 x 80 x 10 | flat |
| `plotter.hold_fl.stl` (rod pressed) | 1 | 20 x 58 x 67 | upright on its foot, bore a teardrop |
| `plotter.hold_fr.stl`, `hold_bl`, `hold_br` (rods slide) | 3 | 20 x 58 x 67 | upright on its foot |
| `plotter.ybridge.stl` | 1 | 72 x 47 x 98 | on its side (+y up): the U on the bed |
| `plotter.xbridge.stl` | 1 | 72 x 121.5 x 98 | on its side (+y up) |
| `plotter.ymount.stl`, `plotter.xmount.stl` | 1, 1 | 58 x 66 x 55.8, 58 x 66 x 130 | upright on the base plate |
| `plotter.yslider.stl`, `plotter.xslider.stl` | 1, 1 | 36 x 20 x 10 | as modelled |
| `plotter.clamp.stl` (Y belt clamp block) | 1 | 66 x 15 x 15.5 | upside down, slots upward |
| `plotter.blk_a.stl`, `plotter.blk_b.stl` (bed blocks, mirror) | 1, 1 | 24 x 50 x 60 | on their end, pockets upright |
| `plotter.up_l.stl`, `plotter.up_r.stl` (uprights, mirror) | 1, 1 | 44 x 70 x 114.5 | upright on their feet |
| `plotter.carriage.stl` | 1 | 47.5 x 86 x 60 | on its -x end |
| `plotter.sleeve.stl` | 1 | 24.6 x 16 x 38 | on its top |
| `plotter.adapter.stl` (10mm pen), `print_8mm_adapter/pen_adapter.stl` (8mm pen) | 1, 1 | 12 x 12 x 38 | on end |
| `plotter.ctrl.stl` (controller tray) | 1 | 113 x 76 x 28 | floor down |
| `plotter.cover.stl` | 1 | 65 x 76 x 5 | plate down |

Everything is PETG on a 0.4mm nozzle: 25 STL files for the machine and one for the second adapter. Not printed: the plywood board, rods, belts, motors, bearings, servo, feet, controller board and screws.
---

## Against the first probe (controller, 2026-10-11)

*Compared with `docs/superpowers/practice/plotter-probe/project/REPORT.md` (the first probe, on master before G2b). No scoring.*

### The first probe's 17 stuck points

| # | first probe | now | evidence |
|---|---|---|---|
| 1 | no belts or pulleys, no belt-drive checker | **gone** | two open belts via `mech.Belt`; `belt_ok` reports teeth in mesh, clamps, length to cut, tensioner travel and tension |
| 2 | catalog gaps (GT2, servo, idler, foot, board) | **gone** for the drive | pulleys, idlers, belt, SG90 and Bumpon feet all from the catalog. The board's hole pattern is still assumed: the brief's 60 x 55 board is none of the four catalogued |
| 3 | torque, tension and stiffness only by hand; `mass` not readable in checks | **reduced** | `drives` (with measured masses), `sag`, `lifts` and `belt_ok`'s tension. Frame stiffness is still by hand (new stuck point 1) |
| 4 | servo horn has no kinematics | **gone** | `Swing` plus `Follower`; the pen rises 4.82mm |
| 5 | horizontal placement by trial | **gone** | not raised; parts placed with `.at(..., turn=)` and `axis=` |
| 6 | `reach()` limits (pilots, one `at=`) | **reduced** | pilots, inserts and lists of `at=` work. New gaps: taking a part off, and "any of these poses" |
| 7 | parts touching by design fail `turns` | **gone** | not raised (`rides=` and the hint) |
| 8 | two slides can't be swept together | **gone** | one `turns` over both slides |
| 9 | print orientation only by lint | remaining | (out of scope, §8) |
| 10 | a face split by a later feature | remaining | stuck point 7: a datum per part |
| 11 | a pilot in a curved wall | out of scope | not raised |
| 12 | inserts breaking out | (was a positive) | still caught (`min_wall` 0.3mm in the tray) |
| 13 | an insert-only pull screw has little travel | **gone** | an M3x25 pull screw locks the idler slider; `belt_ok` reads 12mm of travel against 8.2mm needed |
| 14 | options need files; `compare` overwrites | remaining | stuck point 10 (comparing kinematic options) |
| 15 | housing-electronics connectors; cover off for reach | **reduced** | the cover-off case is now stuck point 4 (`reach(without=)`) |
| 16 | fillets on inside corners | out of scope | not raised |
| 17 | no wiring | out of scope | stuck point 14 (missing parts) |

### New stuck points

- frame stiffness (a `deflects()` check, insert pull-out);
- splitting a large printed piece into tiles with keyed seams;
- `reach` taking a part off, or any of several poses;
- **every command took 53–61s** because the verdict cache never stored a build with `drives` (fixed before merge: 0.9s cached);
- `drives` dividing by zero on an axis nested and turned 90deg (fixed before merge);
- holes in parts printed on their side (counterbores, the card's pilot);
- a pen diameter range;
- a set screw into a bore;
- sibling imports (documented before merge);
- `Slide` positions (documented before merge);
- missing parts: axle bolts, end stops, clips;
- rod axial retention;
- pen contact.

### Spec §9 criterion 4

- **No drive part from memory where `aicad.parts` has it:** met. The pulleys, idlers, belt, SG90, feet, NEMA, rods and LM8UU all come from the catalog. The board's hole pattern is assumed, because no catalogued board matches the brief's 60 x 55.
- **`mech.Belt` with `belt_ok`, `drives` and a two-axis `turns`:** met, all three.
- **No masses typed as constants:** met. `drives` reads the moved masses (258g and 474g).
- **Tool calls:** about 75 against about 150.
- **Stuck points:** 16 against 17. They are mostly of a new kind (see above): the next layer of capability, not the drive.
- **Checks and build time:** 167 checks against 122. Build time: 55s cold against 25s (two more axes of `turns`, the two-slide sweep 28s), and **0.9s cached after the final fix** against 53s during the probe.

### The first probe's failed commands that recur

- `reference-cardinality` on a split face (a datum per part, as before);
- BSD `sed -i` (shell, not aicad);
- the `ambiguous-joint` and `compare` overwrites did not recur.
