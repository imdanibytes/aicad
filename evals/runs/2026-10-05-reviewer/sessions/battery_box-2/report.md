# Battery box (session battery_box-2): fdm, PETG

## Result

- **Builds:** yes. No error, no warning, no `deprecated` diagnostic, no info. `aicad test` on the project passes (1 part, 48 checks).
- **Checks passing:** 48/48. They are:
  - `min_wall()` on the case and the lid;
  - no_interference of each cell with the case and the lid, and of the lid with the case;
  - each cell's radial gap in its cradle (0.1 to 0.4mm);
  - the lid rib's gap over the cells (0.2 to 0.5mm);
  - the lid tongue's gap to the wall (0.2 to 0.4mm);
  - two wires through the hole (no_interference with the case and with each other);
  - 5 contact plates, each with a gap to its slot's back, a gap to its slot's floor, and no_interference with the case;
  - 4 cell-negative-end to spring-tip gaps and 4 cell-positive-end to plate gaps;
  - four snap-tongue checks (root strain, beam length, taper, root fillet) and one 6V check.
- **Warnings:** none.
- **Edit->build cycles:** about 12, of which 4 were failures.
  - `duplicate-name`: a port named like a feature (`cradle_i`). The message named it, so I renamed the port.
  - `bad-feature-args`: a feature name with a minus sign (`pocket_axis_-1`). I switched to `n`/`p` tags.
  - `unassigned-feature`: an inline `Datum` in `Cell`. I assigned it to `self`.
  - A check failed with "cannot multiply 3.3mm by 0.7mm", and `port-obstructed` fired on five ports. I rewrote the strain as `1.5*(t/L)*(y/L)` and moved the ports to faces nothing stands on.
  - The other cycles were additions: wires, finger notch, slot-floor gaps, cell params, docstring.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, reviewing-a-design.
- **Matches the conventional design:** partially.
  - The box is a four-cradle row with spring and flat contact plates, series links at alternate ends, a wire gutter and hole at the free-terminal end, and a snap lid.
  - Short of yes, by the author:
    - No +/- marks on the cells' positive ends. aicad has no text feature, so this is the language.
    - The AA size, contact plates and springs are assumed values (see Friction).
    - The snap's holding force is not computed.
  - By the guidance: the snap lid has no skill. The only snap rules are one line each in designing-for-fdm and fitting-parts, and `housing-electronics` assumes a board and screws.

## Design

Pieces, in `parts/battery_box.py`:
- **case** (PETG, printed floor down): a Box with a 2mm floor and one pocket cut from the top to the cell axes. Four half-round cradles of 14.8mm (the 14.5mm cell plus [fits] 0.3mm, from `fit(CELL_D, "clearance")`), 1.5mm dividers, 4mm end walls, 2.4mm side walls, 19mm high.
  - Five 0.3mm slots in the end walls, open at the top, hold the contact plates.
  - End wall A has a wire gutter above the plates and a 4.3mm hole through the 1.5mm of wall outside it.
  - Each long wall has two 45deg-roofed pockets for the snap barbs.
  - End wall B has a finger notch under the lid's edge.
- **lid** (PETG, printed outside face down, joined to `case.rim` by `joint()`): a 2.5mm plate, a hold-down rib at x=0, and four snap tongues. Each tongue lies in the plate's plane outside a long wall: 2.2mm at the root tapering to 1.6mm, 12mm of free beam, a 1.1mm root fillet. A lug hangs from each tongue tip and carries a 45deg barb into the pocket.
- **4 cells** (process none, custom material `alkaline_aa`, 22.9g each): lie in the cradles and are placed in the middle, so the clearance can be measured.
- **5 contact plates** (process none, steel, 0.3mm): drop into the slots from above. Four carry a spring (8mm coil, 5.5mm compressed) on the negative end.
- **2 wires** (process none, custom material `wire`): modelled only as the stretch through the hole.
- Series wiring:
  - Cells alternate ends, so cell 1's negative and cell 4's positive are both at end A. Those are the wire terminals.
  - Links: 1+ to 2- at B, 2+ to 3- at A, 3+ to 4- at B.
  - Four 1.5V cells give 6.0V.

