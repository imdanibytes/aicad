# Battery box (session battery_box-1): FDM, PETG

## Result

- **Builds:** yes. `aicad build parts/battery_box.py` gives `ok — 43 checks passed`, with no error, no `deprecated` diagnostic and no warning.
- **Checks passing:** 43/43 (all passing).
  - 4 cells × 8 gap/interference checks, plus 11 others.
  - The 8 per cell are: 2 slot-wall gaps, floor contact, rib contact, + end plate room, - end spring room, `no_interference` with the case, and with the lid.
  - The 11 others are: lid–case interference, 2 tooth-in-groove gaps, the four-cells count, the snap strain, the snap root fillet, the groove wall, 2 wire-hole checks, and one `min_wall` each for case and lid.
  - `aicad test` passes both files in `parts/` (the option file `battery_box_2x2.py` also builds, 43/43).
- **Warnings:** none on the chosen design. The 2x2 option file carries 5 `port-obstructed` warnings, each allowed narrowly with a reason. A partition stands on the floor and against the long walls, and those ports only datum the cells' gaps (`self.allow("port-obstructed", on=<port>, reason=...)` in `Case.build`).
  - `aicad test --strict` warns `check-never-fails` on 11 checks per file. Of these, 8 per file are the + and - end checks.
  - These checks are not vacuous. I confirmed with `-o` overrides that each one fails when the number it guards moves:
    - `-o plate_t=0.44mm` fails the four + end checks (0.44 against 0.42).
    - `-o spring_len=4.4mm` fails the four - end checks.
    - `-o play=0.18mm` and `play=0.35mm` fail the lateral gap checks.
  - The strict run only perturbs about 12 params, and which 12 changed between my runs. `plate_t` was perturbed once and not later.
  - Why each flagged check holds its margin:
    - **Spring-end checks (4):** the 3 to 4mm band is the typical range for a compressed contact spring, and 3.6 sits mid-band.
    - **Four-cells count (1):** a count does not move with a length param.
    - **Wire hole under 5mm (1):** a one-sided rule, 3.5 against 5, margin by design.
    - **Snap strain (1):** 0.21% against the 0.8% allowance, margin by design, because the beam is half the lid's width.
    - **+ end checks (4):** these also appear in the strict output, because the strict run did not perturb `plate_t`.
- **Edit->build cycles:** 14. Each failure and how I found the fix:
  1. Port named `floor` clashed with a param (`duplicate-name`); renamed it `cradle`.
  2. `rows: int` is not a param (`unknown-param`, the message said to subclass); made them class attributes.
  3. A feature named `tooth_p` clashed with a param; renamed it `ridge_p`.
  4. First full build: `potential-overhang` on the lid's inner slots. Material from the root fillet hung over the slot; render read, slots moved clear.
  5. The groove cut ran the wrong way (`bbox` showed 2mm long). Cut runs against n; flipped the frame to `-x`, as `help features` says.
  6. `beam**2` refused (no area quantities); used length ratios.
  7. The lip's end walls overlapped the cells' shoulders (`no_interference` 5.5mm³, derived from the cell geometry); lip shortened to 4mm, headroom 4.5mm.
  8. Generalised ribs and the lid by rows.
  9. Wrote the 2x2 option file.
  10. Added `allow` for the option's partition ports.
  11. Tightened checks after `--strict`.
  12. Added the thumb tab.
  13. Tried an `underside` port with `load="up"`: the `load-across-layers` lint misfired, so I removed it.
  14. Wrote the docstring and put process and material on each part.
- **Skills the final build lists:** `designing-an-object`, `designing-for-fdm`.
  - `mounting-and-bracing` appeared only in the 2x2 option build, because of `port-obstructed`. It is not in the chosen design's build.
