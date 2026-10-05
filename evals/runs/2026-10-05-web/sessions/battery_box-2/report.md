# Battery box, 4 x AA in series (session battery_box-2): FDM, PETG

## Result

- **Builds:** yes. No error, no warning, no `deprecated` diagnostic. `aicad test` on the project: "ok — 1 part passed".
- **Checks passing:** 56/56. They cover:
  - `min_wall()` on the case and the lid.
  - Snap beam: strain 1.48% against PETG's 3%, beam length of at least 5 times its thickness, tip thickness, root fillet.
  - Case sizes: cavity length, cradle width, ridge width, wall left behind the wire groove and behind the snap grooves, wire hole width.
  - `no_interference` of lid, case and strips, and of case, lid and each cell.
  - 33 `gap()` checks for "nothing rattles":
    - Each cell touches its strip or spring at both ends.
    - Each lid pad touches its cell's top.
    - Each cell lies in its cradle.
    - Each snap's retaining face touches its groove's upper face.
    - The lip rails stand 0.2 to 0.3mm off the inner walls.
  - A spring stays squeezed with the shortest cell (49.5mm).
- **Warnings:** none, and no `allow()` anywhere.
- **Edit->build cycles:** 13. Each failure and how I found the fix:
  1. Inline datum for the wire hole. The error said to assign it first.
  2. A 0.15mm web between the wire groove and the cradle ends, and a rim overlap between lid and case of 0.55mm³. The `thin-wall` warnings and the failing `no_interference` named the faces. I redesigned the end wall and added a rim chamfer.
  3. A list of `Chamfer` features was refused (`bad-feature-args`). I assigned each one.
  4. Area-quantity errors in two `check()`s ("cannot multiply 7.4mm by 7.4mm"). I divided by `mm` and used floats.
  5. `min_wall` failed on the wire-groove web. I made the end wall 4.5mm, then 4.6mm because 4.5 failed on rounding.
  6. Duplicate port and feature names, twice (`cradle_0`, `pad_0`). The error says ports and features share one namespace.
  7. `load-across-layers` fired on cradle ports with `load="down"` (see Friction). I removed the loads.
  8. A class attribute named like a port (`cavity_face`) gave "gap a: expected a face".
  9. Root fillet raised from 0.8 to 1.0mm and rim chamfer from 0.6 to 0.8mm, to meet the "1mm or more" corners item.
  10. The other cycles were refactors and keyed faces for the new `gap()` checks. They built clean.
  - One extra probe part (deleted) found that `Extrude(cut=True)` cuts against the datum's normal.
- **Skills the final build lists:** `designing-an-object`, `designing-for-fdm`.
- **Matches the conventional design:** partially. The case, lid and snaps are conventional:
  - Four side-by-side AA cradles, springs on the minus ends, link and terminal strips, leads out of one end.
  - A snap lid in PETG.
  - The cavity is 57.0mm long; the Pro Power F007A flat 4xAA holder is 57.8mm long.
  - Short of that:
    - **Language:** aicad cannot model a coil spring's compression or bent sheet-metal contacts. The springs are solid cylinders at working length (so their mass is overstated), and the strips are flat plates without bends or solder tabs.
    - **Guidance:** no skill covers battery holders. `housing-electronics` is for boards and was not listed, so the cell cradles, contact pockets and wire routing are my own design.
    - **Author:** wire routing (a groove behind the strips, a slot at each terminal, one hole) is my invention. Bought holders usually mould a shallow channel.

## Design