Options:
- **Layout.** I chose a row of four. Rejected: a 2x2 block (the lower cells cannot be dropped in or reached from the top) and a tube (202mm long).
- **Lid, modelled both ways.** Chosen: (a) snap tongues outside the walls. Rejected: (b) a friction lip in `options/battery_box_lip.py`, kept outside `parts/`.
  - `aicad compare parts/battery_box.py --option "lip options/battery_box_lip.py"`:

    | option | size | mass | parts | checks |
    |---|---|---|---|---|
    | snap | 64 x 73.5mm | 153.373g | 13 | 48 |
    | lip | 64 x 68.5mm | 152.992g | 13 | 43 |
  - The sheet has no retention figure. I chose the snap because a lip holds by friction alone and loosens, so the snap costs 5mm of width for a lid that stays on. Screws need a tool, so they were not an option.

Departures from a skill's convention:
- No standoffs, board or screwed lid, because this is a cell holder (housing-electronics).
- Tongues lie in the lid's plane outside the walls, so they flex along the layers. The lug that hangs from each tongue is pulled across the layers when the lid is lifted; the load is small.
- The lid's tongue bottom edges are not chamfered (the plate's are).

## Check items

designing-an-object:
- `designing-an-object/intake`: **holds**. The docstring lists purpose, load, lid, wires, nothing-rattles, fancy, process and material, and sizes, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring names three layouts and the lid options. Both lid structures are modelled and `aicad compare` is cited with its numbers (see Design).
- `designing-an-object/pieces`: **holds**. One Part per piece (Case, Lid, Cell, Contact, Wire) and an Assembly `BatteryBox`. The printed parts take fdm/petg from the project; the bought-in ones declare `process = "none"` and their own material.
- `designing-an-object/loads`: **holds**, free-standing with none stated.
  - Nothing carries or is carried through a port. The lid is a closure resting on the `rim` datum.
  - `aicad build` raises no `load-unsupported`, `load-unstated` or `load-on-brace` warning.
- `designing-an-object/skills-answered`: **holds**. Every item of designing-an-object, designing-for-fdm and reviewing-a-design is answered below.
- `designing-an-object/checks-pass`: **holds**. `aicad build` gives "ok — 48 checks passed" with no warnings, and `aicad test` passes.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See Design, "Departures", and the docstring's last paragraphs.

designing-for-fdm:
- `designing-for-fdm/orientation`: **holds**. The docstring says the case floor is on the bed and the lid's outside face is on the bed, rib and lugs up, and why. Each part is modelled in its print pose; the default +z applies.
- `designing-for-fdm/layers`: **holds**. The tongues are the only flexing parts and lie in the lid's plane, so they bend along the layers. No `load-across-layers` warning (the build is clean). The lug's pull across the layers is stated in the docstring.
- `designing-for-fdm/bed-face`: **holds**. `out/battery_box.case-bottom.png` shows one flat 64 x 68.5mm face with nothing below it. The lid's plate-down face is the same (`out/battery_box.lid-top.png`).
- `designing-for-fdm/overhangs`: **holds**. No `potential-overhang` warning and no `allow()`. The cradles are cut from above, the slots and gutter and finger notch are open at the top, and the barbs and pockets have 45deg faces.
- `designing-for-fdm/round-tops`: **holds**. The only hole in an upright wall is the 4.3mm wire hole, under the 5mm limit (`aicad measure ... "battery_box.case.wire_hole.side.diameter"` gives 4.3mm). The cradles are open to the top.
- `designing-for-fdm/bridges`: **not applicable**. No flat roof exists; the build has no overhang warning and uses no `allow()`.
- `designing-for-fdm/walls`: **holds**. `min_wall()` passes on the case and the lid, and there is no `thin-wall` warning. Measured between features:
  - floor under cradle: 2mm (`distance(battery_box.case.seat_0, battery_box.case.body.bottom)`);
  - divider: 1.5mm (`distance(battery_box.case.seat_0, battery_box.case.seat_1)`);
  - pocket to cavity: 1.4mm (`distance(battery_box.case.pocket_pp.side[0], battery_box.case.cavity.side[+v])`);
  - gutter to outside: 1.5mm (`distance(battery_box.case.wire_gutter.side[-u], battery_box.case.body.left)`);
  - hole to wall top: 1.85mm (`distance(battery_box.case.wire_hole.side, battery_box.case.body.top)`);
  - finger notch to slot: 1.7mm (`distance(battery_box.case.finger_notch.side[-u], battery_box.case.slot_3.side[+u])`).
