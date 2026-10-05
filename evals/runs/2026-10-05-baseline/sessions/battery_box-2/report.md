# Battery box (session battery_box-2): FDM, PETG

## Result

- **Builds:** yes. `aicad build parts/battery_box.py`: "ok — 38 checks passed", no error, no warning, no `deprecated` diagnostic. `aicad test` on the project: "ok — 2 parts passed". Those two parts are `battery_box.py` (38 checks) and the friction option `battery_box_friction.py` (32 checks).
- **Checks passing:** 38/38.
  - Case.checks: min_wall, troughs within 0.2mm of a cell, ridge >= 1.2mm, contact bay, solid floor, wire hole size.
  - Lid.checks: min_wall, snap strain, tongue length, taper, root fillet, barb height.
  - BatteryBox.checks (the assembly):
    - no_interference of each cell with the case and the lid, and of the lid with the case.
    - gap() of each cell's two ends to the bay walls (3.5mm).
    - gap() of each cell to the lid's underside.
    - gap() of the lid to the pocket wall at ends A and B.
    - Lid side clearance.
    - Grooves centred on the barbs.
    - 4 x 1.5V = 6V.
- **Warnings:** none.
- **Edit->build cycles:** 12. In order:
  1. `unknown-role`: the body is an Extrude, so its faces are `side["-u"]`, not `left`. I found it from the error text.
  2. `duplicate-name`: the port `ledge` clashed with a param. Renamed.
  3. Build was clean but the section render showed no cell cavity, and an earlier build had thin-wall and overhang warnings. A `cut=True` Extrude on a Datum runs against n, not along it. Fixed by putting the datum at the +x end.
  4. `NameError`: `Box` not imported.
  5. Several failures at once:
     - gap() read 54mm: the cut's `start`/`end` faces were the other way round.
     - "cannot multiply 2.4mm by 0.6mm": no area quantities, so I rewrote the strain formula.
     - A `port-obstructed` warning on the lid's side-face port.
  6. The same warning on the other face: the barbs stand on both long faces.
  7. Lid-to-wall gap measured at the short ends instead. Clean, 37 checks.
  8. `feature-failed` on the lid bed chamfer. Moved it before the cuts and barbs.
  9. Added the `snaps` switch and the friction option, then ran `compare`.
  10. Rattle review: the lid could slide 0.5mm along x in a continuous groove. Changed to two short groove pockets that locate it, and added a check.
  11. Slot width 1.6 to 2.0mm so the tongue root radius is 1mm and meets `corners`. The 38/38 and 32/32 figures were rebuilt after this.
  12. Explicit `process` and `material` on Case and Lid.
- **Skills the final build lists:** designing-an-object, designing-for-fdm.
- **Matches the conventional design:** partially.
  - Matches: four troughs in a row, a contact bay at each end, a wire hole in the end wall, a lid that snaps with no tools, alternating cell orientation for series wiring, PETG, and a floor-down print.
  - Short of it (author): the contacts are bought-in hardware named in the BoM, not modelled, so spring preload is stated but not in the geometry. I could have modelled thin contact parts and did not.
  - Short of it (guidance): the retention is a 45-degree detent, not a hard hook. The only flat-roof alternative needs `allow()`, and the FDM skill has no bridge rule, so I took the printable form.
  - No language limit was hit.

## Design

Pieces (one line each):
- **Case** (fdm, PETG): one tub. Four half-round troughs 14.8mm wide (`fit(14.5mm, "clearance")`) with 1.2mm ridges, cut as one pocket from the top. It has a 3.5mm contact bay at each end of the cells and a lid pocket 2mm deep with a 1.2mm ledge. Two short 45-degree grooves in the pocket's long walls take the lid's barbs. A 3.9mm wire hole through the -x end wall (sized `fit(2*1.8mm, "clearance")`) and a finger notch in the +x rim.
- **Lid** (fdm, PETG): a flat plate 59.4 x 64.7 x 2mm that drops into the pocket flush with the rim. It has two snap tongues cut into its own plate and a finger scallop. It joins the case with `joint(case.lid_seat, lid.seat)`: resting on the ledge, held by the barbs in the grooves.
- **AaCell x4** (process none, material `aa_cell`, defined in project.toml): 14.5 x 50.5mm over the button, 22.95g each. They are placed with `.at()` and alternate with `turn=180deg`. Each cell rests in its trough; the +x and -x ends are 3.5mm from the bay walls.