**Pieces (15)**
- `Case` (fdm, PETG): the cavity is one pocket cut down to the ridge level (7mm above the bed). Under it are four half-round cradles of 14.8mm diameter (`fit(14.5mm, "clearance")`) at a 15.5mm pitch. Both end walls have open-top strip pockets. The -x end wall has a wire groove behind the pockets, a slot at each terminal and one 3.2mm hole. Each long wall has a V groove for a snap hook. Floor on the bed, 0.5mm bed chamfer.
- `Lid` (fdm, PETG): printed plate down. It has two lip rails, four pads that touch the cell tops, and two 20mm-wide cantilever snaps outside the long walls. It sits on the case rim (`joint(case.rim, lid.seat)`) and is held by the hooks in the grooves. The beams taper from 1.6mm to 1.2mm with a 1.0mm root fillet.
- 4 x `AaCell` (process none, material `alkaline_cell`), 4 x `Spring` and 5 x `Strip` (process none, material `nickel_steel`). They are placed with `.at()` and held by the cradles, pockets and end walls.
- Wiring: the cells alternate, with a spring on each minus end. Link strips join cells 0-1 and 2-3 at +x and cell 1-2 at -x. Terminals for cell 0's plus and cell 3's minus are both at the -x end, so one hole serves both leads.

**Options considered**
- Chosen: external cantilever snaps with V grooves, plus lip rails (option 1).
- Friction lip with no snaps, in `options/friction_lid.py` (option 2).
- Sliding lid, not modelled (option 3).
- `aicad compare parts/battery_box.py --option "friction options/friction_lid.py"` gave:
  - Chosen: 66.2 x 70.8 x 19mm, 154.1g, 56/56 checks.
  - Friction: 66.2 x 66.8 x 19mm, 152.5g, 48/50 checks, failing the lip-gap rule (0.1mm against 0.2 to 0.3mm).
- I chose the snap lid because the user asked for a snap and it holds the lid with no gap to the rim. The friction lid has only the lip.

