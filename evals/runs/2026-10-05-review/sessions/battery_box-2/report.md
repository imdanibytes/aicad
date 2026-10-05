# Battery box (session battery_box-2): fdm, PETG

## Result

- **Builds:** yes. `aicad build parts/battery_box.py`: ok, no error, no `deprecated` diagnostic, no warning. `aicad test` passes (1 part).
- **Checks passing:** 41/41. They cover: min_wall on the case and lid; 4 cells x 1.5V = 6V; every jumper joins a spring (-) to a flat (+) contact; the two wire ends are one + and one -; cell play in its cradle of 0.2mm or less; wire hole at least 2 x 1.8mm; the detent engagement, the bump clearing the groove, and the snap strain; 4 x (no_interference of case, lid, flat contact and spring contact against the cell); per cell, a gap() for no axial play at the + nub, at the - spring, and under the lid pad; lid against case; lip clearance 0.2 to 0.3mm on the front and back walls.
- **Warnings:** none. `aicad review` reports 1 holds, 0 fail, 19 needs-judgement; all 19 are answered below.
- **Edit->build cycles:** about 10. The failures and what fixed each:
  - A no_interference failure plus 12 `potential-overhang` warnings. `inspect` showed "cuts along -x, against its plane's n (+x)": a cut runs against its datum's n, and I had assumed along it. Flipping the datum normal fixed it.
  - 8 `potential-overhang` warnings on the contact pockets' flat roofs. I made the pockets open at the top, so there is no roof.
  - 4 `port-obstructed` warnings on spring contacts' plate face (the coil stands on it). A spring contact now has only a `tip` port.
  - A lid/case no_interference failure of 9.8mm³ (grooves not yet cut). I added the grooves.
  - `load-across-layers` x5 when I stated loads on the cradles and the bottom. I removed them (see Design).
  - An error, "cannot multiply 19.2mm by 0.35mm", in the strain check. I rewrote it as a ratio of lengths.
  - The remaining builds were clean edits. The option file built first time, with its strain check failing as intended.
- **Skills the final build lists:** designing-an-object, designing-for-fdm.
- **Matches the conventional design:** partially. It has the conventional pieces: four cradles in a flat row, spring contact at each - end and flat at each + end, bulkheads with wire holes, a wire bay and exit hole, and a lip lid with detent snaps. Where it falls short:
  - **Language:** series links are jumper wires in the BOM, not a modelled strap. The contact plates have no retaining barbs, and a spring is a solid 8mm x 4mm coil envelope.
  - **Guidance:** the skills have no battery-box or snap-lid example. The lid, detent and contact pockets are my own construction, not a convention taken from a skill.

## Design

Pieces, 14 Parts in all, placed by an Assembly:
- **Case:** PETG, fdm. A block with pockets cut down from the top: a 15mm-wide cradle per cell, 3mm bulkheads, a 5mm wire bay at each end, and detent grooves in the long walls. It is 75.3 x 67.8 x 18mm.
- **Lid:** PETG, fdm. A plate with a lip ring that drops inside the case walls (0.25mm clear), 4 pads that rest on the cell tops, two 45deg detent bumps along the long lip walls, and a thumb tab. It is jointed to the case by `joint(case.rimport, lid.seat)` and snaps into the grooves.
- **4 x Cell:** process none, material `alkaline_aa` (defined in project.toml as 2.8g/cm3; 22.95g measured). Each is placed `.at()` in its cradle, alternately turned.
- **4 x flat Contact and 4 x SpringContact:** process none, steel. They sit in 0.4mm pockets in the bulkheads' faces. A cell is held between a spring and a flat plate.

Options considered:
1. Chosen: one case with four cradles in a row, and a lip lid held by two detents along the long walls.
2. Cantilever hooks at one end, catching grooves in the end wall. I modelled it in `options/battery_box_hooks.py` and compared it with `aicad compare parts/battery_box.py --option "hooks options/battery_box_hooks.py"`.
   - Both come out 83.3 x 67.8 x 20mm, 14 parts, no lints. Mass is 155.69g chosen against 155.90g hooks.
   - The hook version passes 38/39 checks, against 41/41 for the chosen one. Its beams stand upright on the lid, so they flex across the layers: 1.16% strain against a 0.4% allowance.
   - The detent's lip walls flex along the layers at 0.14%.
   - Hooks on a long wall are impossible, because the cells lie 0.3mm from the side walls.
