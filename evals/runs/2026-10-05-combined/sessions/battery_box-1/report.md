# Battery box (session battery_box-1): FDM, PETG

## Result

- **Builds:** yes. `aicad build parts/battery_box.py` gives "ok — 37 checks passed", with no error and no `deprecated`. `aicad test <project>` passes.
- **Checks passing:** 37/37.
  - Case: min_wall, snap-groove wall, 2mm floor under the cradles, thumb-notch wall, wire hole fits both wires and is 5mm or less.
  - Lid: min_wall, tongue strain, tongue length, root fillet.
  - Assembly, no_interference: lid/case, and case/lid against each of 4 cells.
  - Assembly, gap(): 4 x cell-to-cradle, 4 x lid-over-cell, 8 x contact room at the cell ends, 3 x lip clearance.
- **Warnings:** two, both allowed narrowly with a reason, none unallowed.
  - `load-across-layers` on `case.cradle`. The load is the cells' weight pressing "down" into a cradle whose floor is solid PETG to the bed. That is compression, not a pull on the layers, so the lint misfires.
  - `port-obstructed` on `lid.lip_front`. Nothing is joined there; the port exists only so a `gap()` can measure the lip to the wall. The plate is the lip's base and the slit is a cut.
  - Neither could be fixed by geometry. The first would not pass on a curved face. The second fires on any lip face the snap slit crosses.
- **Edit->build cycles:** about 19. The failures and how I found each fix:
  - a list of datums was refused (`bad-feature-args`): the message named it;
  - `load-across-layers` on the cradle: allowed with a reason, after trying a per-cell port;
  - `gap` on a frame port refused: it needs a face, so I used the lip's faces;
  - `port-obstructed` on the lip face: allowed with a reason;
  - length x length is not allowed in the strain formula: I used (t/L)*(y/L), as the message said;
  - lid/case overlap after I added a side margin and deeper lip: the nib's height was measured from the lip tip, not the seat; I read it from the overlap volume and a section render;
  - web 1.05mm and then 0.25mm over the groove (found with `aicad review`): I moved the groove 1.3mm below the rim, which needed a deeper lip and a 1.5mm margin so the lip clears the outer cells;
  - the 2x2 option's checks failed (they were written for cradles): I gave it its own `checks()`;
  - `--strict` budget: I cut the perturbed params to 11 so the default 24 rebuilds covers them.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, mounting-and-bracing, reviewing-a-design. mounting-and-bracing is listed only because of the allowed `load-across-layers` lint. housing-electronics and fitting-parts are not listed.
- **Matches the conventional design:** yes, with the gaps below.
  - It is the conventional 4xAA holder: cells in a row, alternate ones turned round so both terminals and one wire hole are at one end, a snap lid, PETG.
  - Not modelled (author, partly language): the bought-in contact springs and plates have no slots in the end walls, and there are no polarity marks. Both are named in the docstring. The contacts are in the bill of materials and only their end room is modelled and checked.
  - Tongue strain is computed, not tested. No skill gives a PETG strain limit.

## Design

- **Case** (fdm, PETG, printed floor down).
  - A tub 63.3 x 70.6 x 17mm with 2.4mm walls and a 2mm floor. One pocket is cut down from the top to the cells' axis, then four round cradles are cut, 14.8mm across (`fit(14.5mm, "clearance")`), on a 16mm pitch with 1.2mm ribs.
  - A 3.5mm wire hole through the -x end wall, a 12mm thumb notch in the +x wall, and a V-groove 16mm long and 0.7mm deep inside each long wall.
  - Bottom edges have a 0.4mm chamfer.
  - The lid joins it by `joint(case.rim, lid.seat)`.
- **Lid** (fdm, PETG, printed outside face down).
  - A 2mm plate, a lip 1.6mm thick and 3.8mm deep standing 0.25mm clear of the walls, and two snap tongues.
  - Each tongue is a strip of plate and lip cut free by a U-shaped slit. It is 14mm long, tapers from 2.0 to 1.6mm, has a 1mm root fillet, and carries a nib 0.6mm proud with 40deg flanks.
  - The nib sits in the case's groove.
  - Bed edge has a 0.4mm chamfer.
