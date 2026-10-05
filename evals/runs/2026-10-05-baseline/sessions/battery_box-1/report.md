# Four-AA battery box (session battery_box-1): fdm, PETG

## Result

- **Builds:** yes. Main part `parts/battery_box.py` (the `BatteryBox` assembly). `aicad test` passes (1 part, 39 checks), and the friction-lid option in `options/friction_box.py` builds too (38/38).
- **Checks passing:** 39/39. They cover:
  - wire hole size;
  - hole takes two wires;
  - pocket sizes;
  - min walls;
  - snap beam strain 0.70%, length, taper and root fillet;
  - cell side gaps (8 `gap()`s, 0.1 to 0.2mm);
  - spring room;
  - lid pad gaps;
  - hook-to-groove lift gap;
  - lid lip gap;
  - `no_interference` for lid/case and for each cell against the case and the lid;
  - series polarity;
  - 4 x 1.5V = 6V;
  - free terminals at the wire-hole end.
- **Warnings:** none. The final build has no warning and no `deprecated` diagnostic.
- **Edit->build cycles:** about 20.
  - Setup mistakes:
    - a name with a minus sign in `self.add` (`bad-feature-args`);
    - a Part made only to read numbers (`bad-feature-args`);
    - area arithmetic on lengths (a failed check).
  - Pockets:
    - rectangular pockets gave `potential-overhang` (fixed with pointed tops);
    - pockets were misplaced by about 1mm because a face's frame follows the face's centroid and every cut shifts it. Found from `no_interference` overlaps of 3.9mm³ and 1.9mm³ between cells and case; fixed with `Datum.frame` at known coordinates.
  - Lid:
    - an end lip on the lid hit the cells' ends (19mm³), so the snaps moved to the long walls;
    - a measuring port on a face the hooks stand on gave `port-obstructed` (fixed by splitting the lip into pieces);
    - the hook/groove `gap` read 0.806mm until I paired the right faces (`inspect` shows normals in the part's own axes, and the lid is flipped in the assembly).
  - Loads, tried and reverted:
    - `load="up"` on the case underside gave `load-across-layers`;
    - a datum floor port with `load="down"` made the build list `mounting-and-bracing`.
  - Last steps: lid pads for vertical play, then the friction option.
- **Skills the final build lists:** designing-an-object, designing-for-fdm.
- **Matches the conventional design:** partially.
  - It has the conventional layout: cells in channels, alternating polarity, contacts at the ends, a wire exit, a snap lid.
  - Short of that:
    - the contacts, series links and wires are bought-in and named in the docstring's bill of materials, so only their pockets are modelled;
    - there are no polarity marks, because I assumed plain (author);
    - lid retention beyond the groove flank is not a calculated pull-off force: aicad has no snap-strength check, only my `check()` of root strain (language).

## Design

**Pieces**
- **Case** (fdm, PETG): an open box, 61.5 x 67.6 x 18mm.
  - Four channels of 14.8mm, three 1.2mm ribs, a 2mm floor, 2.4mm long walls and 3mm end walls.
  - A pointed contact pocket per channel in each end wall.
  - One 4.3mm wire hole in the +x end wall at floor level, under the contacts.
  - Four 45-degree snap grooves, 0.8mm deep, in the long walls.
  - A finger notch in the +y rim.
  - It joins the lid at the rim by `joint(case.rim, lid.seat)`, and the lid rests on it with no load.
- **Lid** (fdm, PETG): a 2mm plate over the rim.
  - A 1.4mm lip on the long walls only.
  - Four pads that stop 0.1mm over the cells.
  - Four tapered snap beams, each freed by a U-slit, with a hook.
- **Cell x 4** (process none, material `alkaline_cell`, defined in `project.toml`): placed with `.at()`, with cells 2 and 4 turned 180 degrees so the polarity alternates (series).

**Options**
1. Cells side by side with a snap lid (chosen).
2. A 2x2 pack. Not modelled: the springs end up mid-box and the series links cross between rows.
3. A friction lid, modelled in `options/friction_box.py`.
   - `aicad compare parts/battery_box.py --option "friction options/friction_box.py"` gives snap 128.26g with 39/39 checks, friction 128.81g with 38/38.
   - Both are 61.5 x 67.6 x 20mm, 6 parts, no lints.
   - The differences are the case's 4 grooves (4 more Extrudes) and the lid's 4 beams and hooks (8 more Extrudes). The friction lid is about 0.5g lighter but has no lift stop.
   - Lids that hold by friction alone drift between loose and jammed, so it is not a snap.
4. A screwed lid. Not modelled, since the user wants no tools.

**No rattle**
- Across: 0.15mm each side of a cell.
- Along: spring contacts press each cell onto a flat tab; the 6.6mm room holds a spring of 9mm free and 4mm solid.
- Up: the lid's pads stop 0.1mm over the cells, and the hooks stop the lid lifting more than 0.1mm.

**Departures from a skill's convention**
- The ribs are 1.2mm (the minimum) so the four cells keep their width.
- No inside corner is on a load path.
- The beam root fillet is exactly half the root thickness.
- No load is stated: the box is free-standing and the cells just rest on its floor.
- housing-electronics and fitting-parts are not listed (no board, no screw), so the wire hole is sized with `fit()` from the wires.

## Check items

**designing-an-object**
- `designing-an-object/intake`: **holds.** The docstring of `parts/battery_box.py` has an Intake block with purpose, load, closure, wires, environment, plain or fancy, and process, each marked given or assumed.
- `designing-an-object/options`: **holds.** The docstring lists four options. The two plausible structures (snap and friction lid) are both modelled, and the why cites the `aicad compare` numbers above.
- `designing-an-object/pieces`: **holds.** Case, Lid and 4 x Cell are separate Parts, each with its process and material (`aicad inspect parts/battery_box.py`); the `BatteryBox` assembly places them.
- `designing-an-object/loads`: **holds.**
  - The box is free-standing and carries only cells resting on its floor, so no load is stated.
  - The lid rests on `case.rim` and needs none.
  - There is no `load-unsupported` or `load-across-layers` warning in the build.
  - A `load="up"` on the underside was tried and reverted (see Friction).
- `designing-an-object/skills-answered`: **holds.** Every item of designing-an-object and designing-for-fdm is on a line in this section.
- `designing-an-object/checks-pass`: **holds.** `aicad build parts/battery_box.py --root <project>` gives "ok — 39 checks passed" and no warnings; `aicad test` gives "ok — 1 part passed".
- `designing-an-object/measured`: **holds.** See Measurements.
- `designing-an-object/explained`: **holds.** Departures are in the docstring and in the Design section above.

**designing-for-fdm**
- `designing-for-fdm/orientation`: **holds.** The docstring says the case prints floor down and the lid plate down (+z, the default), on the largest flat faces. Both parts are modelled that way up.
- `designing-for-fdm/layers`: **holds.**
  - Nothing is loaded across layers: the build has no `load-across-layers` warning.
  - The only flexing part is the snap beam. It bends in y, in the bed's plane, with its strain along x, in the layers. The docstring states this.
- `designing-for-fdm/bed-face`: **holds.**
  - `aicad measure parts/battery_box.py "bbox(battery_box.case)"` gives min z 0mm, so nothing reaches below the 61.5 x 67.6mm floor.
  - `out/battery_box.case-bottom.png` and `out/battery_box.lid-bottom.png` show the bed faces.
  - The lid plate is flat and large.
- `designing-for-fdm/overhangs`: **holds.**
  - The build has no `potential-overhang` warning and no `allow()`.
  - Hook and groove flanks are exactly 45 degrees, the pockets are pointed, and the finger notch is cut down from the rim.
  - The first build had flat pocket roofs and warned; they were replaced by `pointed()` pockets (line `pointed(self.pocket_w, self.pocket_h)`).
- `designing-for-fdm/round-tops`: **holds.**
  - `aicad measure parts/battery_box.py "battery_box.case.wire_hole.side.diameter"` gives 4.3mm, under the 5mm limit.
  - `check("the wire hole is round and up to 5mm across...")` passes.
  - The contact pockets are 6mm wide with a 45-degree point.
- `designing-for-fdm/bridges`: **not applicable.** There is no flat roof: the pockets are pointed, the grooves have 45-degree flanks, and the lid slits are cut through a 2mm plate that is not a roof.
- `designing-for-fdm/walls`: **holds.**
  - `min_wall()` passes in Case and in Lid, and there is no `thin-wall` warning.
  - The ribs are 1.2mm, the beam tip is 1.4mm, the long walls are 2.4mm, the end walls are 3mm and the floor is 2mm.
  - `check("the walls behind the grooves and the pockets keep the project's min_wall")` passes: 2.4 − 0.8 = 1.6mm and 3 − 1.2 = 1.8mm.
- `designing-for-fdm/hollow`: **holds.**
  - The cavity is one pocket cut down from the top (`self.pocket = Extrude(..., cut=True)`), not a Shell, over a 2mm floor.
  - `aicad measure ... "bbox(battery_box.case.pocket)"` gives z 2 to 18.
- `designing-for-fdm/corners`: **holds, with a note.** No inside corner lies on a load path (the box carries 0.1kg on its floor). The snap beam's root has 1.0mm fillets (the `.fillet(self.root_fillet)` calls in the slit path; `out/battery_box.lid-top.png` shows them).
- `designing-for-fdm/flex`: **holds.**
  - The beam flexes in the bed's plane.
  - It tapers from 2.0mm at the root to 1.4mm at the tip.
  - Root fillet 1.0mm = half the root thickness.
  - Material is PETG.
  - Four Lid checks: root strain 0.70% (limit 0.8%, the top of PLA's range), beam length 16mm >= 5 x 2.0mm, tip thinner than root, fillet >= t/2.
- `designing-for-fdm/bed-chamfer`: **holds.**
  - `Chamfer(0.5*mm, edges_of=self.body.bottom)` on the case and `Chamfer(0.5*mm, edges_of=self.plate.bottom)` on the lid.
  - `aicad measure ... "bbox(battery_box.lid.bed_edge)"` gives a 0.5mm band, at z 19.5 to 20 in the assembly because the flipped lid's bed face is its outside.
- `designing-for-fdm/standard`: **not applicable.** The box is not made to a published standard; the cell sizes (IEC R6 maximums) are only the inputs, and AA cell dimensions are named constants.

## Measurements

All commands: `aicad measure parts/battery_box.py "<expr>" --root <project>`. Every value is measured on the built model.

- **Four AA cells, 14.5 x 50.5mm, in series:**
  - `bbox(battery_box.cell_1)` gives size 50.5 x 14.5 x 14.5mm, and `bbox(battery_box.cell_4)` gives the same.
  - The check "the cells alternate" passes.
  - Cell 1's positive end is at +x and cell 4's negative end is at +x.
- **About 6 volts:**
  - `check("4 cells x 1.5V = 6V, about 6V (given)")` passes (4 x 1.5V = 6.0V).
  - `check("the links are at -x, +x, -x...")` passes.
- **Hole for the two wires:**
  - `battery_box.case.wire_hole.side.diameter` = 4.3mm. This is `fit(2*2mm, "clearance")`: two 2mm wires plus the 0.3mm allowance.
  - The hole is in the +x end wall at floor level, at (29.25, 0, 4.35).
- **Nothing rattles:**
  - Across: `distance(battery_box.cell_1.side, battery_box.case.wall_front)` = 0.15mm, and `distance(battery_box.cell_2.side, battery_box.case.rib_backs)` = 0.15mm. Eight `gap()` checks cover all four cells.
  - Up: `distance(battery_box.cell_1.side, battery_box.lid.pad_tops)` = 0.1mm.
  - Lid lift: `distance(battery_box.lid.hook_up, battery_box.case.groove_up)` = 0.0707mm, so a 0.1mm lift catches the hooks.
  - Lip: `distance(battery_box.lid.lip_back, battery_box.case.wall_back)` = 0.2mm.
  - Along: the check "the spring contact is compressed..." passes with a 6.6mm room, from `bbox(battery_box.cell_1)` min x −21.95 against the tab face at −28.55.
- **Lid snaps on:** the lid is a Part with `Datum.offset` seat and four beams. The "lift" gap above shows the hooks engaged.
- **Overall size and mass:** `bbox(battery_box)` gives 61.5 x 67.6 x 20mm. `mass(battery_box)` = 128.26g (case 25.6g, lid about 10.8g, cells about 91.8g).

## Friction

- Wanted: a pocket on each end wall's inner face, placed with `.on(face, offset=...)`. Had to write: a `Datum.frame` at known coordinates for each wall. A face's frame sits at the face's current centroid, and every cut moves it, so my pockets landed about 1mm off with no warning; only `no_interference` of cells against the case showed it. Fix: say in the face-frames docs that a face's frame is recomputed after each cut on it, or warn when a cut moves a face you place on later.
- Wanted: to compute the groove's numbers from the Lid's params in the assembly. Had to write: module-level constants, because making a throwaway `Lid()` gives `bad-feature-args`. Fix: allow reading a Part class's param defaults, or document the constants pattern.
- Wanted: a plain `load="up"` on the case's underside, as `decisions.md` suggests for a free-standing box. Had to write: no load on the box (the `loads` item allows it). The build warned `load-across-layers` ("pulls the layers apart") for a box that stands on the bed it printed on. Fix: exempt a bottom face on the bed plane, or say in decisions.md that the lint will fire for it.
- Wanted: a floor port as a `Datum` with `load="down"` so the ribs standing on the floor do not obstruct it. Had to write: no port, because the build then listed `mounting-and-bracing` ("load across cells_seat"). Fix: do not read a `down` load on an upward datum as a load across a face.
- Wanted: a measuring port on the lid's lip face. Had to write: split the lip into a middle piece and beam walls, because the hooks standing on one long wall raised `port-obstructed` (26%). Fix: have the lint ignore a port that no joint uses and that has no load, or say to port a face nothing stands on.
- Wanted: `inspect` normals to match the assembly. Had to write: I paired the hook and groove faces from the lid's own axes (`hook.side[0]`), after a first pairing gave 0.806mm. Fix: an `inspect --in-assembly` that prints normals in the assembly frame.
- Wanted: `strain = 1.5 * t * y / L**2`. Had to write: `1.5 * (t / L) * (y / L)`, because aicad has no area quantities (its error message was clear and helped). Fix: mention the idiom in designing-for-fdm's snap section.
- Wanted: a snap-lid recipe and a PETG strain allowance. Had to write: a cantilever beam in a U-slit, my own design, with the root strain held to 0.8% (PLA's top figure). Fix: designing-for-fdm covers snaps only as a flex item, and housing-electronics' lid is screwed. Add a printed snap-lid example and a PETG allowance in `numbers.md`.
- Wanted: an AA cell in the catalog. Had to write: a custom `Cell` Part with IEC R6 numbers (`aicad catalog battery` and `aicad catalog AA` find nothing). Fix: add a cell holder entry or a battery-holder skill.
- Wanted: `aicad measure` output to be the measurement. Had to write: `| head -1` on every call, because it reprints the build's diagnostics and failed checks first. Fix: print diagnostics only on request.
- Wanted: `-o` to switch the lid structure for `compare`. Had to write: `case_cls` and `lid_cls` attributes and `snaps = False` subclasses in a second file. This worked, but the README only says that a structural option is a second file. Fix: show the swap-the-class pattern in the skill's compare section.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/battery_box-1/project/out/battery_box-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/battery_box-1/project/out/battery_box-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/battery_box-1/project/out/battery_box-iso-section-yz-14.3mm.png` (the hooks in their grooves, the cells in their channels)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/battery_box-1/project/out/battery_box-iso-section-xz-31.5mm.png` (through a hook and groove lengthwise)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/battery_box-1/project/out/battery_box-iso-section-xz.png` (the wire hole at floor level)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/battery_box-1/project/out/battery_box-iso-section-yz-28.2mm.png` (the contact pockets with the nubs)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/battery_box-1/project/out/battery_box-iso-section-xz-m8mm.png` (a cell with its spring room)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/battery_box-1/project/out/battery_box.lid-top.png` (the beams, slits and root fillets)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/battery_box-1/project/out/battery_box.lid-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/battery_box-1/project/out/battery_box.lid-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/battery_box-1/project/out/battery_box.case-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/battery_box-1/project/out/battery_box.case-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/battery_box-1/project/out/compare/compare.png` (snap against friction)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/battery_box-1/project/out/compare/compare.md`