- `designing-for-fdm/hollow`: **holds**. The cradles are one pocket cut from the top (`Extrude(..., cut=True)`, line 180) over a 2mm solid floor, not a Shell.
- `designing-for-fdm/corners`: **holds**. Nothing here is on a load path except the tongue root, which has a 1.1mm fillet. The cradle corners are cell-shaped, not load-bearing.
- `designing-for-fdm/flex`: **holds**. The tongues flex in the bed plane, taper 2.2 to 1.6mm, have a 1.1mm root fillet, and are PETG.
  - Four checks name them: `Lid.checks` strain under 2%, beam at least 5x root, taper, and fillet at least half the root.
  - Strain is about 1.4% at 0.7mm barb engagement. I assumed 2% for PETG, since the skill's table lists only PLA and nylon.
- `designing-for-fdm/bed-chamfer`: **holds**, with one exception stated. `Chamfer(0.5mm)` is on the case bottom and the lid plate's bottom edges (lines 178 and 245). The tongues' own 2.2mm-thick bottom edges stay sharp, and the docstring says so.
- `designing-for-fdm/standard`: **not applicable**. No published standard sets a dimension other than the AA's IEC 60086-2 outer size.

reviewing-a-design (applied by me, not a sub-agent):
- `reviewing-a-design/intake`: **holds**, with one gap.
  - Four AA, series, 6V, no-tools snap lid, the wire hole, nothing rattling and PETG are each in the model (see Measurements and the checks above).
  - The lid alternative, a friction lip, is one the words leave open.
  - Gap: the AA's 14.5 x 50.5mm, the spring and the plate sizes come from memory of IEC 60086-2 and typical values. The catalog has no AA (`aicad catalog AA` answers "no catalog item matches 'AA'"), so no datasheet was available. The docstring says so.
- `reviewing-a-design/views`: **holds**. All under `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/battery_box-2/project/out/` (see Renders). Each view and what it shows:
  - `battery_box-iso.png`, `battery_box-front.png` and `battery_box-top.png`: the whole box.
  - `battery_box-iso-section-yz.png`: the four cradles and cells across.
  - `battery_box-iso-section-yz-20.5mm.png`: through the snap pockets and lugs.
  - `battery_box-iso-section-yz-31mm.png`: through the finger notch.
  - `battery_box-iso-section-xz.png`: through the wire hole, gutter and wires.
  - `battery_box-iso-section-xz-m8.15mm.png` and `battery_box-iso-section-xz-8.15mm.png`: lengthwise through two cells, springs and plates.
  - `battery_box-iso-section-xy-15mm.png`: the hole and gutter in plan.
  - `battery_box-iso-section-xy-9.4mm.png`: the cells at the axes.
  - `battery_box.case-bottom.png` and `battery_box.lid-top.png`: the bed faces.
  - `compare/compare.png`: the two lid options.
- `reviewing-a-design/sizes`: **holds**. Commands and results are in Measurements; the walls are measured between features under `walls` above.
- `reviewing-a-design/evidence`: **holds**.
  - Every item above names a check, a measure, a render or a line of code.
  - Cells, plates, springs and wires are followed end to end by the gap and no_interference checks; there is no screw.
  - No check compares params with params except the 6V one, the tongue strain/length/taper/fillet checks, and the wire-hole check. Those cannot be measured on a solid; the tongue ones are named with their rule.