- **4 x AACell** (`process = "none"`, material `aa_cell`, 2.76g/cm3 so each weighs 23.0g). Each is a 14.5 x 50.5mm cylinder, the IEC 60086 R6 maximum, placed with `.at()` in the cradles.
- **Bought in, not modelled:** spring contacts, contact plates and two 22AWG wires.
- **Options considered.** `aicad compare parts/battery_box.py --option "block options/battery_box_2x2.py"` (the sheet is `out/compare/compare.md`):

  | | Row (chosen) | 2x2 block |
  |---|---|---|
  | Size | 63.3 x 70.6 x 19mm | 63.3 x 37.4 x 33.8mm |
  | Mass with cells | 138.7g (46.6g PETG) | 122.5g (30.5g PETG) |
  | Checks | 37/37 | 21/21 |

  - The block has half the footprint and 16g less plastic.
  - It has no cradles: the lower cells are held only by walls and neighbours, and the lid presses only the upper two. I chose the row because each cell is held by its own shape (the point of "nothing rattles") and because it is only 19mm tall.
  - The block option is in `options/battery_box_2x2.py`, out of `parts/`.
  - Lid by friction only, or screwed on, were considered and not modelled: the user asked for no tools.
- **Departures from a skill's convention:**
  - housing-electronics snaps or screws its lid. Here the tongues are cut in the lid's own plane, so they flex in the bed's plane, as designing-for-fdm asks.
  - The nib is a 0.6mm bump on a 1.6mm lip (2.2mm solid), which `aicad review` reads as a 0.6mm "web".
  - The slit leaves 1.45mm of plate outside it, and the thumb notch leaves 1.2mm of wall (min_wall). None of them carries a screw or clamp load.

## Check items

**designing-an-object**
- `designing-an-object/intake`: **holds**. The docstring's "Intake" lists purpose, load, wiring, lid, rattle, process, wires and size, each marked given or assumed.
- `designing-an-object/options`: **holds**. Two structures were both modelled and compared (numbers above); the friction and screw lids are discussed in the docstring.
- `designing-an-object/pieces`: **holds**. Case, Lid and 4 cells are Parts, each with process and material (the project default fdm/petg, and `process = "none"` / `aa_cell` on the cells). The Assembly `BatteryBox` places them with `joint()` and `.at()`.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows `case.cradle load -z (down)` and `cell_N.side load +z (up)`. The lid's seat is a closure and states none. No `load-unsupported` or `load-unstated`. `aicad review` still lists the lid as "no port states a load"; a lid resting on its box needs none.
- `designing-an-object/skills-answered`: **holds**. This section.
- `designing-an-object/checks-pass`: **holds**. 37/37 pass, `aicad test` passes, and the 2 warnings are allowed narrowly.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Departures are in the docstring and in Design above.

**designing-for-fdm**
- `designing-for-fdm/orientation`: **holds**. The docstring's "How it prints" puts the case floor-down and the lid outside-face-down. Both are modelled that way: `bbox(case)` has min z = 0 and `bbox(lid)` has min z = 0 (`aicad measure parts/battery_box.py:Lid "bbox(lid)"`).
- `designing-for-fdm/layers`: **holds**. The tongues flex sideways in the bed's plane (`out/lid-top.png`, the U slits). The only `load-across-layers` warning is the allowed cradle compression load.
- `designing-for-fdm/bed-face`: **holds**. The case floor is a flat 63.3 x 70.6mm face and the lid plate a flat 66 x 66mm face. Nothing reaches below z = 0; see `out/case-bottom.png` and `out/lid-bottom.png`.
- `designing-for-fdm/overhangs`: **holds**. No `potential-overhang` warning, no `allow()` for it. The nib and groove flanks are 40deg from vertical, and the cradles are bowls cut from above.
- `designing-for-fdm/round-tops`: **holds**. The only hole is the wire hole: `aicad measure parts/battery_box.py "battery_box.case.wire_hole.wall.diameter"` = 3.5mm, under 5mm. Check "wire hole ... 5mm or less across".
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof, and no `allow(potential-overhang)`.
- `designing-for-fdm/walls`: **holds**. min_wall() passes for both parts and there is no thin-wall warning. Walls are 2.4mm, floor 2mm, lid plate 2mm, tongue 1.6 to 2.0mm, notch wall 1.2mm. `aicad review` reports its `walls` item as "fails" only for the nib, read as a 0.6mm web, and for webs under 2mm at the notch and the slit rim. All are explained above and none carries a screw or clamp load.
- `designing-for-fdm/hollow`: **holds**. One pocket plus cradles cut down from the top, with no `Shell`. The floor is a solid 2mm (check "a solid floor of 2mm or more under the cradles").
- `designing-for-fdm/corners`: **holds**. The only inside corner on a load path is the tongue root, rounded 1.0mm (`root_fillet`).
- `designing-for-fdm/flex`: **holds**. The tongue flexes in the bed's plane, tapers 2.0 to 1.6mm (`ya_root`/`ya_tip` in `Lid.build`), has a 1.0mm root fillet (check "root is rounded to half its thickness"), and is PETG. Strain is 0.54% (check "root strain stays under 0.8%").
- `designing-for-fdm/bed-chamfer`: **holds**. `Chamfer(0.4*mm, edges_of=body.bottom)` in Case and `edges_of=plate.bottom` in Lid (`bed_edge`).
- `designing-for-fdm/standard`: **not applicable**. The box mates with the IEC 60086 R6 cell, whose maximum sizes are named constants `CELL_D` and `CELL_LEN` with the standard on their lines. The box is not itself made to a published standard.