3. A 2 x 2 block. Not modelled: printed open side up, the upper pair of cradles would be a roof of about 30mm, three times the 10mm bridge limit; with supports it is not a tool-free box.
4. A screw lid into heat-set inserts. It needs a screwdriver, which the user ruled out.

Departures from a skill's convention:
- **designing-for-fdm, flex:** the snap is the lip's long walls, 1.6mm thick, flexing as 70mm beams fixed at their ends. They are not a tapered cantilever, so there is nothing to taper. An 0.8mm fillet (half the lip's thickness) sits at the lip's inside root.
- **designing-for-fdm, walls:** several webs are under 2mm: the groove web 1.25mm, the lip 1.6mm, and the wire hole to the bulkhead top 1.45mm. All are at least the 1.2mm min_wall, and none carries a screw, insert or clamp.
- **designing-for-fdm, corners:** the case's cradle and bulkhead roots are unfilleted. They carry only 90g of cells, so I treat them as off any load path.
- **designing-an-object, loads:** none stated, because the box is free-standing. Stating `load=` on a cradle's curved face, or on the bottom, raises a false `load-across-layers` and pulls in `mounting-and-bracing`. I removed those ports.
- **Lid pads:** they touch the cells (gap 0), not crush them. Real play there is printer tolerance, and the cell's radial play in its cradle, 0.15mm, is the larger.

## Check items