- **Matches the conventional design:** partially.
  - **What matches:** a flat 1x4 cradle with dividers and a snap lid on printed PETG beams. Cells have lateral play of 0.2mm, a plate at the + end and a spring zone at the - end. A tool-free thumb tab lifts the lid, and one wire hole sits in an end wall.
  - **Language:** aicad has no battery contact in its catalog, so the plates, springs and link strips are named in the docstring and their room is reserved (0.4mm and 3.6mm), but not their shape.
  - **Language:** aicad cannot express an intended interference, so the lid's crush ribs only touch the cells (gap 0.0).
  - **Author:** the wall slits that retain the contacts are not modelled. I judged them to risk a `thin-wall` warning on a 2mm wall.
  - **Guidance:** nothing in a skill described a printed snap lid. The fdm skill's snap section says to taper, fillet and flex in the bed plane, but not how to free a beam from a lid plate. I invented the slots each side and the slit at the tip.

## Design

**Pieces**
- `Case` (fdm, PETG): printed open side up on its floor. Solid 2mm floor with a pocket cut from the top, 2mm walls, three 1.2mm dividers up to the cells' axis height, a 3.5mm wire hole in the +x end wall, and a V groove along each long wall's inside.
- `Lid` (fdm, PETG): printed plate down.
  - 2mm plate with a 4mm lip that drops in 0.2mm a side, two crush ribs per row, a thumb tab at the end opposite the wires, and two snap beams.
  - Each beam is 24mm long, tapering 1.6mm to 1.2mm, with a 0.8mm root fillet and a V tooth 0.7mm proud of the lip.
  - Each beam stands on the bed, with a slot each side through the plate and a slit at its tip, so it bends in the bed's plane.
- `Cell` ×4 (process none, material `alkaline_aa`, defined in `project.toml`): 14.5 x 50.5mm, placed alternately end for end so contacts link them in series. Both free terminals end at the +x wall, by the hole.
- `BatteryBox` assembly: the lid is jointed to the case rim (`joint(case.rim, lid.seat)`), and the cells are placed with `.at()`.

**Options**
- Option 1, chosen: four cells side by side in one row.
  - `aicad compare parts/battery_box.py parts/battery_box_2x2.py` gives 64.5 x 67.2 x 23mm, 125.8g, 43/43 checks.
- Option 2: two rows of two, end to end (`parts/battery_box_2x2.py`, the same case, lid and snap).
  - 120.2 x 35 x 23mm, 128.4g (+2.6g), 43/43 checks, with the same footprint within 3%.
  - It is a long, thin box, and its wiring puts the free terminals mid-box, not at the one wire end modelled for comparison.
- Option 3, considered but not modelled: a screwed lid with inserts (needs a screwdriver) and a sliding lid on rails.
- Chosen: option 1, because it is the conventional 4xAA holder: one wire end, no partition, same checks.

**Departures from a skill's convention**
- Bed-face chamfers: `designing-for-fdm` asks every bed-face edge chamfered. The slot, slit and tab edges are not (the slot is 0.8mm wide). The outer edges of both bed faces are chamfered at 0.5mm.
- Crush ribs: the ribs touch the cells and do not press on them, because aicad cannot express an intended overlap.

## Check items

