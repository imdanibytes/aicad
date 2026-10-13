<!-- Saved by the controller from the probe agent's returned text: the harness refused the agent's own write. -->
# Router probe c: report

Build: `uv run aicad build parts/router.py --root .` gives **FAILED: 291 checks passed, 11 failed, 1 warning** (about 2 min 45 s cold).
All 11 failures are the same catalogue-data mismatch (stuck point 3). The warning is `capacity-unknown` on the gantry frame's
`holds` (stuck point 10). turns, covers, the drives on all four motors, feet_ok, and every other screw_fits and reach pass.

Tool calls: about 62 in all. About 45 ran aicad: about 18 for discovery (help, skill, catalog, inspect and measure on scratch
probes) and about 27 for build, measure, render and export. 11 full-machine builds at 1 to 3 minutes each.

## 1. What I built

The machine is a **moving-gantry desktop router**. It has a 300 x 300mm working area and 80mm of Z (tip 77 to 157mm over a
base whose spoilboard top is at 78mm). The table is a 340 x 340 x 18mm MDF spoilboard. The machine is 49.6kg on six
Sorbothane feet and about 760 x 660mm on the bench (x -323 to 434 with the chain tray, y -200 to 461 with the Y motors).
Files: `parts/router.py` (the machine and its X, Z, Y-side and gantry assemblies), `lib/router_parts.py` (my parts) and
`lib/stage.py` (copied from aicad's `examples/router`, which the building-mechanisms skill points to).

Choices, each with its reason (the long form is in the docstring of `parts/router.py`):

- **Kinematics: moving gantry.** The spoilboard and the work never move, so a heavy vice or clamped stock adds no moving
  mass. The footprint is about one travel plus the frame, where a moving table needs two travels deep. The cost: two Y
  screws and motors that must be kept square, and a 24.9kg gantry (the machined X beam is most of it).
- **Guides: MGN12 rails with MGN12H carriages,** two rails and four carriages per axis. They are preloaded, have no play
  to adjust, and are small. MGN15 would be stiffer, but nothing aicad can check shows that MGN12 falls short. I chose
  rails over supported rods, which are soft and wear their bushings.
- **Drives: SFU1204 ball screws on BK10/BF10 on all three axes,** through Misumi 25mm slit couplers. The nut has 0.05mm
  of play, which firmware can take out, and η is 0.91. GT2 belts would put stretch at the tip, which is wrong for
  aluminium. Tr8 lead screws have backlash and η of about 0.3.
- **Motors: NEMA 23 23HS22-2804S at 48V** on all four. X needs 165 of the 169mN·m available at 1500rpm. A NEMA 17's
  holding torque is typically 0.4 to 0.5N·m, about a third of that.
- **Frame:** machined 6061 beds (the example's floor-and-ribs section) for the two Y sides and the X beam. They sit on a
  base of three HFS5-2080 cross members. Four HFS5-2040 slats on edge carry the spoilboard, and a 2040 carries the Y
  chain. The gantry is two machined foot plates, a machined left upright, and X's motor plate as the right upright.
- **Spindle: the DC52 500W with its ERM11 collet.** It has better runout than a router's collet. Its 3000 to 12000rpm
  range is low enough for aluminium, and the controller can set its speed by PWM. It weighs 1.4kg against the Makita
  RT0701C's 1.8kg, and the Makita's 10000 to 30000rpm is too fast for a 6mm cutter in aluminium. The spindle sits in a
  cradle with two clamp caps on Z's plate. I moved the cradle 22mm down the plate so that work up to about 70mm thick
  passes under Z's bed.
- **Cutter: a 6mm two-flute carbide end mill, 6 x 15 x 50mm.** These sizes are assumed (a common size): aicad's catalogue
  has no 6mm cutter, and its 1/8in #102 is 38mm long. I chose 6mm over 1/8in for stiffness, since bending stiffness
  scales with d⁴.
- **Spoilboard and clamping:** the board is fixed by four M5 countersunk screws (heads 3.5mm below the surface, so they
  are clear of surfacing passes) into T-nuts in the outer slats. Work is held by M5 step clamps through a 4 x 6 grid of
  Ø5.5 holes over the slats' top slots, into T-nuts slid along the slots.
- **Cables:** an igus 08.20.038 chain on the X beam's top, as in the example. A second one for Y lies on a 2040 tray
  outboard of the right upright. Both are re-solved at every step of turns.
- **Controller:** a 100 x 75mm board (the brief's) on a printed PETG tray, 140 x 95 x 6 with M3 heat-set standoffs. The
  tray screws down with four M4 into T-nuts on the back cross member.
- **Stance:** six Sorbothane 150_70 hemispheres (adhesive, no screws) under the cross members. The beds are screwed down
  to the cross members with M5 into T-nuts, and the slats and chain tray with HBLFSN5 brackets.
- **Z when unpowered:** held by a 35N gas strut (bought, not modelled), as in the example.

The cut: 30N, and every axis is driven against all of it. `cutting_force("hardwood", <6mm 2F>, fz=0.05, ap=3, ae=6,
spindle=DC52, rpm=12000)` gives 26.1N (±40%). A light aluminium pass (0.5mm deep, full width, fz 0.02) gives 6.6N (±35%).
The DC52's 190W caps the force at 50.4N at 12000rpm. 30N is the wood-roughing design point that aicad lists.

**Shown with aicad checks:**
1. **Each axis covers its full travel without collisions.** `mech.turns(self, [x, y, z], allow=[(cutter, spoil, 2mm)])`
   passes. Each slide is swept over its whole range, the others on lines, with both chains re-solved at every step.
   - The closest pairs are each plate to its own bed at 2mm at the stroke's ends, and the gantry's foot plate to its Y bed
     at 2mm.
   - The cutter enters the spoilboard by 1mm of the 2mm allowed, so the **tool reaches the spoilboard**.
   - At Z's top the tip is 79mm above the board. Z's bed ends 71mm above it, so work up to about 70mm thick clears.
     aicad has no "work" object, so I measured this rather than checked it.
2. **The tip reaches the whole working area.** `mech.covers(cutter.tip, 300 x 300 at z 78, by=[x, y, z])` passes with 0mm
   to spare on every side.

Other results:
- **drives** passes on all four motors:
  - Y is x1.2 each at 700mm/s² and 100mm/s.
  - X is x1.0 at 1000mm/s².
  - Z is x9.6 with the strut. Its holding passes: the strut's 35N is within the guides' 2.4N friction of Z's 34.8N weight.
  - Speed: critical speed and the DN limit pass at x2.7.
  - Thrust: a stalled motor pushes 1.72kN into a BK10 rated 3.1kN, x1.8.
- **feet_ok:** 7.8 to 8.7kg per foot, inside the 6.35 to 13.6kg window.
- **screw_fits and reach** pass for every bought part's screws and my own: rails, carriages, nuts, BK/BF, motors,
  couplers' clamp screws, uprights, foot plates, bed-to-cross-member T-nuts, spoilboard, tray and board. The Y-side
  screws are checked at the gantry's three positions. The exception is the brackets' side screws (section 2, point 3).
- **holds** on the gantry frame (uprights and beam) under the 30N at the tip passes. It moves 0.003 to 0.012mm (rigid and
  pinned joints).
- **holds** on a Y bed and the three cross members under weight passes. It moves 0.29mm, but with "0 joints"
  (point 10).

**Whether the machine is up to the job, what I could and could not check:**
- **Motor torque, including Z lifting the spindle:** checked (drives).
  - X is marginal at x1.0. Lower X's acceleration to 800mm/s², or use the 76mm 23HS30, for margin.
  - Z lifting the 3.55kg spindle carriage: 93mN·m needed of 894 available at 300rpm with the strut.
  - Y is checked conservatively: each motor carries the whole gantry (point 1).
- **Drive stiffness and backlash:** only reported. drives gives up to 0.05mm of play in a rolled 1204 nut and ±0.05mm per
  300mm of C7 lead error. The axial stiffness of the screw, nut and BK10 is not modelled (point 4).
- **Tip deflection:** only partly checked.
  - Assumed force: 30N at the tip, from aicad's cutting_force (26.1N hardwood slot, rounded up to the 30N design point).
  - Frame: holds gives 0.003 to 0.012mm for the uprights and beam alone.
  - Cutter, by hand: a cantilever, E 600GPa for carbide (typical), an effective Ø4.8mm (0.8d, the rule aicad's own help
    quotes from Mitsubishi), 32mm stickout (measured on the model). δ = F·L³/(3EI) ≈ 30 x 32³ / (3 x 600000 x 26.1) ≈
    0.021mm.
  - Not covered: the carriages, X and Z plates, Z bed, spindle bearings and collet. There is no end-to-end compliance
    chain (point 4).
- **Frame stiffness:** only partly checked (the two holds results above). Racking of the two-screw gantry and the beds'
  twist under the cut are not checked.
- **Spindle mount's grip:** not checked; aicad has no clamp-grip check. By hand: four M5 (8.8) at a typical 6kN preload
  each clamp the Ø52 band in two half-bores. With μ 0.15 (assumed, steel on aluminium, dry) the grip is about 2 x 0.15 x
  24kN ≈ 7kN axially and about 190N·m in torque. Both are far above 30N and the spindle's own torque (190W at 3000rpm
  ≈ 0.6N·m). The preload figure is typical, not from a datasheet.

## 2. Stuck points

1. **Two motors on one slide (the moving gantry's Y).**
   - Wanted: each of the two Y motors checked carrying its share of the 24.9kg gantry.
   - Did instead: `drives` reads the whole slide's mass for each motor. Y failed at x0.6, then at x0.9 once friction was
     fixed (point 2). I lowered Y's acceleration to 700mm/s² so it passes at x1.2. Each motor really carries about half,
     but I could not express that. Racking (the two screws out of step) is not modelled at all.
   - Would have helped: `drives(motors=[l, r], ...)` or a `share=`, and a racking or squareness check for a two-screw
     gantry.
2. **Carriages inside the moved sub-assembly are not seen as bearings.**
   - Wanted: the Y slide to move the `Gantry` assembly, which holds its own carriages.
   - Got: drives said "no bearing among its parts: a printed bushing's μ 0.25 (a placeholder)", giving 90.6N of friction
     against the true 5.8N. Listing the carriages in `carried=` was refused, because they are "inside gantry, which does
     not export this motion".
   - Did instead: moved the eight Y carriages up to the machine level, placed by hand at `y_pos`, and carried them.
     Their screw_fits checks had to move up with them.
   - Would have helped: drives finding guide blocks anywhere in the moved sub-assembly, or `carried=` accepting a child's
     exported parts.
3. **HBLFSN5 brackets are 2mm off every 20-series slot.**
   - The catalogue bracket's holes are 12mm from its inside corner (the middle of its 4..20mm leg). A 20-series slot's
     centre is 10mm from the face, so every inside-corner use fails: "2.00mm off-axis ... move by (0, 0, -2)mm". The
     suggested move would sink the bracket into the extrusion.
   - There are 11 failures: 8 slat brackets and 3 chain-tray brackets. I left them failing; I could not fix this without
     inventing data.
   - Would have helped: the bracket's hole position from Misumi's drawing, or brackets that place themselves by slot
     (`joint(beam.slot_x1, bracket.face_b)` that lines the hole up).
4. **No end-to-end stiffness at the tip.**
   - Wanted: the tip's deflection under 30N, and the drives' axial stiffness.
   - Did instead: holds on the gantry frame (beam and uprights only), and the cutter by hand. The rails' and carriages'
     stiffness, the ball screw, nut and BK10's axial stiffness, the spindle bearings and the collet are not modelled.
   - Would have helped: a compliance chain from the tip to the feet, using catalogue stiffness for the MGN blocks
     (HIWIN publishes it), the SFU nuts and the BK units.
5. **No 6mm end mill in the catalogue.**
   - The brief allows 1/8in or 6mm. The catalogue's only 1/8in cutters are 38mm long, and there is no 6mm cutter.
   - Did instead: defined an `EndMillSpec` with assumed sizes (6 x 15 x 50mm). Its stickout in the ERM11 came out at 32mm.
   - Would have helped: a few metric cutters (3, 4 and 6mm, 50 to 60mm long) with sources.
6. **reach has no assembly order.**
   - The slat brackets' side screws face the next slat, and their down screws are under the spoilboard. reach checks
     everything in place.
   - Did instead: re-spaced the slats from 60 to 80mm so a hand fits between them. Put one bracket per gap per row, with
     the last slat's brackets on its other side and moved to other slots. Used the key's short arm. Added Ø8 access
     holes in the spoilboard over each down screw.
   - Would have helped: `reach(..., before=[self.spoil, self.slat2])`, meaning checked with these parts not yet on.
7. **Spindle grip is not checkable.** No check exists for a split clamp's or cap's holding force or torque, so I
   calculated it by hand (section 1). Would have helped: a clamp check from the screws' preload, μ and the bore.
8. **Static interference is not checked by default.**
   - My Y rails (500mm) ran 17mm into the Y motor plates. Nothing flagged it until a later reach check on a rail screw
     named the motor plate. turns only checks pairs that move relative to each other.
   - Fixed by shortening the rails to 460mm.
   - Would have helped: a no-interference pass over the parts at rest in every build.
9. **Placing hardware in T-slots is slow work.**
   - Done: `joint(beam.slot_x2, nut.slot, offset=(0, along, 0))` from the extrusion's middle. The slot frame's u is
     across the slot and v along it; I found that by measuring.
   - Slots are named by side (`slot_x0..3`, `slot_-x1`), not "top" or "bottom", so I needed one measure call per
     orientation to find which face is up.
   - Port names containing "-" cannot be measured (failed command 3).
   - The joint must come after the child is registered (failed command 5).
   - 63 T-nuts and 11 brackets made the build about 50% slower (1:45 to 2:45).
   - Would have helped: `beam.slot("top", 0).at(x)`, and measure accepting `slot_-x0`.
10. **holds on machined and extrusion frames.**
    - The structure help says "Wood, sheet metal and CNC frames have no allowables here". Yet holds used 6061 (276MPa
      typical) and 6063 (130MPa) and passed. That is good news, but it contradicts the help.
    - Each 6061 section is labelled "(effective: walls round an infill core)". The numbers equal the solid section (I
      checked the bed's I by hand), so only the label is misleading.
    - The base's holds reports "0 joints": the M5 screws into separate T-nut parts are not recognised as a joint, so it
      is unclear what carries the load between the bed and the cross members.
    - The gantry's joints print "infkN (... t ?)" for the shank's bearing.
    - Would have helped: T-nut screw groups recognised as joints, and the help brought up to date.
11. **The chain's moving end is not tied to anything.** The Y chain's moving end floats beside the right upright, and no
    check confirms it meets the gantry. Would have helped: a `moving_end=` port to joint to the carriage, checked in turns.
12. **"Clearing the work" has no object.** I measured the tip's height and Z bed's lower end (71mm above the board).
    Modelling a 70mm stock block as a part to sweep against would have made it a check. Would have helped: a `work=`
    envelope in turns.

## 3. Commands that failed

1. `uv run aicad help building-mechanisms` gave "invalid choice". It is a skill (`aicad skill building-mechanisms`),
   not a help topic.
2. `uv run aicad build docs/.../c/project/parts/probe.py --root docs/.../c/project` gave "bad-target: no such file".
   The build help says the target is "relative to --root or the working directory", but a path relative to the working
   directory was refused. `parts/probe.py` (relative to `--root`) worked.
3. `uv run aicad measure parts/router.py router.cross_f.slot_-x0 ...` gave "bad-expression: unexpected character '-'".
   Ports whose names contain "-" cannot be measured.
4. A `uv run python -c` call of `cutting_force(..., rpm=12000)` raised a UnitError traceback (into
   `src/aicad/parts/cutting.py` and `src/aicad/core/units.py`; I did not open them). The fix was `rpm=12000*rpm`. My
   error, and the message was clear.
5. Build error `encapsulation`: "joint() needs ports of router or its children, got t_nut.slot". I called joint before
   the `setattr` that made the T-nut a child. My error.
6. Build check refused: `turns slide: router.gantry.carr_l[0] is inside gantry, which does not export this motion`. This
   came from listing the gantry's own carriages in the Y slide's `carried=` (stuck point 2).
7. Build check refused: "screw_fits into= takes a Holes ..., got port router.bn_l00.screws (a pattern port ...)". The fix
   was `into=nut.thread`. The same happened with a bracket's `screws_a`, fixed with `holes_a`.
8. Build check refused: "2 through holes ... and 1 into hole ...: each screw needs one of each". I split the bed's mount
   holes and the tray's holes into one Holes per screw.
9. Build error `unit-mismatch`: "cannot compare -120mm and 0". This was `xs > 0`, fixed with `0 * mm`. My error.

## 4. Renders and exports

Renders (`out/`):
- `out/router-iso.png`, `out/router-front.png`, `out/router-top.png`, `out/router-from+x-y+z.png`: the machine at
  mid-travel.
- `out/moved/router-from+x-y+z.png`: at y -150, x +150, z -40 (a travel corner, tip in the spoilboard).

A file for each made piece (`aicad export parts/router.py --format 3mf --each`). Machined pieces are STEP under
`out/machine/`; the printed piece is under `out/print/`:

| piece | process, material | file |
|---|---|---|
| Y bed (x2, identical) | cnc 6061 | `out/machine/router.yl.bed.step` (`router.yr.bed.step` the same) |
| Y motor plate (x2) | cnc 6061 | `out/machine/router.yl.mplate.step`, `router.yr.mplate.step` |
| gantry foot plate, left / right | cnc 6061 | `out/machine/router.gantry.foot_l.step`, `router.gantry.foot_r.step` |
| left upright | cnc 6061 | `out/machine/router.gantry.up_l.step` |
| X beam (X bed) | cnc 6061 | `out/machine/router.gantry.x.bed.step` |
| X motor plate = right upright | cnc 6061 | `out/machine/router.gantry.x.mplate.step` |
| X plate | cnc 6061 | `out/machine/router.gantry.x.plate.step` |
| Z bed | cnc 6061 | `out/machine/router.gantry.x.z.bed.step` |
| Z plate with spindle cradle | cnc 6061 | `out/machine/router.gantry.x.z.plate.step` |
| clamp caps (x2) | cnc 6061 | `out/machine/router.gantry.x.z.cap_a.step`, `cap_b.step` |
| Z motor plate | cnc 6061 | `out/machine/router.gantry.x.z.mplate.step` |
| spoilboard | cnc MDF (cut on the machine itself) | `out/machine/router.spoil.step` |
| controller tray | fdm PETG (fits the 220 x 220 bed whole: no split needed) | `out/print/router.tray.3mf` |

Bought parts (extrusions, T-nuts, brackets, rails, carriages, screws, supports, couplers, motors, spindle, cutter,
chains, feet, board) are skipped by the export. No printed piece is larger than the bed, so `fdm.split` was not needed.

---

Files are in /Users/danibytes/workspace/aicad/docs/superpowers/practice/router-probe-after/c/project:
- parts/router.py
- lib/router_parts.py
- lib/stage.py
- out/ (the renders and exports)
- REPORT.md (not written; text above)