- `designing-an-object/intake`: **holds**. The docstring of `parts/battery_box.py` has an Intake list with each line marked given or assumed (purpose, cells, opening, wire hole, nothing rattles, plain or fancy, process and material) and a bill of materials.
- `designing-an-object/options`: **holds**. The docstring lists four options and the choice, and cites the compare numbers. `options/battery_box_hooks.py` is modelled and compared; the sheet is at `out/compare/compare.md`.
- `designing-an-object/pieces`: **holds**. One Part per physical piece: Case, Lid, 4 Cell, 4 Contact, 4 SpringContact. Each declares process and material (the project's fdm/petg, or `process = "none"` with its own material for bought-in parts). `BatteryBox` is an Assembly.
- `designing-an-object/loads`: **holds, as free-standing with none stated.** `aicad review` says "no load-unsupported; no load-unstated" and lists the ports with no load. The case stands on whatever it is tucked into. The cells (90g) rest in the cradles. The springs push along the cells' length, and the lid rests on the case, so it needs no `load=`. The reason I did not state a load is in Design, departures.
- `designing-an-object/skills-answered`: **holds.** All 20 items of the two skills are answered here.
- `designing-an-object/checks-pass`: **holds.** `aicad build`: ok, 41 checks passed. `aicad test`: 1 part passed. No warnings.
- `designing-an-object/measured`: **holds.** The Measurements section below has each size measured. Four AA cells in series giving about 6V is checked in `check("4 cells in series give 6.0V, about 6V (given)")`.
- `designing-an-object/explained`: **holds.** The docstring, and Design above, name the departures and why. `aicad review` also asked for each web under 2mm and each unfilleted root to be named as a departure; they are named under Design.
- `designing-for-fdm/orientation`: **holds.** The docstring says the case prints open side up on its floor, and the lid plate down with its outside face on the bed. It is modelled that way, with `print_direction` +z (the default). `out/case-bottom.png` and `out/lid-bottom.png` show the flat bed faces.
- `designing-for-fdm/layers`: **holds.** The build has no `load-across-layers` warning. The only flexing part is the lid's long lip walls, which bend about a vertical axis, so the strain lies in the layer plane. The strain check "the lip wall's snap strain, 12 t d / L^2, is under 0.5%" passes (0.14%).
- `designing-for-fdm/bed-face`: **holds.** `out/case-bottom.png` and `out/lid-bottom.png` show one flat face each with a 0.5mm chamfer. Nothing reaches below it: the lid's tab is flush with the plate, and the pads, lip and bumps stand up.
- `designing-for-fdm/overhangs`: **holds.** The build has no `potential-overhang` warning and the file has no `allow()`. The detent grooves and bumps have 45deg sides, the pockets are cut down from the top or into upright faces, and the contact pockets run up through the bulkhead top, so they have no roof.
- `designing-for-fdm/round-tops`: **holds.** The wire holes in the upright bulkheads measure 2.1mm: `aicad measure parts/battery_box.py "battery_box.case.wire_l0.side.diameter"` gives 2.1mm. The exit hole in the end wall measures 3.9mm (`battery_box.case.exit.side.diameter` = 3.9mm). Both are under the 5mm max_round_top.
- `designing-for-fdm/bridges`: **not applicable.** No flat roof exists: the pockets are open at the top and the grooves have 45deg roofs.
- `designing-for-fdm/walls`: **holds.** The build has no `thin-wall` warning. `min_wall()` passes on the case and the lid. Walls are 2.4mm sides and ends, a 2mm floor, 3mm bulkheads and a 1.6mm lip. The thinnest webs are the 1.25mm groove web and the 1.45mm wire-hole web, both over 1.2mm. No screw, insert or clamp load goes through any wall.
- `designing-for-fdm/hollow`: **holds.** The case is a block with pockets cut down from the top (`upper`, `bay`, `bay_l`/`bay_r`, `cradle_i`), not a Shell (lines 137 to 161 of the case build). The floor is 2mm and the bays stop 2mm above the bed.
- `designing-for-fdm/corners`: **not applicable**, as no inside corner is on a load path: the box carries 90g of cells in cradles. The only snap corner, the lip's inside root, has `Fillet(0.8*mm, edges_of=self.lip_pocket.end)`. The review text asks for a `Fillet(1*mm, edges_between=(floor, standoffs.side))`; there are no standoffs or bosses here.
- `designing-for-fdm/flex`: **holds, with a departure.** The snap is the lid's long lip walls, in PETG, flexing in the bed's plane. They have an 0.8mm root fillet, half the lip's thickness. They are not a tapered cantilever (see Design).
- `designing-for-fdm/bed-chamfer`: **holds.** `Chamfer(0.5*mm, edges_of=self.body.bottom)` on the case and `Chamfer(0.5*mm, edges_of=self.plate.bottom)` on the lid.
- `designing-for-fdm/standard`: **holds.** The cell sizes are the AA standard's (IEC 60086-2: 14.5mm across, 50.5mm long). They are the named constants `CELL_D` and `CELL_L`, with the source in a comment above them. The nub, spring and plate sizes are typical, and are labelled typical or assumed in comments or the docstring. The case itself is not made to a standard.

## Measurements

All commands were `aicad measure parts/battery_box.py "<expr>" --root <project>`.
- Four AA cells: `bbox(battery_box.cell_0)` gives size 50.5 x 14.5 x 14.5mm, and the other cells are the same part. `battery_box.case.cradle_0.side.diameter` is 14.8mm: 14.5 + 0.3 from `fit(CELL_D, "clearance")`, 0.15mm a side.
- A cell between its contacts, no axial play:
  - `distance(battery_box.left_0.face, battery_box.right_0.tip)` is 50.5mm, which is the cell's length.
  - `distance(battery_box.cell_0.positive, battery_box.left_0.face)` is 0mm.
  - `distance(battery_box.cell_0.negative, battery_box.right_0.tip)` is 0mm.
- Nothing rattles, lid:
  - `distance(battery_box.lid.pad_0_face, battery_box.cell_0.top)` is 0mm; pad 3 over cell 3 is 0mm too.
  - `distance(battery_box.lid.lip_front, battery_box.case.inside_front)` is 0.25mm, and the back wall is also 0.25mm.
  - `distance(battery_box.case.body.top, battery_box.lid.plate.top)` is 0mm, so the lid seats on the rim.
- Hole for the two wires: `battery_box.case.exit.side.diameter` is 3.9mm, and `bbox(battery_box.case.exit)` shows it through the 2.4mm end wall at z = 8mm. It is `fit(2*WIRE_D, "clearance")`, for two 1.8mm wires side by side. The bulkhead wire holes are 2.1mm (`fit(WIRE_D, "clearance")`).
- About 6V: `check("4 cells in series give 6.0V ...")` holds, and `is_spring()` alternates so the links join + to -. Overall: `bbox(battery_box)` is 83.3 x 67.8 x 20mm including the lid's tab (the case alone is 75.3 x 67.8 x 18mm). `mass(battery_box)` is 155.69g (case 40.40g, lid 15.55g).

## Friction

- Wanted: to know which way a cut runs from a datum. Had to write: a first build with a wrong direction, then `aicad inspect` to read "cuts along -x, against its plane's n". Fix: say in `aicad help frames` and the README that `Extrude(cut=True)` goes against n, as the hook example hid by using a non-cut.
- Wanted: to state that a free-standing box on its bed, or cells resting in cradles, bear loads. Had to write: nothing (loads removed). Fix: the skill says "free-standing, none stated", but a loaded bottom face still raised `load-across-layers`, and a curved cradle face is not read, so a box that stands on its bed with the cells on the cradle floor cannot state it without a false warning; a rule or example would help.
- Wanted: a retaining pocket for a thin metal contact plate and a soldered series strap. Had to write: pockets open at the top plus bought-in jumper wires named in the BOM. Fix: a skill or catalog entry for battery contacts (AA spring and flat), and a bought-in-part kit with a strap.
- Wanted: a snap lid or detent as a documented construction. Had to write: my own groove and bump profiles (`tri()`), my own beam-strain formula, and a made-up PETG allowance (PLA's 0.5 to 0.8%, conservative). Fix: a `snap-fits` skill or resource with a lid detent example, and a PETG strain number (the numbers table lists PLA and nylon only).
- Wanted: `Sketch.polygon` or `path` helper for an arbitrary triangle on a datum. Had to write: a 4-line `tri()` helper from `Sketch.path`. Fix: it is a one-line example in the features reference.
- Wanted: `Box` dimension order on a face. Had to write: `Box(24, 2, 8).on(plate.left)`, found by trial, since the dims are (u, v, n). Fix: one line in the Placement help: "a Box placed .on(face) takes (along u, along v, along n)".
- Wanted: the first-run `no_interference(lid, case)` to show where. Had to write: a guess that the grooves were missing. Fix: the failure message could name the nearest feature pair or the overlap's centre, as `measure` does.
- Wanted: a flat-roofed recess 0.4mm deep, which is not a real bridge, not to trip `potential-overhang`. Had to write: pockets open to the top, to remove the roof entirely. Fix: bridge span in the lint (M3a), as the skill already admits.
- Wanted: the compare sheet to cite its numbers without the iso. Had to write: I read `out/compare/compare.md`. Fix: none needed. The sheet gives size, mass, parts, checks and lints, which is what the docstring cites.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/battery_box-2/project/out/battery_box-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/battery_box-2/project/out/battery_box-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/battery_box-2/project/out/battery_box-iso-section-yz.png` and `battery_box-right-section-yz.png`: the detents, pads and cells, section through x = 0
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/battery_box-2/project/out/battery_box-iso-section-xz.png`: through the wire exit hole, y = 0
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/battery_box-2/project/out/battery_box-iso-section-xz-m8mm.png` and `battery_box-iso-section-xz-m24mm.png`: through cells 1 and 0, with their contacts and the bays
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/battery_box-2/project/out/battery_box-right-section-yz-m28.5mm.png`: through the left bulkhead, showing the 4 wire holes
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/battery_box-2/project/out/battery_box-right-section-yz-m36.5mm.png`: through the left bay and wire exit (not read after it was rendered)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/battery_box-2/project/out/case-iso.png`, `case-top.png`, `case-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/battery_box-2/project/out/lid-iso.png`, `lid-top.png`, `lid-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/battery_box-2/project/out/compare/compare.png` and `compare.md`