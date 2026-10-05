# Battery box (session battery_box-2): fdm, PETG

## Result

- **Builds:** yes. No error, no `deprecated` diagnostic.
- **Checks passing:** 34/34 on the main part (`parts/battery_box.py`). The second file, `parts/battery_box_friction.py` (option 2), passes 30/30. `aicad test <project>` passes both files. `aicad test <project> --strict` ends with "0 of 23 checks never fail" and "0 of 19" for the two files.
  - Part-level checks in `Case`: `min_wall()`; trough ribs of at least 1.2mm; end wall keeps 1.2mm behind the channel plus the snap groove; the lead channel holds a wire; the lead hole sits 1.2mm under the contact pockets and 2mm over the bed; the finger notch is at least 3mm tall.
  - Part-level checks in `Lid`: `min_wall()`; root strain of 1.5·t·y/L² at most 1% (PETG's 2% halved, since the arms bend across the layers); the arm's tip is at most 80% of its root.
  - Assembly checks (`BatteryBox`):
    - four cells give 6V;
    - `no_interference` of lid and case, and of each cell with the case and the lid;
    - per cell, a `gap()` of 0.1–0.2mm to its trough and one of at most 0.3mm to its lid pad;
    - the lid's rail 0.2–0.3mm from the front wall;
    - both lid arms 0.2–0.4mm off the end walls;
    - the spring stays compressed by 1mm or more with the shortest cell;
    - the spring bay is at least the closed coil;
    - the trough pitch leaves a 1.2mm rib.
- **Warnings:** none. The build has no warnings and no info lines. `aicad review` reports 1 holds, 0 fails, 33 needs-judgement, all answered below.
- **Edit->build cycles:** about 25. The failures, and how I found each fix:
  - `unknown-param` for a plain `ys` tuple and an `int` on `Lid`. The diagnostic said a param must be `Length`, `Angle` or a catalog type, so I made them plain attributes (`cells = 4`) and derived the pad positions from `pitch`.
  - `invalid-sketch`: polygon points run clockwise. A mirrored point list for the left side fails, so I wrote a `polygon()` helper that reverses a clockwise list.
  - `unit-mismatch` on length × length, twice (once in the helper, once in a strain check). I divided by `mm` and used ratios instead.
  - `unassigned-feature`: a datum made inline. I assigned each to `self`.
  - `duplicate-name`: a port and a feature were both called `rail_front`.
  - `potential-overhang` ×6 on my channel profile. I had drawn a flat roof; I redrew it with a 45deg roof.
  - `load-across-layers` on the case's curved trough port. I moved the load to the cell's shell port (see Friction).
  - `no_interference(lid, case)` failed by 1.1mm³ once I added the arm root fillet, because the fillet stood into the wall's top edge. I added a 1.6mm top-edge chamfer on the case's end walls.
  - `import-error` in the option file (`from battery_box import`). Bare imports fail; the example's `from parts.x import` form works.
  - `strict` flagged 7 `check-never-fails`, then 2, then 1. I tightened bay, notch and taper margins, removed trivially true checks, and rewrote the lead-hole checks to bite.
  - `aicad review` marked `walls` as failing: webs of 0.75mm over the plate pockets and 1mm where the lead channel crossed the contact pockets. I gave every end-wall cut one depth, shortened the pocket points, moved the lead channel and hole below the pockets and the hole off the groove's y range, and raised the arm fillet to 1.25mm.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, mounting-and-bracing, reviewing-a-design. `working-to-a-standard` is not listed; I read it by name for the AA sizes.
- **Matches the conventional design:** yes. It is a 4-in-a-row AA holder with the cells alternating polarity in series. It has cradle troughs, spring and plate contacts in pockets, jumper channels, a lead channel and one wire hole, and a snap-on lid with a finger notch. The one thing I could not model is the contacts themselves (see Friction): they are pockets plus a bill of materials, not parts.

## Design

Pieces:

- **Case**: fdm, PETG. Open tub, floor on the bed. Four 14.8mm troughs (`fit(14.5mm, "clearance")`), cut as cylinders down into a solid base. 1.2mm ribs, a 2mm floor, 2mm long walls and 4mm end walls. Contact pockets, three jumper channels, a lead channel and a 3.5mm lead hole sit in the end walls. The lid's two V snap grooves are on the outer end faces, and there is a finger notch in the front wall. 61.2 × 67.2 × 18.15mm, 32.6g.
- **Lid**: fdm, PETG. Printed plate down. It carries two lip rails 0.3mm inside the long walls, four pads 0.2mm over the cells, and two tapered snap arms outside the short end walls (1.6mm root tapering to 1.2mm, 12mm long, 1.25mm root fillet, 0.6mm barb at 45deg). 13.0g. It joins the case by `joint(case.rim, lid.seat)`, a closure with no load.
- **4 × AA cell**: process none, material `aa_cell` (2.8g/cm³, defined in `project.toml`). 14.5 × 50.5mm. Each rests in its trough with a spring at one end and a plate at the other.
- **Bought in** (docstring bill of materials, not modelled): 4 spring contacts, 4 flat contacts, 3 jumper wires or straps, 2 × 22 AWG leads.
- **Series wiring:** left end holds spring, plate, spring, plate for cells 1–4; right end holds plate, spring, plate, spring. Jumpers join 2–3 on the left and 1–2 and 3–4 on the right. Cell 1's minus and cell 4's plus are the leads, so both leave through one hole in the left end wall.

Options considered:

1. **Snap lid with arms (chosen).** It holds positively and opens by hand.
2. **Friction lid**, modelled in `parts/battery_box_friction.py` (a subclass: no arms, no grooves, rails 0.1mm clear). `aicad compare parts/battery_box.py --option "friction parts/battery_box_friction.py"` gives:
   - snap: 65 × 67.2 × 20.15mm, 139.0g with the cells, 34 checks;
   - friction: 61.2 × 67.2 × 20.15mm, 137.7g, 30 checks.
   - The snap lid costs 3.8mm of length and 1.3g. The friction lid's 0.1mm is below what a printer holds, so it falls off or jams.
3. A screwed lid with heat-set inserts: rejected, the user asked for no tools.
4. A 2 × 2 block of cells: rejected, it needs a second layer of troughs and the leads cross the stack.

Departures from a skill's convention:

- **designing-for-fdm / flex:** the arms print standing, so they flex sideways in the bed's plane but bend across the layers. `print_direction` is project-wide, and printing the lid on its side would lose its flat plate face. I halved the allowed strain (1% against an assumed 2% for PETG). Computed strain is about 0.67%.
- **Lid rails:** they run along the long walls only, not all round. The cells' flat ends press on the end walls, so there is no room for a lip there.
- **Thin arms and fillet:** the arms are 1.2–1.6mm and the fillet is 1.25mm. `aicad review` lists these as webs under 2mm. They are thin on purpose, to flex, and are named here.
- **Cavity corners:** the four inside vertical corners are not filleted. Nothing bends there.

## Check items

**designing-an-object**

- `designing-an-object/intake`: **holds**. The docstring of `parts/battery_box.py` has an Intake block with every line marked given or assumed. It covers purpose, what it holds, how it opens, the wires, "no rattle", plain or fancy, process and material, the leads and the contacts.
- `designing-an-object/options`: **holds**. The docstring lists 4 options and the chosen one with its reason. The two plausible structures (snap lid, friction lid) are both modelled, and the reason cites the `aicad compare` numbers above.
- `designing-an-object/pieces`: **holds**. Case, Lid and the AA cell are each a Part with process and material (`aicad inspect`), and the `BatteryBox` Assembly places them (cells with `.at`, the lid with `joint`).
- `designing-an-object/loads`: **holds**. The case carries four cells, so `cell_N.shell` (the curved side) states `load="up"` (the trough pushes up on it). `aicad inspect` shows "load +z (up)", and there is no `load-unsupported` or `load-unstated` warning. The lid is a closure resting on its box and needs none. The review says "case: no port states a load": the load is stated on the mating (cell) side, as the skill allows. A load on the case's trough port gives `load-across-layers` (see Friction). The box is free-standing, so nothing is stated for its outside.
- `designing-an-object/skills-answered`: **holds**. Every item of the four listed skills is answered on this page.
- `designing-an-object/checks-pass`: **holds**. The build is ok with 34/34 checks, no warnings and no `allow()` anywhere. `aicad test` and `aicad test --strict` pass. `aicad review` shows 0 fails.
- `designing-an-object/measured`: **holds**. See Measurements: the cells fit their troughs, and the hole takes both leads.
- `designing-an-object/explained`: **holds**. See Design, "Departures from a skill's convention". Each departure also sits in the file's docstring.

**designing-for-fdm**

- `designing-for-fdm/orientation`: **holds**. The docstring says the case stands on its floor (largest flat face, open side up, troughs cut down so nothing is a roof) and the lid prints plate down with rails, pads and arms standing up. Both are modelled that way up (case floor at z=0).
- `designing-for-fdm/layers`: **holds**. There is no `load-across-layers` warning. The only bending part is the snap arm. It bends in the xy plane but stands upright, so it bends across the layers. This is stated in the docstring, and the strain check is halved for it.
- `designing-for-fdm/bed-face`: **holds**. `aicad measure parts/battery_box.py "bbox(battery_box.case)"` gives min z 0, size 61.2 × 67.2 × 18.15mm. The 61.2 × 67.2mm floor is flat and nothing goes below z=0. The lid's plate is its own bed face and everything else stands up from it. The section renders show the profile.
- `designing-for-fdm/overhangs`: **holds**. There is no `potential-overhang` warning and no `allow()`. Contact pockets are pointed, channels have a 45deg roof (`channel_profile`), the V groove and barb are 45deg, and the notch is open at the top.
- `designing-for-fdm/round-tops`: **holds**. The only round hole in an upright wall is the lead hole. `bbox(battery_box.case.lead_hole)` gives 4 × 3.5 × 3.5mm, under the 5mm limit. The troughs open upward.
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof anywhere, and no `allow()`.
- `designing-for-fdm/walls`: **holds**. `min_wall()` passes on case and lid, with no `thin-wall` warning. Webs between features, measured:
  - end wall behind channel plus groove: 4 − 1.8 − 0.8 = 1.4mm (a check);
  - lead hole top to the pocket bottom: 7.4 − 5.95 = 1.45mm (a check);
  - lead hole bottom to the bed: 2.45mm (a check);
  - jumper channel to groove: 1.4mm;
  - plate and spring pocket apex to the rim: 2.25mm and 1.75mm.
  - `aicad review` lists only the arms (1.2–1.6mm, thin to flex), the fillet (1.25mm) and pad heights (1.3mm) under 2mm. Those are not walls under load and are named in the departures.
- `designing-for-fdm/hollow`: **holds**. `self.pocket` is one `Extrude(..., cut=True)` down from `body.end`, stopping at z=9.4 with a solid floor under the troughs. It is not a Shell.
- `designing-for-fdm/corners`: **holds**. The only loaded inside corner is the arm root, filleted at 1.25mm (`Fillet(self.fillet, ...)` in `Lid`). Cells bear on curved troughs, so no loaded corner exists. The unfilleted cavity corners are named under departures.
- `designing-for-fdm/flex`: **holds**. The arms flex in the xy plane, taper from 1.6mm to 1.2mm (check "the arm tapers: its tip is 80% of its root thickness or less"), have a 1.25mm root fillet (at least half the thickness), and are PETG. The check "the arm's root strain, 1.5 t y / L^2, is under 1%" passes. The arm is 12mm on a 1.6mm root, 7.5 times (typical 5). Bending across the layers is stated and the strain halved.
- `designing-for-fdm/bed-chamfer`: **holds**. `Chamfer(0.4*mm, edges_of=self.body.bottom)` in `Case` and `Chamfer(0.4*mm, edges_of=self.plate.bottom)` in `Lid`.
- `designing-for-fdm/standard`: **holds**. The AA sizes are named constants with their source, `AA_D`, `AA_L` and `AA_L_MIN` (IEC 60086-2 / ANSI C18.1M, size AA/LR6: 14.5 and 50.5mm largest, 49.2mm shortest length). The case's clearance is added on the mating side with `fit()` (0.15mm per side). The aicad catalog has no AA entry.

**mounting-and-bracing** (listed because the cell ports carry a load; this is no bracket)

- `mounting-and-bracing/load-stated`: **holds**. `cell_N.shell` states `load="up"` in its own axes, pointing into the face. There is no `load-unsupported` warning.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. There is no bracket, hook or shelf, and no `port-obstructed` or `load-on-brace` warning.
- `mounting-and-bracing/brace-below`: **not applicable**. No bracket.
- `mounting-and-bracing/arm-length`: **not applicable**. No shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. It hangs on no wall and is tucked into another object.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. No shelf.
- `mounting-and-bracing/hanging`: **not applicable**. Not wall-hung.
- `mounting-and-bracing/print-orientation`: **holds**. No `load-across-layers` warning. The case's only load is 92g of cells pressing down on a floor that lies on the bed.

**reviewing-a-design**

- `reviewing-a-design/intake`: **holds**. I re-read the user's words against the docstring: four AA cells, series about 6V, lid snaps on and comes off without tools, hole for two wires, nothing rattles. All are modelled. The compared alternative (friction lid) is one their words leave open. The AA sizes name their standard (IEC 60086-2 / ANSI C18.1M, from memory, since the catalog has no AA). The contact spring (7mm free, 2.5mm closed) is marked assumed, with no datasheet.
- `reviewing-a-design/views`: **holds**. I rendered and looked at the iso and front views, the top view, and sections through each joint or opening that matters:
  - `battery_box-front-section-xz.png`: the end walls, groove and barb, root fillet, chamfer, and the jumper channel.
  - `battery_box-front-section-xz-m14mm.png`: the lead hole and channel.
  - `battery_box-front-section-xz-8mm.png`: cell 3's axis, with its spring bay and plate end.
  - `battery_box-iso-section-yz.png`: the troughs, cells, pads and rails.
  - `battery_box-iso-section-xy-9.4mm.png`: the contact pockets and jumper channels at axis height.
  - `battery_box-iso-section-xy-4.2mm.png`: the lead channel and hole.
- `reviewing-a-design/sizes`: **holds**. See Measurements, with each command and result. Walls were measured between features from the cut bounding boxes, not taken from `min_wall()`.
- `reviewing-a-design/evidence`: **holds**. Every item above names a check by name, a measure, a render or a line of code. No fastener is used: the lid snaps, and the contacts are bought in. The check about the bay compares params but is tied to the spring bought-in numbers marked assumed; the checks about gaps are model measurements.
- `reviewing-a-design/break-checks`: **holds**. Overrides with `aicad build ... -o`:
  - `battery_box.case.spring_bay=2mm` fails the bay check;
  - `battery_box.lid.pad_h=0.5mm` fails the 4 pad gaps;
  - `battery_box.lid.gap=0.6mm` fails the rail gap and both arm gaps;
  - `battery_box.case.rib=0.8mm` fails the 2 rib checks;
  - `battery_box.case.end_wall=3mm` fails the channel and groove web check;
  - `battery_box.lid.arm_t_root=1.4mm` fails the taper check;
  - `arm_len=6mm` fails the strain check;
  - `battery_box.case.lead_drop=3.5mm` fails the hole-top web, and `=7mm` fails the hole-bottom web;
  - `battery_box.case.notch_h=2.5mm` fails the notch check.
  - `--strict` rebuilds at ±10% and reports 0 never-fail checks. The cell-sized params (`cell_d`, `cell_l` and the rest) are among the params it did not perturb; the cell gap checks are exercised by overriding `case.rib` or the lid's `gap`.
- `reviewing-a-design/objections`: **holds**. Objections, and how each was answered:
  - *Can the cells go in and come out?* A cell tilts in, plate end first, then the spring end drops past the spring: the cavity is open above (1.5mm of headroom over cell tops, the lid off) and the bay is 2.7mm. It lifts straight out, since nothing overhangs the plate end. This is argued from the sections, not modelled.
  - *Does it rattle?* No: each cell is 0.15mm clear of its trough (`gap` 0.15mm), 0.2mm under a pad, and sprung along its length. The check "the springs always press" holds, with 3.0mm of compression left at the shortest AA.
  - *Does the lid come off by hand?* A 14 × 3.2mm notch at the top of the front wall lets a fingernail under the lid's edge, and the barb is 45deg both ways, so it snaps on and pries off. This is from the model, not a pull test.
  - *Can the leads reach the hole?* The lead channel is 48mm long at 1.8mm deep, which holds a 1.6mm wire. The hole is at y = −14, clear of the arm (|y| ≤ 10) by 2.25mm.
  - *Is the strain real?* It is a 1.5·t·y/L² estimate with an assumed PETG allowance; a test print is still due.
  - *Does the box itself move in its host?* Assumed to be held by what it is tucked into; no mounting holes were asked for.
  - *Contact sizes and spring numbers:* unverified, with no datasheet; a test fit is due.
  - *Print:* case floor-down and lid plate-down print support-free by the lints. The 0.15mm trough clearance (hole prints about 0.2mm under) is not yet test-fitted.

## Measurements

- Cell fits its trough: `aicad measure parts/battery_box.py "distance(battery_box.cell_1.shell, battery_box.case.cradle)"` = 0.15mm, so the trough is 14.8mm for a 14.5mm cell.
- Four cells fit: `bbox(battery_box.cell_1)` = 50.5 × 14.5 × 14.5mm; four troughs span 62.8mm, `bbox(battery_box.case.troughs)` = 53.2 × 62.8 × 14.8mm.
- Spring bay: the cell spans x −23.9 to 26.6mm and the wall is at −26.6mm, so the bay is 2.7mm. The case's cavity is 53.2mm long.
- Pad over cell: `distance(battery_box.lid.pad_face, battery_box.cell_1.shell)` = 0.2mm.
- Lid rail to wall: `distance(battery_box.lid.lip_front, battery_box.case.inside_front)` = 0.3mm.
- Arm to end wall: `distance(battery_box.lid.arm_in_right, battery_box.case.end_left)` = 0.3mm.
- Hole for the two wires: `bbox(battery_box.case.lead_hole)` = 4 × 3.5 × 3.5mm (3.5mm round, `fit(2 × 1.6mm, "clearance")`), at y −15.75 to −12.25mm, z 2.45 to 5.95mm.
- Lead channel: `bbox(battery_box.case.lead_channel)` = 1.8 × 48 × 2.8mm.
- Jumper channel: `bbox(battery_box.case.jumper_a)` = 1.8 × 16 × 2.8mm.
- Snap groove: `bbox(battery_box.case.groove_left)` = 0.8 × 20 × 1.6mm.
- Finger notch: `bbox(battery_box.case.notch)` = 14 × 2 × 3.2mm.
- Overall: `bbox(battery_box)` = 65 × 67.2 × 20.15mm. Case 61.2 × 67.2 × 18.15mm, lid 65 × 67.2 × 14mm (lid z 6.15 to 20.15mm).
- Mass: `mass(battery_box)` = 139.0g with four cells (case 32.6g, lid 13.0g, cells 4 × 23.3g).
- Voltage: four cells at 1.5V in series give 6V. This is a check in the assembly (`c.cells * 1.5 == 6.0`) and the series layout is in the docstring; it is not measured on the model.

## Friction

- Wanted: a catalog entry for an AA cell (or any battery), and a spring contact, to model the contacts as bought-in parts. Had to write: my own `AACell` part with constants from IEC/ANSI from memory, and pockets plus a bill of materials for the contacts. Fix: add `AA` (and a battery-contact `Connector`-style item) to `aicad catalog`.
- Wanted: to state the cell's weight on the case's trough face with `load="down"`. Had to write: the load on the cell's curved `shell` port with `load="up"`, because `load-across-layers` fires on the case's curved trough even though it is a column in compression over a solid floor. Fix: let the lint's compression exemption apply to a curved loaded face, or say in `designing-an-object` that the mating-side port is the way. Once any port states a load, `mounting-and-bracing` is also listed for a box, which makes 8 irrelevant bracket items.
- Wanted: a clockwise or mirrored `Sketch.polygon`. Had to write: a `polygon()` helper that reverses a clockwise list. Fix: accept either winding, or have `.mirror()` for polygons.
- Wanted: to compute geometry rules (a 5× arm length, a web) in `checks()` with lengths multiplied. Had to write: ratios (`x / y`) because length × length is `unit-mismatch`. Fix: mention this in the skill's strain-formula example (decisions.md gives `1.5·t·y/L²` with no hint it cannot be written directly).
- Wanted: a plain `Sketch.polygon` or `Fillet` to round an arm root drawn as a polygon. Had to write: `Fillet(r, edges_between=(arm.side[5], plate.top))` plus a chamfer on the case's top edge, because the fillet intruded into the mating wall and `no_interference` failed. Fix: a root fillet that is part of the profile, and a `gap` hint in the snap decision text.
- Wanted: the arm's inner face as a named port. Had to write: `self.arm_right.side[5]`, an index found by trial for a polygon sketch. Fix: allow `key=` per point in `Sketch.polygon`, as `Sketch.path` has.
- Wanted: to read which webs `aicad review` flags beyond the first ten ("and 21 more webs under 2mm"). Had to write: `--json` and parse the evidence list, which is also truncated at 10 entries. Fix: print all, or add a `--all` flag. Also a flagged "web" can be a fillet's own radius (web 0.8mm between `plate.top` and `arm.side[5]` equalled the fillet radius): worth a note in the item text.
- Wanted: `aicad test --strict` to say which params it did not perturb and why. Had to write: nothing; the list ("not perturbed: cell_d, cell_l, ...") shows params that feed gaps are skipped, so my gap checks are exercised only through other params and overrides. Fix: say why a param is skipped.
- Wanted: a quick check of `aicad render` arguments in the CLI help; the section file names (`-m14mm`, `-8mm`) are easy to mistake for a bug. Had to write: nothing. Fix: none needed, noted.
- Wanted: bare `from battery_box import ...` in a second option file. Had to write: `from parts.battery_box import ...`. Fix: say so in the compare text of `designing-an-object` (the README's enclosure example shows it, the skill does not).

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/battery_box-2/project/out/battery_box-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/battery_box-2/project/out/battery_box-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/battery_box-2/project/out/battery_box-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/battery_box-2/project/out/battery_box-front-section-xz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/battery_box-2/project/out/battery_box-front-section-xz-m14mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/battery_box-2/project/out/battery_box-front-section-xz-8mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/battery_box-2/project/out/battery_box-iso-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/battery_box-2/project/out/battery_box-iso-section-xy-9.4mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/battery_box-2/project/out/battery_box-iso-section-xy-4.2mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/battery_box-2/project/out/compare/compare.png` (the snap lid against the friction lid)