**mounting-and-bracing** (listed only because of the allowed lint)
- `mounting-and-bracing/load-stated`: **holds**. The cradle states "down" and the cells "up"; see `inspect`.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. No bracket or hook, and there is no `port-obstructed` or `load-on-brace` on a loaded port.
- `mounting-and-bracing/brace-below`: **not applicable**. No brace.
- `mounting-and-bracing/arm-length`: **not applicable**. No shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. Nothing is wall-mounted.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. No shelf.
- `mounting-and-bracing/hanging`: **not applicable**. Nothing is hung.
- `mounting-and-bracing/print-orientation`: **not applicable**. It is a box, not a bracket or hook. The one `load-across-layers` is allowed (compression).

**reviewing-a-design**
- `reviewing-a-design/intake`: **holds**. I re-read the user's words against the docstring.
  - Four AA cells in series, about 6V, a snap lid that opens by hand, one wire hole, nothing rattles, fdm/PETG: all are in the model.
  - Cell size, wire size and end-room contacts are marked assumed, with their sources named (IEC 60086-2 R6; no catalog item).
  - The 2x2 compared against is one the user's words leave open.
- `reviewing-a-design/views`: **holds**. Renders looked at, all in `project/out/`:
  - `battery_box-iso.png` and `battery_box-front.png` show the whole box;
  - `battery_box-along-x-section-yz-m3mm.png` is a section through a nib and groove, with the cells in their cradles;
  - `battery_box-iso-section-xz.png` is a section through the wire hole end and the notch end;
  - `battery_box-top-section-xy-14.7mm.png` is a plan section through the nib, groove and tongue slits;
  - `lid-top.png`, `lid-iso.png`, `case-iso.png` and `case-top.png` show each part as printed.
- `reviewing-a-design/sizes`: **holds**. See Measurements. Webs around features, measured:
  - groove roof to rim: `distance(battery_box.case.groove_0.side, battery_box.case.body.top)` = 1.3mm;
  - groove floor to outside: `distance(battery_box.case.groove_0.side, battery_box.case.body.back)` = 1.7mm;
  - wire hole to the top of the wall: `distance(battery_box.case.wire_hole.wall, battery_box.case.body.top)` = 3.85mm;
  - wire hole to the bed: `distance(battery_box.case.wire_hole.wall, battery_box.case.body.bottom)` = 9.65mm;
  - wire hole to the nearest cut, `distance(battery_box.case.wire_hole.wall, battery_box.case.channels[1].side)` = 0.34mm. This is only the gap on the end wall's inner face, over solid wall behind it.