- `designing-an-object/intake`: **holds**. The docstring of `parts/battery_box.py` has an Intake block, each line marked given or assumed (purpose, cells, lid, wires, rattle, placement, plain, process).
- `designing-an-object/options`: **holds**. The docstring lists options 1 to 3 with the choice and its why, citing `aicad compare parts/battery_box.py parts/battery_box_2x2.py`: `64.5 x 67.2 x 23mm 125.823g 43/43` against `120.2 x 35 x 23mm 128.449g 43/43`. Both structures are modelled.
- `designing-an-object/pieces`: **holds**. `aicad inspect parts/battery_box.py` shows `case` and `lid` as fdm/petg (declared on each class), and four `Cell`s as `process none (own)`, `material alkaline_aa (own)`. The `BatteryBox` assembly places them.
- `designing-an-object/loads`: **holds**. `aicad inspect ... battery_box.case` shows `port cradle -> pocket.end load -z (down)`, the cells' weight, with no `load-unsupported` warning. The lid rests on the rim and needs none. The box itself is tucked in something unspecified; a stated `underside load="up"` triggered a false `load-across-layers`, so I left it unstated.
- `designing-an-object/skills-answered`: **holds**. Every item of both listed skills is answered here.
- `designing-an-object/checks-pass`: **holds**. The final build gives `ok — 43 checks passed` with no warnings; the 2x2 option's 5 allowed warnings are noted above.
- `designing-an-object/measured`: **holds**. Every given size is measured in Measurements below.
- `designing-an-object/explained`: **holds**. Design section above, plus the docstring's "Departures" paragraph.
- `designing-for-fdm/orientation`: **holds**. The docstring's "Printing, rule by rule" section says the case sits on its floor face and the lid on its outer plate face, for the flat bed face and the loads. Both are modelled that way up.
- `designing-for-fdm/layers`: **holds**. The beams bend across y, in the bed's xy plane, so the stress runs along the layers (docstring, "The snap"). There is no `load-across-layers` warning.
- `designing-for-fdm/bed-face`: **holds**. The case floor is `battery_box.case.body.bottom.area = 3806.5mm²`, flat, with nothing below it. The lid bottom is flat with only vertical slots.
- `designing-for-fdm/overhangs`: **holds**. The build has no `potential-overhang` warning and no `allow` for it. The tooth and groove flanks are about 35deg from vertical, under 45.
- `designing-for-fdm/round-tops`: **holds**. `aicad measure parts/battery_box.py "battery_box.case.wire_hole.wall.diameter"` gives 3.5mm, under 5mm. A check also states it (`the wire hole is under 5mm across (max_round_top)...`).
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof. The slots are vertical cuts, and the tooth and groove roofs are sloped.
- `designing-for-fdm/walls`: **holds**. `min_wall()` passes in `Case` and `Lid`, with no `thin-wall` warning. Walls are 2mm, dividers 1.2mm, beam tip 1.2mm, and a check `the groove leaves the wall at least min_wall (1.2mm) thick` passes.
- `designing-for-fdm/hollow`: **holds**. The case is a solid floor with `self.pocket = Extrude(Sketch.rect(...).on(self.body.top), height - floor, cut=True)`, not a `Shell`.
- `designing-for-fdm/corners`: **not applicable**. There is no load path: the cells' 0.1kg compresses the floor and nothing bends. The only bent member, the snap beam root, has its own fillet (see flex).
- `designing-for-fdm/flex`: **holds**. The beam flexes in the bed plane (`lid.beam` 24mm), tapers from `lip_t` 1.6mm to `tip_t` 1.2mm, and has `root_r = 0.8mm` (half its thickness). The part is PETG (`material = "petg"`). Checks: `snap beam root strain 1.5 t y / L^2 under 0.8%` (0.21%) and `snap beam root fillet at least half its thickness`.
- `designing-for-fdm/bed-chamfer`: **holds**, with exceptions. Both bed faces' outer edges have 0.5mm chamfers (`Case.bed_edge`, `Lid.bed_edge`). The slot, slit and tab edges are not chamfered, as the docstring says.
- `designing-for-fdm/standard`: **not applicable**. The part follows no published standard; the AA size is a cell dimension, not a standard-fixed feature of the box.

## Measurements

- Four cells (given): `aicad measure parts/battery_box.py "bbox(battery_box.cell_0_3)"` gives size (50.5, 14.5, 14.5)mm. The `4 x 1.5V = 6V` check passes: `len(self.cell_list) == 4`. Voltage itself is not geometric.
- Wire hole (given, sized for two 1.6mm wires): `... "battery_box.case.wire_hole.wall.diameter"` = 3.5mm. At `bbox` it is size (2, 3.5, 3.5)mm at (28.25, 0, 9.25).
- Lid snaps (given):
  - `... "distance(battery_box.lid.tooth_p_catch, battery_box.case.groove_p_catch)"` = 0.126935mm.
  - `... "distance(battery_box.lid.tooth_n_catch, battery_box.case.groove_n_catch)"` = 0.126935mm.
  - `no_interference(lid, case)` passes.
