# Battery box (session battery_box-1): fdm, PETG

## Result

- **Builds:** yes. `aicad build parts/battery_box.py --root <project>` is `ok — 56 checks passed`, with no error and no `deprecated` diagnostic. `aicad test <project>` reports `ok — 1 part passed`.
- **Checks passing:** 56/56. They cover:
  - no_interference for lid/case, each cell against the case, lid and its two strips, and each strip against the case.
  - Gaps: each cell to its cradle's two flat walls (≤0.3mm); the lid ribs 0.1 to 0.3mm over the cells; each cell's + end to its plate (≤0.3mm) and its - end to its spring strip (0.1 to 3mm); the four lid beads under their groove roofs (≤0.15mm).
  - A series-wiring check: every strip joins a + end to a - end, giving 4 x 1.5 = 6V, with both free ends on the wall that has the wire hole.
  - `min_wall()` on the case and the lid.
  - The wire hole passes two wires and is a round top ≤5mm; the spring pockets' roofs are bridges ≤10mm.
  - Snap arm: root strain under 0.8%, taper, root fillet ≥ half the thickness, length ≥ 5 x thickness.
- **Warnings:** 4 `potential-overhang`, all allowed. They are the four spring pockets' flat roofs, 8mm bridges, each `allow(..., on=<that pocket>)` with the span in the reason. No other warning.
- **Edit->build cycles:** 16.
  - Duplicate port/feature name, read from the error text.
  - A cut ran the wrong way (overhang warnings on a face whose centre was at x = -28): `aicad query faces` showed it was only 5mm long, so cuts run against the plane's n and the frame needed `normal="-x"`.
  - 12 overhang warnings on flat pocket roofs: fixed with 45deg-roofed xz profiles and a V wire groove, plus allow() on the four 8mm spring pockets.
  - A 0.99mm thin-wall between the V groove and a recess roof: `POCKET_H` 6 to 5.
  - `cannot multiply 3.6mm by 0.35mm` in the strain formula: rewritten as a ratio.
  - `load-across-layers` misfire on a load stated on the curved cradle face: loads dropped.
  - A wire hole at z = 1.3mm instead of 15.8mm: found in the `xz:0` section and by measure; `.at().on(datum)` silently misplaces, so it became `.on(datum, offset=)`.
  - The rest were additions: flat-wall gap ports, checks, a wire channel, a datum seat port, the 16mm lug, the span check.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, reviewing-a-design. `working-to-a-standard` was read by name but is not listed.
- **Matches the conventional design:** yes. It has four cradles in a row, a lid recessed into the walls with in-plane snap arms, series contact strips with spring pockets at the - ends, and one wire hole. Two things are not modelled: the springs (aicad has none, so they are pockets for them) and a 2 x 2 layout, which is an alternative I named but did not model.

## Design