- `reviewing-a-design/break-checks`: **holds**, tried with `-o` overrides unless marked.
  - `-o battery_box.case.side_wall=1.0mm`: min_wall fails.
  - `-o battery_box.lid.flex_l=4mm` and `flex_l=8mm`: strain and length fail, and `no_interference(lid, case)` fails.
  - `-o battery_box.lid.root_t=1.4mm`: the taper check fails, and the lug overhang warning fires.
  - `-o battery_box.lid.root_fillet=0.3mm`: the fillet check fails.
  - `-o battery_box.lid.rib_h=3mm`: the rib gap and four cell/lid interference checks fail.
  - `-o battery_box.lid.depth=66mm`: the lid/case overlap and the tongue gap fail.
  - `-o battery_box.cell_0.diameter=15mm`: `no_interference(cell_0, case)` fails. `diameter=13.5mm`: the rattle gap (0.65mm) fails.
  - `-o battery_box.cell_1.length=49mm`: the spring-tip gap fails (1.5mm).
  - `-o battery_box.case.wire_od=0.5mm`: both wire `no_interference` checks fail.
  - Contact plates: no `-o` moves them, so I tried edited copies (since deleted). Moving plate 1 by 0.5mm failed its slot-back and spring-tip gaps; raising plate 3 by 3mm failed its slot-floor gap.
  - The 6V check (`len(cells)*1.5 ≈ 6`) fails only if a cell is removed from the code, not by an override. It is weak and I keep it only for the given "about 6 volts".
- `reviewing-a-design/objections`: **holds**, walked through:
  - **Made:** both parts print without supports (no overhang lint); the lid is face down with its lugs up.
  - **Put together:**
    - Plates drop from above into slots open at the top (`bbox(battery_box.case.slot_3)` runs to z=19mm).
    - Wires lay in the gutter, which is open at the top, before the lid goes on.
    - Cells drop from the open top. Pressing them in compresses the springs about 2.5mm (8mm free to 5.5mm compressed), as in any 4xAA holder; this is argued, not modelled.
    - The lid lowers straight down. The barbs have 45deg lead-ins to ride over the wall edge, with 0.7mm engagement.
  - **Used:**
    - Springs preload each cell lengthwise.
    - Radial play is 0.15mm a side at 14.5mm (`distance(battery_box.cell_0.side, battery_box.case.seat_0)` = 0.15mm).
    - The rib stands 0.35mm over the cells.
  - **Taken apart:** a nail in the finger notch at end B (12mm wide, 2mm deep) lifts the lid edge. The catch faces slope 45deg, so a lifted barb is pushed outward. The retention force is not computed, so a test print is still due.
  - **Objections, left open or accepted:**
    - No +/- polarity marks on the case (aicad has no text feature). A cell inserted backwards is not prevented.
    - No strain relief on the wires beyond the gutter.
    - The tongues add 5mm of width (2.5mm each side) to a box meant to be tucked away. Option (b) is 5mm narrower but holds by friction only.
    - A thinner cell (13.5mm) has up to 0.65mm radial play and is held only by its spring.
    - The lid's 2.5mm plate is large (64 x 68.5mm) and may warp when printed.

## Measurements