- No rattle (given):
  - sideways: `... "distance(battery_box.cell_0_0.side, battery_box.case.slot_0_0_lo)"` = 0.2mm. The same measurement on the hi wall, and on cells 0_1 and 0_3, also gives 0.2mm.
  - along, + end: `... "distance(battery_box.cell_0_0.nub_end, battery_box.case.row_0_hi)"` = 0.4mm.
  - along, - end: `... "distance(battery_box.cell_0_0.flat_end, battery_box.case.row_0_lo)"` = 3.6mm.
  - up: `... "distance(battery_box.lid.rib_tips, battery_box.cell_0_2.side)"` = 0mm.
  - floor: `... "distance(battery_box.cell_0_0.side, battery_box.case.cradle)"` = 0mm.
- Size: `... "bbox(battery_box)"` gives 64.5 x 67.2 x 23mm, including the 6mm tab. The case alone is 58.5 x 67.2 x 21mm. Mass is `mass(battery_box)` = 125.823g, of which case 22.85g, lid 12.47g, cell 22.63g each.

## Friction

- Wanted: a snap-fit lid recipe. Had to write: a lip, two cantilever beams, a V tooth, a V groove, and slots and slits through the plate to free each beam, all invented. Fix: add a snap-lid example or a short recipe to `designing-for-fdm` or `housing-electronics`.
- Wanted: an AA battery, or battery contact plate and spring, in the catalog (`aicad catalog battery` finds nothing and prints only irrelevant Bolt/Insert constructors). Had to write: a `Cell` part with a custom material, and reserved contact room as a plate_t and spring_len constant. Fix: a `BATTERY_AA` catalog entry, and a battery-contact `Connector`-like type.
- Wanted: a crush rib with 0.2 to 0.3mm of intended interference, so the lid preloads the cells. Had to write: ribs that just touch (gap 0.0), with the preload stated in prose. Fix: an `allow` for intended `no_interference` overlap, or an interference quantity.
- Wanted: a parameter for the cell layout (`rows`, `across`) overridable by `-o` and `compare`. Had to write: class attributes and a subclass in a second file. Fix: allow `int` params, or say in the README that `-o` params are Length and Angle only (the `unknown-param` message did say so).
- Wanted: a sketch for a cut extruded along +x with u = +y. Had to write: `Datum.frame(normal="-x")` with u = -y, after the first attempt cut the wrong way. Fix: an `Extrude(..., direction=)` or a worked example of a datum cut across a cavity.
- Wanted: to state the box's floor reaction `load="up"` on the bed face. Had to write: nothing (I removed the port). Fix: the `load-across-layers` lint reads a load of +z against `print_direction` +z as pulling the layers apart (a false positive on a floor's reaction); it should treat the reaction on a bed face as compressive.
- Wanted: area arithmetic, `beam**2`. Had to write: length ratios `(t / L) * (y / L)`. Fix: no change needed; the error message gave the fix.
- Wanted: `aicad test --strict` to pick the params a check depends on. Had to write: arguments by hand (`-o plate_t=0.44mm` and the like) to show the checks fail. Fix: strict chose a different sample of about 12 params on each run, and `not perturbed` lists nearly everything. Let it perturb the params a check reads, or list which were perturbed.
- Wanted: `port-obstructed` to ignore a port used only as a `gap()` datum when a partition stands against it (2x2 option). Had to write: five `allow("port-obstructed", on=port, reason=...)`. Fix: do not fire when no part is joined to the port.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/battery_box-1/project/out/battery_box-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/battery_box-1/project/out/battery_box-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/battery_box-1/project/out/battery_box-right-section-yz-5mm.png` (+y snap: tooth in groove, ribs on the cells)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/battery_box-1/project/out/battery_box-right-section-yz-m5mm.png` (-y snap)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/battery_box-1/project/out/battery_box-front-section-xz.png` (through the wire hole, y=0)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/battery_box-1/project/out/battery_box-top-section-xy-9.25mm.png` (cells' alternating ends)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/battery_box-1/project/out/case-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/battery_box-1/project/out/lid-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/battery_box-1/project/out/lid-top.png` (beams, slots and slits in print pose)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/battery_box-1/project/out/compare/compare.png`