- `reviewing-a-design/evidence`: **holds**. Every item above cites a check by name, a measure or a render. There is no fastener.
- `reviewing-a-design/break-checks`: **holds**. Each check was broken with `-o` and failed. The first column lists the parts to override; `battery_box.` is the prefix.

  | Override | What failed |
  |---|---|
  | `battery_box.case.wall=1.8mm` | min_wall, groove wall, notch wall |
  | `battery_box.lid.tongue_len=8mm` | strain 1.64%, length ratio |
  | `battery_box.lid.root_fillet=0.5mm` | root fillet |
  | `battery_box.case.top_gap=1mm` | 4 lid-over-cell gaps |
  | `battery_box.lid.gap=0.6mm` | 3 lip gaps |
  | `battery_box.case.end_room=2mm` | 8 contact-room gaps |
  | `battery_box.case.wire_d=2.6mm` | wire hole |
  | `battery_box.case.floor_t=1mm` | floor |
  | `battery_box.case.notch_depth` | no longer a param (it became a constant to fit the strict budget); the notch-wall check was broken earlier with `case.notch_depth=1.8mm` and failed |
  | `[fits] clearance = 0.8mm` in a scratch copy of the project (deleted) | cradle-clearance and lid-over-cell gaps |

  `aicad test --strict` (default 24 rebuilds, 22 used) still warns `check-never-fails` on 12 of 26 checks. I keep each, for these reasons:
  - Cell-to-cradle gap (4 warnings, one per cell): the clearance comes from the project's `[fits] clearance`, not a length param. The break with 0.8mm above shows it can fail.
  - Lid-over-cell gap (4 warnings): the rule is 0.5mm and the design is 0.35mm. Perturbing `top_gap` by 10% stays inside the rule, but 1mm breaks it.
  - Snap-groove wall, 1.7mm against 1.2mm: a deliberate 0.5mm margin, in the check's name.
  - Wire hole: sized from the wire by construction, so only the 5mm cap can fail.
  - Tongue strain, 0.54% against 0.8%: a deliberate third of margin, in the check's name.
  - Tongue length, 14mm against 10mm: a deliberate 40% margin, in the check's name.