**Where the design departs from a skill's convention**
- `housing-electronics` is not listed (no board). The lid is held by snaps, not screws into inserts, and the wire hole is a plain round hole sized from two leads.
- The lip is two rails along the long walls, not a ring, because a ring's ends would land on the cell tops.
- No `load=` is stated. The box is free-standing and the lid rests on its rim. `load="up"` on the floor and `load="down"` on the cradles both fired `load-across-layers` (see Friction).
- Sources:
  - AA size: ANSI C18.1M, 14.5 x 50.5mm maximum (https://en.wikipedia.org/wiki/AA_battery).
  - Lead size: UL1007 24 AWG, 1.45mm (https://www.remingtonindustries.com/hook-up-wire/).
  - PETG allowable snap strain 3 to 5%, and the strain formula 1.5·t·Y/L² (https://filamentfeed.com/article/snap-fit-design-3d-printing-guide-june-2026).
  - Flat 4xAA holder size, 57.8mm long (Pro Power F007A on cpc.farnell.com, found by search).
  - Spring free length, spring diameter and strip thickness are assumed.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake lists purpose, contents, lid, wires, rattle, plain or fancy, process and sizes, each marked given or assumed.
- `designing-an-object/options`: **holds**. Three options are listed, with the `aicad compare` numbers above. Both structures are modelled, the second in `options/friction_lid.py`; the sheet is `out/compare/compare.md`.
- `designing-an-object/pieces`: **holds**. Case and Lid are fdm/PETG from `project.toml`. Cells, springs and strips are `process = "none"`. The `BatteryBox` Assembly places them with `.at()` and `joint(self.case.rim, self.lid.seat)`.
- `designing-an-object/loads`: **holds**, free-standing with none stated. The lid on its rim needs none. There is no `load-unsupported` or `load-unstated` warning. The cells' weight on the cradles is not stated, as explained in the docstring and Friction.
- `designing-an-object/skills-answered`: **holds**. This section answers all 20 items.
- `designing-an-object/checks-pass`: **holds**. The build is ok with 56/56 checks, no warnings and no `allow()`; `aicad test` passes.
- `designing-an-object/measured`: **holds**. The user gave no sizes. What they did say (four cells, a wire hole, nothing rattles) is measured below.
- `designing-an-object/explained`: **holds**. The docstring's "Departures" list and this report's Design section give the departures and the reasons.
- `designing-for-fdm/orientation`: **holds**. The docstring's "Print" paragraph:
  - The case has its floor on the bed, open side up.
  - The lid is plate down, with the beams standing up.
  - The parts are modelled that way, and the default `print_direction` is +z.
- `designing-for-fdm/layers`: **holds**. Each beam bends sideways in y, in the layers' plane. The build has no `load-across-layers` warning.
- `designing-for-fdm/bed-face`: **holds**. The case's flat floor is 66.2 x 66.8mm. `aicad measure ... "bbox(battery_box.case)"` shows min z = 0 with nothing below. The lid plate is flat, 66.2 x 70.8mm. Render: `out/battery_box-bottom.png`.
- `designing-for-fdm/overhangs`: **holds**. There is no `potential-overhang` warning and no `allow()`. The hook's retaining face is 40.6° from vertical (rise 1.4 over depth 1.2). The wire groove roof drops 1.7 over a 1.6 run. The V groove's roof follows the hook's retaining face.
- `designing-for-fdm/round-tops`: **holds**. The only hole is the 3.2mm wire hole, which is under 5mm. `aicad measure parts/battery_box.py "battery_box.case.wire_hole.side.diameter"` = 3.2mm.
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof: the strip pockets and tab slots open to the top, and the groove roofs and hook faces are sloped.
- `designing-for-fdm/walls`: **holds**. `min_wall()` passes on the case and the lid, and there is no `thin-wall` warning. The designed minimums are:
  - 1.2mm beam tip.
  - 1.3mm of wall behind the wire groove.
  - 1.5mm ridge top between cradles.
  - 2.4mm side walls, 2.0mm floor and lid.
  - The end walls are 4.6mm but hollowed by pockets and the groove, so they are not strictly uniform.
- `designing-for-fdm/hollow`: **holds**. `self.cavity = Extrude(Sketch.rect(...).on(self.rim_plane), self.top - ridge, cut=True)` stops 7mm above the bed, and there is no Shell. The cradles are cut below it.
- `designing-for-fdm/corners`: **holds**. The snap beam's root fillet is `ROOT_R` = 1.0mm, checked by "the root fillet is 1mm or more (typical)...". No other load path has an inside corner.
- `designing-for-fdm/flex`: **holds**.
  - The beams flex in the bed's plane and taper from 1.6mm to 1.2mm (check "the beam's tip is at least min_wall (1.2mm) thick").
  - Root fillet is 1.0mm; the material is PETG.
  - Strain check: "snap beam strain 1.5*t*Y/L^2 = 0.015 is under PETG's allowable 3%" (Y = 0.8mm, L = 11.4mm).
- `designing-for-fdm/bed-chamfer`: **holds**. `Chamfer(0.5 * mm, edges_of=self.body.start)` on the case and `edges_of=self.plate.start` on the lid.
- `designing-for-fdm/standard`: **not applicable**. The box is not made to a standard. The AA cell sizes it holds come from ANSI C18.1M as the named constants `CELL_D` and `CELL_L`, with the source beside them.

## Measurements

- Four AA cells fit, each 14.5 x 50.5mm (the maximum size):
  - `aicad measure parts/battery_box.py "bbox(battery_box.cell_0)"` gives size 50.5 x 14.5 x 14.5mm.
  - `"bbox(battery_box.case.cavity)"` gives 57 x 62 x 10mm, which is four 15.5mm rows by 57mm.
  - `"distance(battery_box.cell_0.side, battery_box.cell_1.side)"` = 1mm.
- Cradle width: `"battery_box.case.cradle_0.side.diameter"` = 14.8mm. A cell has 0.15mm of play on each side.
- Nothing rattles:
  - End to end: every cell, spring and strip pair measures 0mm, for example `"distance(battery_box.cell_0.minus_end, battery_box.strip_term0.cavity_face)"` = 0mm. The spring's extra travel covers a 49.5mm cell.
  - Up: `"distance(battery_box.lid.contact_0, battery_box.cell_0.side)"` = 0mm.
  - Cradle: `"distance(battery_box.case.seat_0, battery_box.cell_0.side)"` = 0mm.
  - Snap: `"distance(battery_box.lid.hook_p, battery_box.case.groove_p)"` = 0mm; `hook_n` / `groove_n` = 0mm.
  - Lip rail: `"distance(battery_box.lid.lip_p, battery_box.case.inside_p)"` = 0.2mm; `lip_n` / `inside_n` = 0.2mm.
- A hole for the two wires: `"battery_box.case.wire_hole.side.diameter"` = 3.2mm. One hole takes two 1.45mm leads side by side. The groove behind it measures 1.6 x 49.5 x 3.2mm.
- About 6V: four cells at 1.5V each in series (docstring). The topology is modelled by the strips: 3 links and 2 terminals. aicad does not measure electrical connectivity.
- Whole box: `"bbox(battery_box)"` = 66.2 x 70.8 x 19mm; `"mass(battery_box)"` = 154.1g, of which each cell is 23.3g.

## Friction

- Wanted: to state the cells' weight on the cradles (the box carries something). Had to write: no `load=` at all and a docstring note. `load="down"` on the cradle's curved face fired `load-across-layers` four times ("pulls the layers apart") and added `mounting-and-bracing`, although the force presses toward the bed on a solid column. Fix: the lint should accept a curved face over a solid column, or the skill should say what to do for a payload on a curved seat.
- Wanted: to state "up" on the floor of a free-standing printed box, as `decisions.md` recommends ("the walls' bottom edges... `"up"`"). Had to write: nothing. On an fdm part printed upright it fired `load-across-layers`. Fix: the decision text should say not to for fdm parts, or the lint should exempt a face on the bed.
- Wanted: a coil spring and a bent contact strip. Had to write: a solid cylinder at working length and a flat plate. Fix: no lasting need; a "spring" envelope or a note in `fitting-parts` that preload is checked with `gap()` would help.
- Wanted: to know which way `Extrude(cut=True)` cuts from a datum. Had to write: a probe part. Fix: one line in `aicad help features` ("a cut runs against the plane's n").
- Wanted: the PETG allowable snap strain from a skill. Had to write: 3% from a web article. `designing-for-fdm/numbers.md` gives PLA (0.5 to 0.8%) and nylon (3 to 4.5%) only, and the skill lists PETG as the snap material. Fix: add a PETG row.
- Wanted: the snap hook geometry for a box lid, and where the lid's beams go. The skill gives only a beam-in-plane rule. Had to write: my own groove, a hook with a 40.6° retaining face, and a chamfer on the rim edge so the beam's root fillet clears the wall. Fix: a lid-snap example in `designing-for-fdm`.
- Wanted: a battery-holder reference (coil-spring free length and diameter, strip thickness). Looked for: Keystone and Pro Power datasheets. Not found: spring free length, spring diameter, strip thickness. So they are assumed and marked in the BOM.
- Wanted: a lid retention force or snap-off check. Not found in the public docs; the 40.6° retaining face is easy to open by hand but I did not compute the force.
- Wanted: `Strip` port names that differ per instance. Had to write: two subclasses, `Strip` and `MinusEndStrip` (a port name colliding with a class attribute gave a confusing error). Fix: let `port()` take a conditional face, or word that error better.
- Wanted: to check nominal and worst-case stack-up (tolerance stacks of cell, spring and cradle). Had to write: nominal contacts at the largest cell, plus a spring-travel `check()`. Fix: aicad has no tolerance check.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-2/project/out/battery_box-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-2/project/out/battery_box-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-2/project/out/battery_box-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-2/project/out/battery_box-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-2/project/out/battery_box-iso-section-yz.png` (through the snap hooks and grooves, across all four cradles)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-2/project/out/battery_box-iso-section-xz-m7.75mm.png` (through a cell row: cell, spring, strips, pockets)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-2/project/out/battery_box-iso-section-xz.png` (through the wire hole)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-2/project/out/battery_box-iso-section-xy-4.6mm.png` (the wire groove, tab slots and hole)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-2/project/out/battery_box-iso-section-xy-9.25mm.png` (cell mid-height: cells, springs, strips)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-2/project/out/case-iso.png` and `case-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-2/project/out/lid-iso.png` and `lid-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-2/project/out/compare/compare.png` and `compare.md`

Project files: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-2/project/parts/battery_box.py`, `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-2/project/options/friction_lid.py` (option 2, kept out of `parts/`), `project.toml` and `.gitignore`.