Wiring: links join 1+ to 2- at end B, 2+ to 3- at end A, and 3+ to 4- at end B. The free terminals, 1- and 4+, are both at end A (-x), where the wire hole is.

Options:
1. Chosen: a drop-in lid with in-plane snap tongues. Each tongue is 18mm long and tapers 1.6 to 1.3mm, with a 1mm root fillet and a 0.6mm barb. They flex in the bed's plane, nothing overhangs, and the lid is a flush plate.
2. Plain drop-in lid held by friction only (`parts/battery_box_friction.py`, modelled). `aicad compare` gives 38/38 checks, 140.147g and no lints for the snap lid, against 32/32, 140.324g and no lints for the friction lid. The snap costs 0.18g and, in features, 2 case Extrudes plus 4 lid Extrudes and 4 lid Chamfers (case Extrude 6 vs 4, lid Extrude 5 vs 1, Chamfer 5 vs 1). The friction lid retains nothing.
3. A vertical hook from the lid under the rim: flexes across the layers. Not built.
4. A dovetail sliding lid: overhanging rails and it needs a stop. Not built.

Departures from a skill's convention:
- **No `load=` anywhere:** the box is free-standing and the lid is a closure.
- **Detent, not hook:** the 45-degree flanks keep the groove free of flat roofs and `allow()`.
- **Not used:** housing-electronics' lid-on-bosses, because there is no board.
- **Lid bed face:** the barbs are flush with it. The outline has a 0.4mm bed chamfer, and the barbs carry their own 0.6mm bed ramp.

## Check items

- `designing-an-object/intake`: **holds**. The docstring of `parts/battery_box.py` has an Intake block, each line marked given or assumed, plus a BoM.
- `designing-an-object/options`: **holds**. The docstring lists four options and the chosen one. The two plausible structures are both modelled. `aicad compare parts/battery_box.py --option "friction parts/battery_box_friction.py"` gave 140.147g and 38/38 against 140.324g and 32/32, with the differences above (sheet at `out/compare/compare.md`).
- `designing-an-object/pieces`: **holds**. Case, Lid and AaCell x4 are each a Part with process and material (inspect: fdm/petg x2, none/aa_cell x4). `BatteryBox` is an Assembly that places them with `.at()` and `joint()`.
- `designing-an-object/loads`: **holds**, as free-standing with none stated. The build has no `load-unsupported`, `load-unstated` or `load-on-brace` warning. The lid is a closure resting on the ledge, so it needs none; no port states `load=`.
- `designing-an-object/skills-answered`: **holds**. Every item of designing-an-object and designing-for-fdm is answered in this section.
- `designing-an-object/checks-pass`: **holds**. 38/38 checks and no warning. `aicad test` passes.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See the departures above and the docstring.
- `designing-for-fdm/orientation`: **holds**. The docstring says the box prints floor down, open side up, and the lid prints outside face down so the tongues lie in the layers. Both are modelled in that pose with the default +z build.
- `designing-for-fdm/layers`: **holds**. The only flexing part is the tongues, which lie in the lid's plate, the bed plane. There is no load-across-layers warning.
- `designing-for-fdm/bed-face`: **holds**.
  - The case floor is a flat 64.7 x 70mm face. `aicad measure parts/battery_box.py "bbox(battery_box.case)"` gives min z 0, so nothing reaches below it.
  - The lid's outside face is flat; the barbs are flush with it.
  - Render: `out/battery_box-bottom.png`.