Pieces:
- **Case** (fdm, PETG): 61 x 68 x 20.2mm, floor on the bed with a 0.5mm chamfer. It is one pocket cut from the top, not a Shell. It has four 14.8mm cradles (cell 14.5mm + the project's 0.3mm clearance) with 1.6mm dividers, walls 2mm and end walls 5mm. It has four spring pockets 3mm deep, shallow strip recesses with 45deg roofs, a V wire groove, two vertical wire channels and one 4mm wire hole through the -x wall. It also has four V grooves for the lid's beads and a thumb notch at +x. The lid sits on the dividers' tops (a Datum port, `lid_seat`).
- **Lid** (fdm, PETG): printed outside face down. It has four in-plane snap arms formed by slits in its plate. Each arm is 20mm long, tapers 2.4 to 1.6mm and has a 1.2mm root fillet, with a 0.6mm 45deg bead at its tip. There are four ribs over the cells and a 16mm finger lug at one end. The joint turns it over onto the case.
- **Cell x 4** (process none, `alkaline_aa`, defined in project.toml): the AA envelope, 14.5 x 50.5mm. They rest in the cradles, + end on a flat plate and - end on a spring.
- **Strip x 5** (none, steel): 0.4mm contact strips, three bridges and two terminals.

Options considered:
- **Cell layout:** four in a row (chosen) against a 2 x 2 block, not modelled. The row puts both chain ends on one wall, so one hole serves both wires.
- **Lid retention:** snap arms with beads in V grooves (chosen) against a rigid lid pressed in by crush beads (`options/battery_box_friction.py`). `aicad compare parts/battery_box.py --option "friction options/battery_box_friction.py"` gives:
  - Snap: ok, 143.523g, 11 parts, 56/56 checks.
  - Press fit: FAILED, 144.294g, 51/52 checks. The failure is no_interference(lid, case), because a 0.15mm squeeze is an overlap the model reports and a printer's ±0.2mm cannot hold.
  - The press-fit file sits in `options/`, not `parts/`, so `aicad test` stays green.
- **Not modelled:** a sliding lid, a screwed lid and a hinged lid are not "snap on, no tools".

Departures:
- No load is stated on any port: the box is free-standing and the cells weigh 92g.
- The lid has up to 0.25mm of play in its plane.
- The lid's slit edges and lug are not bed-chamfered; the slit edges would pinch the 1.6mm arm tip.
- The spring pockets are allowed flat bridges rather than pointed, because pointing them would collide with the wire groove.
- The wire route from a solder lug up the channel, the springs, the cell nub and the arms' insertion deflection are not modelled. The strain is a formula in a check().
- The cells' fit in a printed channel (about 0.2mm under size) needs a test print.
- The constants are named in the code: `CELL_D`, `CELL_L` (IEC 60086-2 R6 maximum, from memory), `PLUS_LEFT`, `SPRING_POCKET`, `PLATE_POCKET`.

## Check items

- `designing-an-object/intake`: **holds**. The docstring Intake marks each line given or assumed: purpose, 4 AA, series ~6V, lid by hand, wire hole, no rattle, fdm PETG; assumed are alkaline cells, 22 AWG wire, a row layout and the contact-strip layout.
- `designing-an-object/options`: **holds** for the lid. Two structures are modelled and compared (`aicad compare`, numbers in the Design section and the docstring). The 2 x 2 layout is named in the docstring but not modelled, so that part is not met.
- `designing-an-object/pieces`: **holds**. Case, Lid, 4 Cells and 5 Strips, each with a process and material (`aicad inspect`); BatteryBox places them with `joint()` and `.at()`.
- `designing-an-object/loads`: **holds** (free-standing, none stated). The cells' weight rests on the cradles and the lid on the dividers, and a lid resting on its box needs none. `aicad inspect` shows no load-bearing port, and there is no load-unsupported warning. A `load="down"` on the curved cradle face raised `load-across-layers` four times (measured 0deg) although the floor under it is solid to the bed, so the cradle ports state no load.
- `designing-an-object/skills-answered`: **holds**. This list covers all three skills' items.
- `designing-an-object/checks-pass`: **holds**. 56/56, and the only warnings are the four narrowly allowed 8mm bridges.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The departures are listed above and in the docstring.
- `designing-for-fdm/orientation`: **holds**. The docstring says the case floor is on the bed (default +z, a 61 x 68mm face, no support) and the lid is printed outside face down.
- `designing-for-fdm/layers`: **holds**. The arms lie in the layers' plane and bend along them (strip of the plate between a slit and the edge; `out/lid-top.png`). There is no load-across-layers warning because no loads are stated.
- `designing-for-fdm/bed-face`: **holds**. `out/case-bottom.png` and `out/lid-bottom.png` show a flat face, and `bbox(battery_box.case)` min z = 0 with nothing below it.
- `designing-for-fdm/overhangs`: **holds**. The only overhang warnings are the four allowed spring-pocket bridges; the other roofs (strip recesses, wire groove, beads) are 45deg.
- `designing-for-fdm/round-tops`: **holds**. `measure battery_box.case.wire_hole.side.diameter` = 4mm, with a check that it is ≤5mm. The cradles are cut from above, so they have no round underside.
- `designing-for-fdm/bridges`: **holds**. Four 8mm flat roofs, each `allow("potential-overhang", on=<pocket>)` with the span in the reason, plus the check "spring pockets' flat roofs are bridges of 10mm or less".
- `designing-for-fdm/walls`: **holds**. `min_wall()` passes on case and lid, with no thin-wall warning; measured walls are under Measurements.
- `designing-for-fdm/hollow`: **holds**. A recess and four cradles are cut down from the top with a 2mm solid floor, not a Shell.
- `designing-for-fdm/corners`: **holds**. The load path is the 92g of cells on the floor under the R7.4 cradle arcs, and the arm roots carry R1.2. The cavity's square inner corners carry no load.
- `designing-for-fdm/flex`: **holds**. The arms flex in the bed's plane, taper 2.4 to 1.6mm (`snap arm tapers` check), have a root fillet of 1.2mm = half the root width (`measure battery_box.lid.slit_pp.side[5].diameter` = 2.4mm), and are PETG. Strain is 0.32% against the 0.8% allowed.
- `designing-for-fdm/bed-chamfer`: **holds**. `Chamfer(0.5mm)` on `case.body.bottom` and `lid.plate.bottom`; the slits' edges and the lug are not chamfered, and the docstring says why.
- `designing-for-fdm/standard`: **not applicable**. No part is made to a published standard. The AA envelope is the bought cell's, named as constants with its IEC 60086-2 R6 source.
- `reviewing-a-design/intake`: **holds**. The docstring is re-read against the user's words in its Review item 1. The compared alternative (pressed beads) is one "snap on" leaves open. The AA size names IEC 60086-2 R6, from memory because the catalog has no battery (see Friction).
- `reviewing-a-design/views`: **holds**.
  - Iso and front of the whole.
  - `xz:0` through the wire hole, lid seat and lug over its notch.
  - `xz:24.6` through cell 4's terminal.
  - `xz:-8.2` through cell 2.
  - `yz:20` through the beads in their grooves.
  - `yz:0` through dividers, cells and ribs.
  - `xy:19` through the lid's plane, arms and grooves.
  - The lid and case in their print poses.
  - File names are under Renders.
- `reviewing-a-design/sizes`: **holds**. Measured, not from `min_wall()`:
  - `distance(battery_box.case.channel_3.side[0], battery_box.case.body.back)` = 2mm.
  - `distance(battery_box.case.groove_0p.side[0], battery_box.case.body.back)` = 1.55mm.
  - `distance(battery_box.case.spring_l1.side[1], battery_box.case.body.left)` = 2mm.
  - `distance(battery_box.case.plate_l0.side[1], battery_box.case.body.left)` = 4.4mm.
  - `distance(battery_box.case.wire_hole.side, battery_box.case.body.top)` = 2.4mm.
  - `distance(battery_box.case.wire_hole.side, battery_box.case.slot_l0.side[2])` = 1.91mm.
  - `distance(battery_box.case.wire_groove.side[0], battery_box.case.slot_l0.side[2])` = 1.34mm.
  - `distance(battery_box.case.channel_1.side[0], battery_box.case.channel_2.side[2])` = 1.6mm.
  - `distance(battery_box.lid.slit_pp.side[4], battery_box.lid.plate.back)` = 1.6mm.
  - `distance(battery_box.lid.slit_pp.side[1], battery_box.lid.plate.right)` = 1.25mm.
- `reviewing-a-design/evidence`: **holds**. Each item above names its evidence.
  - No fastener exists: the lid is held by snaps.
  - Bought parts (cells, strips, wire) are named in the bill of materials.
  - The checks that compare params are limited to snap strain, taper, fillet and length, the wire hole, and the bridge span, each with its rule in its name.
  - The rest measure the model.
- `reviewing-a-design/break-checks`: **holds**. Each check was broken with `-o` and failed:
  - `battery_box.lid.length=52mm` fails `no_interference(lid, case)`, 134.6mm³.
  - `battery_box.cell_0.d=15mm` fails 2 interferences and rib 1's gap.
  - `battery_box.cell_0.d=13mm` fails both wall gaps (0.90mm) and the rib gap.
  - `battery_box.lid.rib_h=2mm` fails 8 checks; `rib_h=0.5mm` fails 4 rib gaps.
  - `battery_box.cell_1.l=49mm` fails the + end gap (1.7mm).
  - `battery_box.cell_0.l=47mm` fails the spring gap; `cell_0.l=51.5mm` fails 2 interferences.
  - `battery_box.lid.catch=0.4mm` fails the 4 bead gaps.
  - `battery_box.catch=1.2mm` fails the strain.
  - `battery_box.lid.tip_t=2.2mm` fails the taper; `lid.root_r=0.8mm` fails the fillet; `lid.root_x=14mm` fails the length and the strain.
  - `battery_box.case.wall=0.8mm` fails `min_wall`.
  - `battery_box.case.hole=3mm` fails the two-wire check; `hole=5.6mm` fails the round-top rule and `min_wall`.
  - `battery_box.strip_b_l12.span=40mm` fails the strip's interference.
  - The series check failed on a scratch file with a cell turned round (deleted).
- `reviewing-a-design/objections`: **holds**. The life is walked in the docstring's Review item 6.
  - Cells: the cradles are open to the rim (`bbox(battery_box.case.channel_0.side)` runs z 2 to 18.8mm, over the dividers' tops at 17.8mm), so cells drop in and lift out.
  - Lid: a lug (x 24.85 to 28.25, z 17.8 to 20.2mm) stands over a 16.4 x 3.1mm notch 5.4mm deep, so a fingertip lifts it; the beads hook 0.07mm under their roofs (`distance(battery_box.lid.hook_pp, battery_box.case.catch_0p)` = 0.0707mm).
  - Arm strain is 0.32%.
  - Rattle gaps are 0.15mm across, 0.2mm along, 0.2mm under the ribs and 0.25mm of lid play.
  - Printed-hole undersize and a test print are still due.

## Measurements

- Overall size: `aicad measure parts/battery_box.py "bbox(battery_box)" --root <project>` gives 61 x 68 x 20.2mm. The cells decide it, as the user gave no size.
- Four cells: `bbox(battery_box.cell_0)` through `cell_3` are each 50.5 x 14.5 x 14.5mm, at y = -24.6, -8.2, 8.2, 24.6.
- Six volts: the check "four cells in series: each strip joins a + end to a - end, so 4 x 1.5V = 6V (about 6V)" passes, and fails with a cell turned round.
- Wire hole: `battery_box.case.wire_hole.side.diameter` = 4mm, centre (-29, 0, 15.8)mm, for two 1.7mm wires; the check fails at 3mm.
- Lid snaps and holds: `distance(battery_box.lid.hook_pp, battery_box.case.catch_0p)` = 0.0707mm; `distance(battery_box.lid.hook_mm, battery_box.case.catch_1m)` = 0.0707mm.
- Nothing rattles:
  - `distance(battery_box.cell_0.side, battery_box.case.wall_0p)` = 0.15152mm, and `wall_0m` = 0.15152mm.
  - `distance(battery_box.cell_0.left_end, battery_box.strip_t_l0.inner)` = 0.2mm; the spring end is 0.7mm from its strip.
  - `distance(battery_box.lid.rib_face_0, battery_box.cell_0.side)` = 0.2mm.
- Masses: case 40.273g, lid 10.024g, whole 143.523g.

## Friction

- Wanted: a hole centred at (u, v) on a datum frame. Had to write: `Sketch.circle(r).on(frame, offset=(u, v))`; my first `.at(0, z).on(frame)` built silently with the hole near z = 1.3mm. Fix: refuse `.at()` before `.on()`, or say in the README that `.at()` is for the default plane only.
- Wanted: a cut running along a frame's normal. Had to write: `normal="-x"` to cut toward +x, because `cut=True` runs against n. Only `aicad inspect` says "cuts along -x, against its plane's n". Fix: say so in the README and `aicad help features`.
- Wanted: a battery's size from the catalog, as the reviewing-a-design skill demands for bought parts. Had to write: IEC 60086-2 R6 values from memory as named constants; `aicad catalog AA` and `battery` find nothing. Fix: catalog AA/AAA/18650 cells, or a skill line saying how to cite a bought part the catalog lacks.
- Wanted: `load="down"` on a cradle where a cell rests. Had to write: no load. A load on a curved cradle face raised `load-across-layers` (measured 0deg, to be fixed by "print on its side") although the floor under it is solid to the bed, and it dragged in `mounting-and-bracing`. Fix: read a curved face's column-in-compression, or document that curved faces cannot carry a stated load.
- Wanted: `1.5 * t * y / L**2` for snap strain. Had to write: `1.5 * (t / L) * (y / L)`. The error message pointed straight at the fix; a ready `strain()` helper or a note in `designing-for-fdm` would save the step.
- Wanted: a break test on a module constant (`PLUS_LEFT`) through `-o`. Had to write: a scratch file that edits the constant, then deleted it. Fix: `-o` could take a plain list/bool attribute.
- Wanted: a standalone `aicad build parts/battery_box.py:Lid` with no warning when ribs stand on the face the lid seats by. Had to write: the seat port on a `Datum.offset` instead of a face, otherwise `port-obstructed` fires standalone (silent in the assembly). Fix: the lint could read a face whose only blockers are its own ribs as a seat, or the skill could suggest a datum seat.
- Wanted: to port the groove's upper flank and a bead's lower flank on a path-drawn feature. Had to write: guessed `side[1]` and `side[0]` from the segment order, and confirmed with `distance()` = 0.07mm; `side[3]` of a cut can be "consumed". Fix: the docs could say that cut-feature faces named by drawing order survive only where material was removed.
- Wanted: to show a lid's snap-in and a cell's rock-in as a path. Had to write: a formula check for strain and an argued path; aicad has no insertion-path or flex view. Fix: a swept-envelope or a deflected-pose render for snaps.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/battery_box-1/project/out/battery_box-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/battery_box-1/project/out/battery_box-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/battery_box-1/project/out/battery_box-iso-section-xz.png` (wire hole, lid seat, lug over notch)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/battery_box-1/project/out/battery_box-iso-section-xz-24.6mm.png` (cell 4's terminal)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/battery_box-1/project/out/battery_box-iso-section-xz-m8.2mm.png` (cell 2)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/battery_box-1/project/out/battery_box-iso-section-yz-20mm.png` (beads in grooves)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/battery_box-1/project/out/battery_box-iso-section-yz.png` (dividers, cells, ribs)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/battery_box-1/project/out/battery_box-top-section-xy-19mm.png` (lid plane, arms, grooves)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/battery_box-1/project/out/lid-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/battery_box-1/project/out/lid-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/battery_box-1/project/out/lid-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/battery_box-1/project/out/case-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/battery_box-1/project/out/case-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/battery_box-1/project/out/compare/compare.png` and `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/battery_box-1/project/out/compare/compare.md`

Source files: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/battery_box-1/project/parts/battery_box.py` and `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/battery_box-1/project/options/battery_box_friction.py` (the compared option, kept out of `parts/`).