- `reviewing-a-design/objections`: **holds**, with the open ones named. The object's life walked:
  - Made: case open side up and lid face down (`out/case-top.png`, `out/lid-top.png`).
  - Assembled: cells drop into the cradles through the open pocket, 58.5 x 65.8mm and open to z = 17 (`bbox(battery_box.case.pocket)`). The lid pushes down, and the nibs ramp over the rim by flexing 0.35mm into the inner slit, which is 1.4mm wide at the root and 1.8mm at the tip.
  - Used: wires exit the 3.5mm hole (`bbox(battery_box.case.wire_hole)`) with a 4mm end room to cross.
  - Taken apart: a thumb notch lifts the lid, and the 40deg flanks release the nibs.
  - Objections, answered or left open:
    - the contact plates have no slots (left open: needs the contacts' datasheet);
    - no polarity marks (left open);
    - the lid has 0.25mm lateral and about 0.1mm vertical play; the cells themselves hold at 0.15mm in their cradles (accepted);
    - snap retention is not tested, so a test print is due;
    - the strain limit used is the PLA bound, and PETG's is not in any skill (conservative);
    - the end room is assumed 3.8mm.

## Measurements

The user gave counts and no sizes: four AA cells, one wire hole, a snap lid, nothing rattles. Each measured on the built model:

- Four cells, each the AA size: `aicad measure parts/battery_box.py "bbox(battery_box.cell_0)"` gives size 50.5 x 14.5 x 14.5mm at y = -24. The cells sit at y = -24, -8, 8 and 24.
- Cell mass: `"mass(battery_box.cell_0)"` = 23.0158g.
- Whole box: `"bbox(battery_box)"` gives 63.3 x 70.6 x 19mm.
- Cradle diameter: `"battery_box.case.channels[0].side.diameter"` = 14.8mm.
- Wire hole: `"battery_box.case.wire_hole.wall.diameter"` = 3.5mm, for two 1.6mm wires side by side.
- Nothing rattles:
  - `"distance(battery_box.cell_0.side, battery_box.case.cradle)"` = 0.15mm;
  - `"distance(battery_box.cell_1.side, battery_box.lid.underside)"` = 0.35mm;
  - `"distance(battery_box.cell_0.end_a, battery_box.case.inside_left)"` = 4mm of contact room;
  - lip to long wall, `"distance(battery_box.lid.lip_front, battery_box.case.inside_front)"` = 0.25mm.
- Snap: `"bbox(battery_box.case.groove_0)"` gives 16 x 0.7 x 2.0mm with z 13.7 to 15.7. `"bbox(battery_box.lid.nib_0)"` gives 6 x 0.6 x 1.8mm with z 13.8 to 15.6. The nib sits inside the groove with 0.1mm of height to spare and 0.35mm of depth.

## Friction

- Wanted: a load on the cradle that bears the cells' weight. Had to write: `load="down"` plus `allow("load-across-layers", on=self.cradle, ...)`. The lint fires on a curved face the cells press toward the bed, and it also pulls in mounting-and-bracing (a bracket and hook skill) for a plain box. Fix: have the lint exempt a load pressing toward the bed on a curved cut face, or list mounting-and-bracing only for a load across a wall face.
- Wanted: a port on a lip's outer face for `gap()`. Had to write: `allow("port-obstructed", on=self.lip_front, ...)`. The lint counts the plate and a slit as standing on the face. Fix: let a face used only by `gap()` be exempt, or let `gap()` take a frame port. It refuses one: "expected a face".
- Wanted: `strain = 1.5 * t * y / L**2`. Had to write: `1.5 * (t / L) * (y / L)`. The first fails with "cannot multiply 3mm by 0.35mm". Fix: the README should say lengths times lengths are refused and show this workaround in its Measuring or checks section.
- Wanted: `aicad test --strict` to cover every param. Had to write: fewer length params, since the default is 24 rebuilds (12 params) and an assembly that forwards params to its children counts each twice. Fix: say in `aicad test --help` that a design over 12 length params needs `--strict-rebuilds`, and that params forwarded to a child count twice.
- Wanted: no snap-tongue recipe, only "a snap beam lies in the bed's plane, flexes along the layers, tapers, has a root fillet". Had to write: a U-slit cut in the lid plate and lip, with a root fillet from `.fillet()` on the slit's convex corners, plus a nib and a groove drawn as profiles on a `Datum.frame(normal="+x")`. Fix: an example of an in-plane snap tongue, with the strain formula and a PETG strain limit; the skills only give PLA and nylon.
- Wanted: the lip's `gap()` on the lid's long faces after `joint()` turns the lid. Had to write: measure which faces swap (x swaps, y keeps) before choosing ports. Fix: say in the README's joint section that x faces swap and y faces keep their sides, with one example line.
- Wanted: `aicad review`'s `walls` item not to fail on a nib. Had to write: an explanation. It reads a 0.6mm bump on a 1.6mm lip as a 0.6mm web, and a snap nib is always thinner than min_wall. Fix: have it skip a feature merged into a thicker wall, or read the nib's height with its lip.
- Wanted: a catalog entry for an AA cell. Had to write: named constants from IEC 60086-2, since `aicad catalog battery` and `aicad catalog AA` both say "no catalog item matches". Fix: add AA and AAA cells (size, mass) to the catalog; `catalog` also suggests only bolt and insert constructors.
- Wanted: the `-o` key form to be obvious. Had to write: `battery_box.lid.tongue_len` in full. `-o lid.tongue_len=8mm` is `unknown-param`, which says "did you mean battery_box.lid.tongue_len?" but only after the failed run. Fix: the README's `-o` examples for an Assembly's children should show the full path.
- Wanted: `rm out/*` in my own project. It was blocked by the sandbox's glob check. Fix: none needed; I removed stale renders by exact path.

## Renders

All under `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/battery_box-1/project/out/`:
- `battery_box-iso.png`
- `battery_box-front.png`
- `battery_box-iso-section-xz.png`
- `battery_box-along-x-section-yz-m3mm.png`
- `battery_box-top-section-xy-14.7mm.png`
- `case-iso.png`
- `case-top.png`
- `case-bottom.png`
- `lid-iso.png`
- `lid-top.png`
- `lid-bottom.png`
- `compare/compare.png`
- `compare/compare.md`

Files: `project/parts/battery_box.py` (the part), `project/options/battery_box_2x2.py` (the compared option), `project/project.toml` and `project/.gitignore`.