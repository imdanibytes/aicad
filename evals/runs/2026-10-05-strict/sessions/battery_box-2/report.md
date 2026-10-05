# Battery box (session battery_box-2): FDM, PETG

Shorthand below: `aicad measure F "<expr>"` means `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/battery_box-2/bin/aicad measure parts/battery_box.py "<expr>" --root /Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/battery_box-2/project`. Project root: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/battery_box-2/project`.

## Result

- **Builds:** yes. No error, no `deprecated` diagnostic, and `aicad test` passes for both part files.
- **Checks passing:** 49/49 on `parts/battery_box.py`, plus 46/46 on the option file `parts/battery_box_ring.py`. The main part's checks are:
  - `min_wall()` on the case and on the lid.
  - Trough width: 0.2 to 0.5mm over the largest AA.
  - Spring: at least 0.4mm of compression left at the shortest AA, 48.0mm.
  - Wire hole: takes two 1.6mm wires, is round up to 5mm, and clears the ribs' tops.
  - Ribs: reach 2.5mm past the cells' axes and stop below their tops.
  - Snap tongue strain, root fillet, taper and bump flank.
  - `no_interference` for the case, each cell, the lid and each strip.
  - 4 `gap()` checks: the cell to the side wall and rib, the snap legs to the walls.
  - 4 `gap()` checks: each lid pad against its cell's top.
  - 12 `gap()` checks: each cell and spring held between two strips.
  - A series-wiring check (3 links for 4 cells).
  - The groove being deeper than the bump reaches.
- **Warnings:** none in the main build (no `allow()` in the main part).
  - `aicad test --strict` rebuilds each length and angle param 10% larger and smaller. It leaves 2 `check-never-fails` warnings, both explained here:
    - "the wire hole is round up to 5mm across, which prints without a teardrop": the hole is 3.5mm (3.2mm of wires plus the 0.3mm fit clearance). The limit is the printer's 5mm round-top limit, a fact the hole is sized under, and ±10% of any param gives at most 3.82mm.
    - "the wire hole clears the ribs' tops": the hole's lower edge is at 14.25mm and the rib tops at 12mm. The 2.25mm margin is deliberate, so the wires clear the ribs, and no ±10% crosses it.
  - Earlier strict runs flagged 6 other checks. Four were tightened so they now fail at ±10%: the spring preload, the ribs, the strain (tongue 13mm long) and the root fillet (`max(1mm, t/2)`). The cavity-length and groove-wall checks were removed as tautologies, and the 5x-thickness tongue check was removed too.
  - The option file raises 2 `port-obstructed` warnings, allowed on the two measuring ports with a reason.
- **Edit->build cycles:** 20. The failures, and how each was found:
  - A port named `floor` clashed with the `floor` param (`duplicate-name`; the error message gave the fix).
  - `unknown-param` when I passed `cells=` to `Lid` (a plain `int` attribute is not a param; the message said so).
  - `potential-overhang` on the groove and bump flanks. The message said "47.5deg from vertical", so I widened the bases so the flank half-base is at least the depth.
  - `potential-overhang` on the 5 strip pockets' flat roofs. I first allowed them, then replaced the allows with a 50deg taper on the pocket, so the roof slopes.
  - Lid and case overlapped by 3.4mm³. `aicad measure "bbox(...groove)"` showed that a cut on a Datum runs against its n, so the groove went to the wrong side of y.
  - A check raised "cannot multiply 2.4mm by 0.5mm" (no area quantities). I rewrote the strain formula as ratios.
  - `port-obstructed` on the legs' measuring ports pulled in `mounting-and-bracing`. I moved the measurement to the leg's inner face.
  - The strip pockets were 1mm off in z. A face's centroid moves after cuts, which `measure bbox` showed. I switched to `Datum.frame` placement.
  - `Holes.through(datum)` gave `bad-feature-args`, so the wire hole became an `Extrude` cut.
  - Strict-mode edits (4 cycles).
- **Skills the final build lists:** designing-an-object, designing-for-fdm.
- **Matches the conventional design:** yes, with one deviation for the author's own judgement. It is a flat 4xAA holder, as commonly sold:
  - Troughs split by ribs, spring contacts at the negative ends and strips at the positive ends.
  - A snap lid and a wire hole in an end wall.
  - It prints open side up.
  - The deviation is that the contacts and the 3 series link strips are modelled as simple bodies. The solder joints, the cells' button nub and the wires inside the box are not modelled.
  - Where the language limits it, it is stated under Friction.

## Design

Pieces:
- **Case** (FDM, PETG): one printed tub with a 2mm floor and walls and four troughs split by 3 ribs.
  - The ribs are 1.2mm thick and 10mm tall.
  - It has 5 tapered pockets in the end walls that hold the strips flush, a 3.5mm wire hole in the front wall, and a 45deg-flank groove in each side wall for the lid's bumps.
  - A 0.5mm chamfer runs round the bed face.
  - It joins the lid by the rim and joins the cells by contact only. Its `cells_rest` port carries `load="down"`.
- **Lid** (FDM, PETG): a 2.4mm plate printed face down.
  - Two tapered snap tongues (1.6mm at the root, 1.2mm at the tip, 13mm long, 1.0mm root fillet) are cut into the plate in its own plane, so they flex along the layers.
  - A 6mm leg at each tongue tip carries a 0.8mm bump that clicks into the groove.
  - Four 3mm pads press the cells' tops.
  - It is jointed to the case rim by `joint(case.rim, lid.seat)`, which turns it over.
- **Cell** x4 (`process "none"`, material `alkaline`, 2.76g/cm3 in `project.toml`): AA, 14.5 x 50.5mm, lying along y, alternating polarity. They touch the strips and springs and are guided by the ribs.
- **Spring** x4 (`process "none"`, steel): 8mm across, 3mm compressed, 6mm free, at each negative end.
- **Strip** x5 (`process "none"`, steel): three 24mm links between neighbours and two 8mm terminals. They lie in the wall pockets.
- **Wires:** two 22 AWG wires are named in the docstring's bill of materials and not modelled.

Options considered:
1. **Tongue lid (chosen).**
2. **Skirt-ring lid** (`parts/battery_box_ring.py`). The `aicad compare` numbers:

   | | tongue lid | ring lid |
   |---|---|---|
   | size | 66.8 x 57.5 x 21.9mm | 66.8 x 57.5 x 21.9mm |
   | mass | 134.57g | 136.482g |
   | checks | 49/49 | 46/46 |
   | lints | none | 2 allowed |

   The ring's whole skirt wall flexes across the layers, which is why it lost.
3. Sliding lid.
4. Hinged lid.
5. Screws into inserts.
The layout is one row of four against a 2x2 block. The row prints without support and keeps the series links short.

How nothing rattles:
- **Across:** each cell sits in a 14.8mm trough, with 0.15mm to the wall or rib on each side.
- **Up and down:** the lid pads touch each cell's top, a 0mm gap at the largest AA.
- **Along:** each cell is held between its spring and its positive strip.
- A short cell (48.0mm) keeps 0.5mm of spring compression.
- A cell at the low end of the diameter tolerance (13.5mm) has up to 1.3mm of side play, held only by the spring's friction. The docstring says so and suggests foam as an addition.

Departures from a skill's convention:
- **No skirt at the end walls.** The cells' ends reach the walls, so the tongues, bumps and the groove's 0.2mm at each end locate the lid.
- **Strain limit.** The tongue strain check uses PLA's 0.8% as the limit, because the skill gives no PETG number.
- **Pockets.** They are tapered 50deg to avoid an `allow()`. At 0.4mm deep they could equally have been allowed with a reason.

## Check items

- `designing-an-object/intake`: **holds.** The docstring has an Intake block with purpose, load, lid, wires, rattle, plain or fancy, process and material, fixings and bill of materials, each marked given or assumed.
- `designing-an-object/options`: **holds.** The docstring lists 5 options and the layout choice. Both lid structures are modelled, and the why cites `aicad compare parts/battery_box.py --option "ring parts/battery_box_ring.py"` (mass 134.57g against 136.482g, checks 49 against 46, differences listed).
- `designing-an-object/pieces`: **holds.** There are 15 Parts, each with `process` and `material` (FDM and PETG for the case and lid; `process "none"` for the bought-in cells, springs and strips), placed by one `BatteryBox` Assembly (`.at()` and `joint()`).
- `designing-an-object/loads`: **holds.**
  - `case.cells_rest` carries `load="down"` on the floor, where the cells rest (`aicad inspect` shows "load -z (down)").
  - There is no `load-unsupported` warning.
  - The lid rests on its box and states none.
- `designing-an-object/skills-answered`: **holds.** This section answers every item of both skills.
- `designing-an-object/checks-pass`: **holds.**
  - `aicad test` gives 49/49 passed.
  - The build has no warnings and no `allow()` in the main part.
  - The 2 `check-never-fails` strict warnings are explained under Result.
- `designing-an-object/measured`: **holds.** See Measurements.
- `designing-an-object/explained`: **holds.** The docstring has a "Departures from a skill's convention, and why" block, repeated in Design above.
- `designing-for-fdm/orientation`: **holds.**
  - The docstring's "How it prints" section says the case prints open side up on its floor, the largest flat face, with the walls rising along the layers.
  - The lid prints plate down, outside face on the bed, with its tongues in the bed's plane.
  - The default print direction +z applies.
- `designing-for-fdm/layers`: **holds.**
  - The only flexing feature is the snap tongue.
  - It lies in the lid plate's plane, which is the bed's plane, so it flexes along the layers.
  - No `load-across-layers` warning in the build.
  - The orientation text in the docstring is the evidence.
- `designing-for-fdm/bed-face`: **holds.**
  - The case's outer bottom (66.8 x 57.5mm) and the lid's outside face (66.8 x 57.5mm) are flat with nothing below them.
  - `aicad measure F "bbox(battery_box.case)"` gives min z = 0mm, and `"bbox(battery_box.lid.plate)"` gives the plate's bottom at z = 19.5mm in use, which is its z = 0 as printed.
- `designing-for-fdm/overhangs`: **holds.**
  - There is no `potential-overhang` warning and no `allow()`.
  - Pocket roofs slope at 40deg from vertical (50deg taper).
  - The groove flank is 40.6deg and the bump flank 43.3deg from vertical.
  - The checks "a bump flank is 45deg or steeper" and the strict run guard these.
- `designing-for-fdm/round-tops`: **holds.** The only round hole in an upright wall is the 3.5mm wire hole (`aicad measure F "battery_box.case.wires.side.diameter"` = 3.5mm), under 5mm. The `Case.checks()` check "and is round up to 5mm across" covers it.
- `designing-for-fdm/bridges`: **not applicable.** There is no flat roof: pocket roofs are sloped, grooves and bumps have 45deg-class flanks, and the lid's slots are cut through the plate with vertical sides.
- `designing-for-fdm/walls`: **holds.**
  - `min_wall()` passes on the case and the lid, with no `thin-wall` warning.
  - Walls are 2mm, ribs 1.2mm, wall behind a groove 1.4mm, behind a pocket 1.6mm.
  - The tongue tip is 1.2mm (the minimum wall).
- `designing-for-fdm/hollow`: **not applicable.** The case is a `Shell` whose floor is a wall like the others (2mm), with no foot or step below it.
- `designing-for-fdm/corners`: **holds.**
  - The cells' 0.1kg rests over the whole 2mm floor, so there is no load path through an inside corner of the case.
  - The only stressed corner, the snap tongue's root, has a 1.0mm fillet (`root_r`), guarded by the check "root fillet is 1mm or more and half its root thickness or more".
- `designing-for-fdm/flex`: **holds.**
  - The tongue flexes in the bed's plane.
  - It tapers from 1.6mm at the root to 1.2mm at the tip (check "a tongue tapers").
  - Root fillet 1.0mm against the 0.8mm half-thickness.
  - It is PETG.
  - Strain: 1.5 t y / L² = 0.71%, within 0.8% (check in `Lid.checks()`; building with `-o battery_box.lid.bump=0.88mm` makes it FAIL).
- `designing-for-fdm/bed-chamfer`: **holds.** `Chamfer(0.5mm, edges_of=body.bottom)` on the case (`bed_edge`) and `Chamfer(0.5mm, edges_of=plate.bottom)` on the lid.
- `designing-for-fdm/standard`: **not applicable.** The AA's 14.5 x 50.5mm size is a standard dimension the object holds, not a part made to a standard (no thread, flange or bearing). The cell sizes are named constants `AA_D`, `AA_L` and `AA_L_MIN` with IEC 60086-2 and ANSI C18.1M cited in comments.

## Measurements

Given: four AA cells in series (about 6V), a snap lid, a hole for the two wires, nothing rattles.
- **Case:** `aicad measure F "bbox(battery_box.case)"` = 66.8 x 57.5 x 19.5mm. With the lid, `"bbox(battery_box)"` = 66.8 x 57.5 x 21.9mm.
- **Cavity width:** `"distance(battery_box.case.inside_left, battery_box.case.inside_right)"` = 62.8mm (4 troughs of 14.8mm and 3 ribs of 1.2mm).
- **One trough:** `"distance(battery_box.case.inside_left, battery_box.case.rib_0_left)"` = 14.8mm, against 14.5mm for the largest AA.
- **Side play:** `"distance(battery_box.cell_0.side, battery_box.case.inside_left)"` = 0.15mm, and `"distance(battery_box.cell_0.side, battery_box.case.rib_0_left)"` = 0.15mm.
- **Cell size:** `"bbox(battery_box.cell_0)"` = 14.5 x 50.5 x 14.5mm.
- **Cells held down:** `"distance(battery_box.lid.pad_tops, battery_box.cell_2.side)"` = 0mm. The same holds for all 4 cells, checked by `gap(..., at_most=0.2mm)`.
- **Spring stack:** `"distance(battery_box.spring_0.tip, battery_box.strip_back_01.inner)"` = 0mm, and `"distance(battery_box.cell_1.back_end, battery_box.strip_back_01.inner)"` = 0mm. Stack = 50.5mm cell + 3mm spring = 53.5mm = cavity length.
- **Wire hole:** `"battery_box.case.wires.side.diameter"` = 3.5mm, for two 1.6mm wires (a 3.2mm bounding circle). Its centre is at y = -27.75, z = 16mm.
- **Snap:**
  - `"distance(battery_box.lid.leg_a_in, battery_box.case.inside_left)"` = 1.5mm (1.2mm leg plus 0.3mm to the wall).
  - Bump tip at x = -31.9mm and groove floor at x = -32.0mm (`bbox(battery_box.lid.bump_a)` and `bbox(battery_box.case.groove_left)`): 0.1mm clear.
  - Bump y range -3 to 3mm, groove -3.2 to 3.2mm.
  - Bump z-centre 18mm, groove z-centre 18mm.
- **Voltage:** the check "four cells in series: three link strips ... 4 x 1.5V = 6V" holds (3 links, 2 terminals).
- **Mass:** `"mass(battery_box)"` = 134.57g (case 22.4g, lid 13.1g).

## Friction

- Wanted: a catalog entry for an AA cell, its holder spring and a contact strip (`aicad catalog AA` and `catalog battery` match nothing, and only print the M2 bolt and insert constructors). Had to write: `AA_D = 14.5mm`, `AA_L = 50.5mm`, spring and strip dimensions from memory as module constants, citing IEC 60086-2 and ANSI C18.1M without a source in the docs. Fix: a small battery and contacts catalog, or a skill for battery holders.
- Wanted: to place a cell lying along y with `.at()`. Had to write: `Datum.frame(normal="+y")` inside every cell, spring and strip, because `.at()` only turns about z. Fix: a `turn_about` or an axis argument on `.at()`, or a documented "lying part" idiom.
- Wanted: to cut a groove into a side wall from a `Datum.frame`. Had to write: the datum at the far end of the cut, found only after a 3.4mm³ interference and `aicad measure "bbox(...)"`. The direction of a cut (against the sketch's n) is not stated near `Datum.frame` or `Extrude(cut=True)`; the README's enclosure example is the only hint. Fix: one sentence in `aicad help frames` and `aicad help features`.
- Wanted: to put pockets on an end wall by `.on(face, offset)`. Had to write: datums at known coordinates, because the face's own origin moves as earlier cuts remove area from it (the first pocket landed 1mm low). `aicad help frames` says a face's frame is at its centroid but not that cuts shift it. Fix: say so there, and warn when a face is cut more than once.
- Wanted: `Holes(...).through(datum)` for a hole through a wall. Had to write: an `Extrude(Sketch.circle...).on(datum, cut=True)` with depth set to the wall plus 1mm. Fix: accept a `Datum` in `Holes.through`, or report that `bad-feature-args` is about a face reference and that the fix is an `Extrude`.
- Wanted: to measure the clearance of a snap leg to the wall with `gap()`. Had to write: the leg's inner face. A port on the outer face (where the bump stands) raised `port-obstructed`, and allowing it pulled in `mounting-and-bracing` with 7 irrelevant items. The same misfire happened on the option file's measuring ports. Fix: do not run `port-obstructed` on ports that no joint uses, or make the lint skip ports used only by `gap()`.
- Wanted: the PETG strain allowance for a snap. Had to write: PLA's 0.8% as a conservative stand-in, because `designing-for-fdm/numbers.md` gives PLA and nylon only. Fix: add a PETG row.
- Wanted: `1.5 * t * y / L**2` in a `check()`. Had to write: the same as ratios, `1.5 * (t/L) * (y/L)`, because lengths cannot multiply to an area. The error message gave the fix. Fix: none needed, except mention in the checks docs.
- Wanted: to pass the integer attribute `cells` through `Lid(...)`. Had to write: leave it out and keep a fixed 4. A plain `int` is not a param. Fix: an `Int` param type.
- Wanted: strict mode that perturbs every param. Had to write: accept a sampled subset (24 rebuilds of about 60 params, a different subset each run), so a check's `check-never-fails` can appear or vanish between runs (the 45deg bump-flank check did). Fix: perturb every param involved in a check, or print which params were sampled for each check.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/battery_box-2/project/out/battery_box-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/battery_box-2/project/out/battery_box-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/battery_box-2/project/out/battery_box-front-section-xz.png` (the snap legs and bumps seated in the grooves, the pads on the cells, the ribs)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/battery_box-2/project/out/battery_box-iso-section-xz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/battery_box-2/project/out/battery_box-iso-section-yz.png` (through the middle rib and the wire hole)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/battery_box-2/project/out/battery_box-right-section-yz-m24mm.png` (through cell 0: terminal strip, spring, back strip)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/battery_box-2/project/out/battery_box-top-section-xy-9.25mm.png` (through the cells' axes: spring and strip ends)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/battery_box-2/project/out/compare/compare.png` (tongue lid against ring lid)

Part files: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/battery_box-2/project/parts/battery_box.py` (main) and `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/battery_box-2/project/parts/battery_box_ring.py` (option); `project.toml` and `.gitignore` are in the project root.