- `designing-for-fdm/overhangs`: **holds**. No `potential-overhang` warning and no `allow()`. Troughs and ledge face up; groove flanks and barb ramps are 45 degrees (`out/battery_box-right-section-yz-m6mm.png`).
- `designing-for-fdm/round-tops`: **holds**. `aicad measure parts/battery_box.py "battery_box.case.wire_hole.wall.diameter"` gives 3.9mm, under 5mm. The lid scallop and slot ends have vertical axes in the print, so they are not round tops.
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof and no `allow()`. The groove roofs are 45 degrees.
- `designing-for-fdm/walls`: **holds**. `min_wall()` in Case.checks and Lid.checks passes, with no thin-wall warning. Walls are 2.4mm at the rim and 3.6mm below the ledge, the floor 2mm, ridges 1.2mm, tongue tip 1.3mm. The 1.2mm ridge is exactly at min_wall.
- `designing-for-fdm/hollow`: **holds**. The cells' pocket is `self.cells = Extrude(..., cut=True)`, one cut from the top that stops 2mm above the bed. There is no Shell; the check "the floor under the troughs is solid, 2mm or more" passes.
- `designing-for-fdm/corners`: **holds**. There is no load path in the box. The one stressed corner, the snap root, is a 1mm slot end (check "root fillet ... 1mm or more" passes). The trough bottoms are 7.4mm arcs.
- `designing-for-fdm/flex`: **holds**. The tongues are PETG (inspect: petg) and lie in the bed plane. Lid.checks:
  - "root strain 1.5 t y / L^2 under 0.5%": 0.44%.
  - "tapers ... tip not under min_wall": 1.6 to 1.3mm.
  - "length at least 5 times root thickness": 18mm against 8mm.
  - "root fillet at least half its thickness, and 1mm or more": 1mm.
- `designing-for-fdm/bed-chamfer`: **holds**, with one exception. The case has `Chamfer(0.5*mm, edges_of=self.body.start)`; the lid has a 0.4mm chamfer round its outline (`self.bed_edge`). The tongue slots' bed edges are not chamfered (a chamfer on all of them failed with `feature-failed`; see Friction), but the barbs have their own 0.6mm bed ramp.
- `designing-for-fdm/standard`: **not applicable**. The box is not made to a standard. The AA size is the IEC R6 maximum, named as the constants `CELL_D` and `CELL_L`.

## Measurements

- **Four AA cells, 14.5 x 50.5mm:**
  - `aicad measure parts/battery_box.py "bbox(battery_box.cell_0)"` gives size 50.5 x 14.5 x 14.5mm, and mass 22.95g.
  - `aicad measure parts/battery_box.py "bbox(battery_box.case.cells)"` gives the pocket 57.5 x 62.8 x 14.8mm.
  - Cell ends to bay walls: `"distance(battery_box.cell_0.neg_end, battery_box.case.bay_a)"` = 3.5mm, and `"distance(battery_box.cell_1.neg_end, battery_box.case.bay_b)"` = 3.5mm.
  - Sideways, `"distance(battery_box.cell_3.side, battery_box.case.cells.side[wall_right])"` = 0.1515mm.
  - Series, about 6V: four cells in series is 4 x 1.5V = 6.0V. This is stated in the docstring and in the check "four 1.5V cells in series give about 6V".
- **Hole for the two wires:** `aicad measure parts/battery_box.py "battery_box.case.wire_hole.wall.diameter"` = 3.9mm for two 1.8mm wires side by side. `"bbox(battery_box.case.wire_hole)"` shows it through the -x end wall, where the free terminals are.
- **Lid snaps on, no tools:**
  - `"bbox(battery_box.lid.barb_right)"` is x -9 to -3, y 32.15 to 32.95. `"bbox(battery_box.case.groove_right)"` is x -9.1 to -2.9, y 32.6 to 33.2. The barb stands 0.35mm into the groove, and the groove is 0.1mm longer each end.
  - The notch is 14mm wide (`"bbox(battery_box.case.notch)"`) and the scallop is 10mm wide (r=5mm).