- Four AA cells: `aicad measure parts/battery_box.py "bbox(battery_box.cell_0)" "bbox(battery_box.cell_3)" --root .../project` gives 14.5 x 14.5 x 50.5mm for each, at y=-24.45 and +24.45mm.
- 6V: four 1.5V cells in series. This is the check "four cells in series give about 6V" and the series wiring in the docstring; aicad cannot measure voltage.
- Lid snaps on: `"distance(battery_box.lid.beam_inner, battery_box.case.outside_back)"` = 0.3mm. The barb (`"bbox(battery_box.lid.barb_pp)"`) reaches y=33.55mm into the wall; its pocket (`"bbox(battery_box.case.pocket_pp)"`) goes in to y=33.25mm, so engagement is 0.7mm with 0.3mm spare.
- Hole for the two wires: `"battery_box.case.wire_hole.side.diameter"` = 4.3mm, against two 2.0mm wires (assumed 22 AWG). `no_interference(wire_k, case)` passes.
- Nothing rattles, in the middle-of-cradle model:
  - `"battery_box.case.cradle_0.side.diameter"` = 14.8mm.
  - `"distance(battery_box.cell_0.side, battery_box.case.seat_0)"` = 0.15mm.
  - `"distance(battery_box.lid.rib_face, battery_box.cell_0.side)"` = 0.35mm.
  - `"distance(battery_box.cell_0.start, battery_box.a1.tip)"` = 0mm, and `"distance(battery_box.cell_1.start, battery_box.a23.back)"` = 0.3mm (the plate's thickness).
- Overall: `"bbox(battery_box.case)"` = 64 x 68.5 x 19mm; `"bbox(battery_box.lid)"` = 64 x 73.5mm; `"mass(battery_box)"` = 153.373g (`"mass(battery_box.case)"` 35.8843g, `"mass(battery_box.lid)"` 15.1969g, `"mass(battery_box.cell_0)"` 22.9324g).

## Friction

- Wanted: an AA cell from the catalog. Had to write: `Cell` with constants from memory of IEC 60086-2 (14.5 x 50.5mm), plus assumed spring and plate sizes. Fix: add AA, AAA, 18650 and 9V cells (with their IEC sizes) and a battery-contact item to `aicad catalog`.
- Wanted: a skill for a snap lid on a box (barb, pocket, tongue, release). Had to write: barb and pocket polygons and the tongue geometry from the three snap lines in designing-for-fdm and fitting-parts. Fix: a snap-fit section in designing-for-fdm with a worked tongue-and-pocket example, including the 45deg catch for printing and the flex direction with the lug's pull across the layers.
- Wanted: a part's name inside a loop such as `pocket_axis_-1`. Had to write: `n`/`p` name tags. Fix: allow signed or numeric suffixes in `self.add`, or say in the docs that names must be identifiers.
- Wanted: `Datum.frame(...)` inline in `.on()` for a cell's axis. Had to write: assign it to `self` first. Fix: the "inline datum" error is clear, but the README's Cell/Wire patterns could show a `self.axis` datum for a side-lying Extrude.
- Wanted: a cut that runs along +n. Had to write: `normal="-x"` to cut toward +x, and `normal="+x"` to cut toward -x. Fix: say in `aicad help frames` that a cut runs against the sketch's n.
- Wanted: a section/length quantity `1.5*t*y/L**2`. Had to write: `1.5*(t/L)*(y/L)`. Fix: the error message is clear, but designing-for-fdm's snap note could give the formula in a form that works.
- Wanted: to measure a cell touching a plate or spring without a `port-obstructed` warning. Had to write: ports on the plate's back and on the spring's tip, with the gap offset by the plate's thickness. Fix: a measure-only port flag, or `port-obstructed` ignoring ports used only in `gap()`.
- Wanted: embossed +/- polarity marks. Had to write: nothing (left as an open objection). Fix: a text or emboss feature.
- Wanted: to count the reviewing-a-design check on the break-tests of contact placement. Had to write: edited copies of the file, since `-o` only reaches params. Fix: allow `-o` on a placement offset, or on a joint's offset.
- Wanted: a compare number for a snap's holding force. Had to write: a verbal argument. Fix: a retention-force estimate in `compare`, or a snap check helper (beam deflection, force, strain).

## Renders

All under `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/battery_box-2/project/out/`:
- `battery_box-iso.png`
- `battery_box-front.png`
- `battery_box-top.png`
- `battery_box-iso-section-yz.png`
- `battery_box-iso-section-yz-20.5mm.png`
- `battery_box-iso-section-yz-31mm.png`
- `battery_box-iso-section-xz.png`
- `battery_box-iso-section-xz-m8.15mm.png`
- `battery_box-iso-section-xz-8.15mm.png`
- `battery_box-iso-section-xy-15mm.png`
- `battery_box-iso-section-xy-9.4mm.png`
- `battery_box.case-bottom.png`
- `battery_box.lid-top.png`
- `compare/compare.png`
- `compare/compare.md`

Files: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/battery_box-2/project/parts/battery_box.py`, `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/battery_box-2/project/project.toml`, `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/battery_box-2/project/options/battery_box_lip.py` and `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/battery_box-2/project/.gitignore`.