- **Nothing rattles:**
  - `"distance(battery_box.cell_0.side, battery_box.lid.seat)"` = 0.2mm.
  - `"distance(battery_box.lid.end_b, battery_box.case.pocket_end)"` = 0.25mm.
  - The cells are preloaded along x by the bought-in springs (stated in the BoM, not modelled). The lid is located by the barbs in the two short grooves.
- **Overall:** `"bbox(battery_box)"` = 64.7 x 70 x 18.7mm. Mass is 140.147g with the cells. Case 38.86g, lid 9.43g.

## Friction

- Wanted: a `Chamfer` on the lid's whole bed face, outline plus tongue slots. Had to write: the chamfer before the slot cuts, outline only. Fix: a `feature-failed` message that says which edge or feature clash broke the chamfer, or an `edges_of` that skips edges that cannot take it.
- Wanted: to cut a trough pocket from a datum along +x. Had to write: the datum at the far end, because `cut=True` runs against n. This took a section render to see, because the build was clean. Fix: say in `aicad help features` or the README that a cut on a Datum runs against n (a cut on a face is documented by example only), and warn when a cut feature removes nothing.
- Wanted: the cut's `start` and `end` faces to be labelled by direction. Had to write: swapped port names found from a 54mm gap reading. Fix: `inspect` should print each role's n for cut Extrudes, not only for solid ones.
- Wanted: a `check` of strain as L**2. Had to write: `1.5 * (t * (y / L)) / L`. Fix: the "no area quantities" error is documented only in the error text; an `x**2` or a `Length**2` quantity would help the many beam and area formulas.
- Wanted: a port on a lid face that carries a barb, for a `gap()` to the pocket wall. Had to write: `gap()` only at the free end faces, and a `check()` of the lid's `gap` param for the sides. Fix: a port that excludes the features that stand on the face, or an option to silence `port-obstructed` for a face used only by gap().
- Wanted: an AA cell from the catalog (`aicad catalog battery`, `AA`: "no catalog item matches"). Had to write: my own `AaCell` Part with IEC R6 numbers and a custom material. Fix: add common cells (AA, AAA, 18650, CR2032) to the catalog with dimensions.
- Wanted: a snap-fit helper (cantilever with barb and groove). Had to write: the slot/tongue/barb/groove geometry by hand, about 40 lines. The `designing-for-fdm` and `fitting-parts` skills mention snaps but give no model. Fix: a `Snap` kit or a worked example in `designing-for-fdm`.
- Wanted: to hold the lid by a hook with a flat catch and allow the groove roof as a bridge. Had to write: 45-degree detent flanks. Fix: a bridge-length rule (the skill says it is M3a's), so a 0.6mm roof can pass without `allow()`.
- Wanted: to put the `mounting-and-bracing` skill aside once a `port-obstructed` lint fired. Observed: the build listed it while the lint was active and dropped it once the lint cleared. Not a problem, but a build's listed skills changing with a lint was unexpected.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/battery_box-2/project/out/battery_box-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/battery_box-2/project/out/battery_box-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/battery_box-2/project/out/battery_box-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/battery_box-2/project/out/battery_box-iso-section-xz.png` (through the wire hole and the finger notch)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/battery_box-2/project/out/battery_box-front-section-xz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/battery_box-2/project/out/battery_box-right-section-yz.png` (through the cells and the lid slots)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/battery_box-2/project/out/battery_box-right-section-yz-m6mm.png` (through the barb in its groove: the snap joint)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/battery_box-2/project/out/battery_box.lid-top.png` (the lid's tongues, slots and scallop, seen from outside)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/battery_box-2/project/out/compare/compare.png` (option 1 against option 2; `compare.md` beside it)