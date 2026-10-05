# Switch plate (session switch_plate-1): FDM, PETG

## Result

- **Builds:** yes (`aicad build parts/switch_plate.py`: ok, no error, no `deprecated`)
- **Checks passing:** 7/7 (`min_wall()`; face 2mm or more under a screw; recess clears the switch yoke; recess deeper than the yoke's ears; screw head bears on at least 1mm of face; old 1/2in screws pass the plate; toggle opening corners rounded at least 1mm). `aicad test` passes: 1 part.
- **Warnings:** one, `load-across-layers` on port `seat`, allowed narrowly with `self.allow("load-across-layers", on=self.seat, reason=...)`. The screw heads press the face toward the wall, which is the build direction (-z). The lint reads that as pulling the layers apart. The face's layers lie in its plane, so it bends in-plane between the screws and the rim: tension along the layers, compression across them. The only fix was to print the plate rim-down, which would make a 65 x 110mm bridge of the face, so I allowed it. `aicad test --strict` leaves four `check-never-fails` warnings, each justified:
  - face 3mm against 2mm;
  - recess 3mm against 2mm;
  - screws 12.7mm against the 8mm needed;
  - head ring 1.05mm against 1mm, which depends on the Bolt's own sizes, not a length param.
  These are deliberate margins, stated in the docstring. The two checks with tight limits do fail under strict (the yoke clearance and the fillet).
- **Edit->build cycles:** 5.
  1. First build: the head-ring check failed (hole 4.3mm, because `clearance()` adds 0.3mm on top of my "normal" value) and `load-across-layers` fired. I found both from the build output and from `aicad measure ...screws.wall.diameter`.
  2. Lowered the Bolt clearances, enlarged the head to 7.0mm, added the bed chamfer, the recess fillet and the allow.
  3. Docstring: options with the compare numbers.
  4. `screw_len` became a param, and I removed one trivially wide check.
  5. Docstring: margins.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, fitting-parts, mounting-and-bracing, reviewing-a-design
- **Matches the conventional design:** partially. The conventional plate is a shallow tray: a thin face, a rim on the wall and a recess over the yoke's ears. The form, size, screw spacing, toggle opening and rim are all that. Where it falls short:
  - Guidance: aicad has no wall-plate or switch-yoke data (no catalog entry, no number in `working-to-a-standard`). The 2.75 x 4.5in plate, 3.281in screw pitch, 0.406 x 0.936in opening, 1.31 x 4.19in yoke and #6-32 screws are my recall of NEMA WD 6. They are marked typical in the docstring, but `reviewing-a-design` says a bought part's sizes should name a datasheet or catalog, never memory. That is not met, and measuring the old plate is still due.
  - The screw-hole layout on the yoke (ear slots against plate-screw taps) is not verified.
  - A real plate's thin raised flange and its exact depth are unknown.

## Design

- **The pieces:** one Part, `SwitchPlate` (`parts/switch_plate.py`), FDM, PETG. It is a tray with a 3mm face, a 2.4mm rim (six lines of 0.4mm) and a recess 3mm deep behind the face, 69.85 x 114.3 x 6mm overall. It has a toggle opening of 10.31 x 23.77mm with 1mm corners, and two #6-32 clearance holes (4.1mm, `clearance()` of a custom `Bolt`) 83.34mm apart. It joins the switch by the two screws into the yoke's taps, and the wall by its rim end. The switch and screws are bought in and named in the bill of materials.
- **Ports:** `seat` is the face, `load="down"`. `wall` is the rim's end, `load="up"`. `fixings` is the hole pattern with `hardware=#6-32`.
- **Options:**
  1. A flat 3mm slab, modelled in `variants/flat_plate.py`, outside `parts/`.
  2. The tray, chosen.
  `aicad compare parts/switch_plate.py --option "flat variants/flat_plate.py"` gave tray 69.85 x 114.3 x 6mm, 32.6g, 8/8 checks, against slab 69.85 x 114.3 x 3mm, 29.3g, 2/2 checks. The tray is 3.3g heavier and 3mm taller. I chose it because a flat slab would rest on the yoke ears and screw heads and rock with a gap at the wall, and the rim also stiffens the face against cracking.
- **Orientation:** printed face down. The model is as used, wall at z=0, with `[fdm] print_direction = [0,0,-1]`. The big flat face is on the bed, the rim stands up with no overhang, the recess is open at the top of the print, and a 0.4mm chamfer sits on the face's edges.
- **Departures from a skill's convention:**
  - `working-to-a-standard`: the constants are from memory, not a document.
  - `designing-for-fdm` `layers`: the lint fires and is allowed, as above.
  - The bed chamfer also runs round the toggle opening and the holes, which gives a lead-in to the screw seat.
  - The head ring is 1.05mm after the chamfer.

## Check items

- `designing-an-object/intake`: **holds**. The docstring lists purpose, load, plain, flat on the wall, no cracking, process and material, fixings and size, each marked given or assumed.
- `designing-an-object/options`: **holds**. Two options are modelled, and the docstring cites the `aicad compare` numbers (6mm vs 3mm, 32.6g vs 29.3g).
- `designing-an-object/pieces`: **holds**. One Part, `process = "fdm"` and `material = "petg"` on the class and in `project.toml`. A one-piece object needs no Assembly.
- `designing-an-object/loads`: **holds**. `aicad inspect parts/switch_plate.py` shows `seat -> body.end load -z (down)` and `wall -> body.start load +z (up)`, plus `fixings` as a hole pattern with no load. No `load-unsupported`, `load-unstated` or `port-obstructed` warning.
- `designing-an-object/skills-answered`: **holds**. Every item of the five skills is answered here.
- `designing-an-object/checks-pass`: **holds**. 7/7 checks pass and the one warning is allowed narrowly with a reason. `aicad review` reports "holds" for this item.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See Design and the docstring.
- `designing-for-fdm/orientation`: **holds**. The docstring says the face is on the bed and why (large and flat, smooth visible side, rim up, no support). `project.toml` has `print_direction = [0, 0, -1]`.
- `designing-for-fdm/layers`: **holds, with the one allowed lint**. The plate does not bend, hook or flex as a bracket would. The clamping bend is in the face's plane, along the layers. The reasoning is in the allow's reason.
- `designing-for-fdm/bed-face`: **holds**. `aicad measure parts/switch_plate.py "switch_plate.body.end.area"` gives 7516.94mm². The face is flat, and the render `switch_plate-top.png` shows nothing reaching below it. `bbox` min z is 0 at the rim.
- `designing-for-fdm/overhangs`: **holds**. No `potential-overhang` warning, no allow for it. The recess ceiling faces up in the print.
- `designing-for-fdm/round-tops`: **not applicable**. Every hole axis is along the print direction, in a plate lying on the bed, so no round top stands in an upright wall. The holes are 4.1mm anyway.
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof; the recess opens at the top of the print.
- `designing-for-fdm/walls`: **holds**. `min_wall()` passes and there is no thin-wall warning. `aicad review` gives thinnest web 2.4mm (rim), and the face is 3mm (check "the face is 2mm or more where a screw load goes through it"). Hole to outside face is 13.43mm: `distance(switch_plate.screws.wall, switch_plate.body.side[0])` = 13.4313mm. Hole to toggle opening is 27.73mm: `distance(switch_plate.screws.wall, switch_plate.toggle.side[0])`.
- `designing-for-fdm/hollow`: **not applicable**. The recess is a shallow pocket in a plate, not a hollow over a solid base. It is cut into the rim's side, away from the bed, and the face is solid.
- `designing-for-fdm/corners`: **holds**. `Fillet(1mm)` on the recess floor-to-wall edge (`recess_round`), 1.6mm vertical inside radii on the recess, and 1mm radii on the toggle opening (check "toggle opening's corners are rounded 1mm or more"). A break test with `-o fillet=0.5mm` fails that check.
- `designing-for-fdm/flex`: **not applicable**. Nothing flexes. The plate is PETG anyway.
- `designing-for-fdm/bed-chamfer`: **holds**. Line `self.bed_edge = Chamfer(self.edge, edges_of=self.body.end)`, with `edge` = 0.4mm. The renders show the chamfer on the outline, the opening and the holes.
- `designing-for-fdm/standard`: **holds, partly**. The values are named constants (`PLATE_W`, `PLATE_H`, `SCREW_PITCH`, `TOGGLE_W/H`, `YOKE_H/W`), marked typical from recall of NEMA WD 6, not from a document (see Friction).
- `fitting-parts/from-mating-part`: **holds**. The screw holes are `clearance(self.screw)`, 4.1mm on the model: `aicad measure ... "switch_plate.screws.wall.diameter"`. The toggle opening and the recess take their sizes from named constants of the toggle and yoke, with a yoke-clearance check. There is no catalog entry for either.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector or plug.
- `fitting-parts/reach`: **holds**. No `opening-too-small` warning. `aicad review` reports "holds: no opening-too-small".
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no insert or boss. The screws thread into the switch yoke.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops into a pocket. The plate lies on the wall, and the toggle passes through an opening fixed by the standard. The recess clearance to the yoke is a check ("the recess clears the switch yoke ... by 1mm or more a side"), not a gap().
- `mounting-and-bracing/load-stated`: **holds**. `seat` is `load="down"` and `wall` is `load="up"` (see `designing-an-object/loads`). No `load-unsupported` and no `load-on-brace`.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. There is no arm or shelf. No `port-obstructed`, no `load-on-brace`.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no brace.
- `mounting-and-bracing/arm-length`: **not applicable**. There is no shelf bracket.
- `mounting-and-bracing/wall-fixing`: **holds**. Two screws, as the old plate had them, one each side of the toggle at 83.34mm. The only fixing is these screws into the switch's taps, not a stud or anchor. The conventional spacing is 3.281in.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. There is no shelf.
- `mounting-and-bracing/hanging`: **not applicable**. It is a cover plate, not a hung cabinet.
- `mounting-and-bracing/print-orientation`: **holds, with the one allowed lint**. This is the same reasoning as `designing-for-fdm/layers`. The plate prints face down with its load in compression across the layers and tension along them.
- `reviewing-a-design/intake`: **holds**. I re-read the user's words against the docstring: US, single, toggle, white, two old screws, flat on the wall, no cracking. All are in the model or marked assumed. White is the filament's colour, not modelled. The compared alternative, a flat slab, is one the words leave open. One gap remains: the bought-part sizes (plate, yoke, screws, opening) are from memory, not a datasheet.
- `reviewing-a-design/views`: **holds**. Rendered and looked at: `switch_plate-iso.png`, `switch_plate-front.png`, `switch_plate-top.png`, `switch_plate-bottom.png` (the rim, recess and wall side), `switch_plate-iso-section-yz.png` (through the toggle opening and both screw holes), `switch_plate-iso-section-xz.png` (across the toggle opening), `switch_plate-iso-section-xz-41.67mm.png` (through a screw hole, showing the chamfer and the 3mm face).
- `reviewing-a-design/sizes`: **holds**. See Measurements.
- `reviewing-a-design/evidence`: **holds**. Every item above has a check, a measure, a render or a code line.
  - Each screw end to end:
    - Seat: the head, 7.0mm assumed, sits flat on a 3mm face. Ring measured: (7.0 - 4.1)/2 - 0.4 = 1.05mm.
    - Clearance: a 4.1mm hole, `clearance()` of the 3.5mm screw.
    - Thread: the switch yoke's tap, bought in.
    - Length: 12.7mm against the 6mm plate plus 2mm, check "the old 1/2in screws ... 2mm to spare".
    - Far end: it enters the switch box, nothing else of this part is in the way.
  - No check compares only params with params without a model-derived limit. The checks use constants of the standard with params that shape the model.
- `reviewing-a-design/break-checks`: **holds**. Each check was broken by an override and failed:
  - `-o face=1.5mm` fails "the face is 2mm or more".
  - `-o rim=3.8mm` fails "the recess clears the switch yoke".
  - `-o depth=1.5mm` fails "the recess is deeper than the yoke's ears".
  - `-o edge=0.8mm` fails "the head bears on 1mm or more".
  - `-o screw_len=6mm` fails "the old 1/2in screws ... pass".
  - `-o fillet=0.5mm` fails "the toggle opening's corners are rounded".
  `min_wall()` is the framework's own check. The four margins that never fail under 10% are justified under Warnings and in the docstring.
- `reviewing-a-design/objections`: **holds**. Each objection is answered:
  - "The yoke's layout is unverified." It is flagged. Measure the old plate and switch before printing.
  - "Does the plate clear the yoke?" The 1mm-a-side check passes, and a break test fails it.
  - "Will the old screws reach?" The check passes, with the length assumed.
  - "Will it warp?" A 70 x 114mm face on the bed with a 2.4mm rim is conventional, and this is not tested.
  - "Does the toggle fit?" The opening is the standard's. The user's switch is not modelled.
  - The object's life, made then installed then used then removed:
    - Made: printed face down, no support, the render shows nothing overhanging.
    - Installed: slipped over the toggle, the rim lands on the wall (`body.start` is the flat rim, 849mm²), and the screws go through the 4.1mm holes into the yoke.
    - Used: it is static.
    - Taken apart: two screws.

## Measurements

The user gave no sizes in numbers, only "ordinary single toggle switch, US", two screws and flat to the wall. I measured the sizes I took for them. Commands use `--root` on the project.

- `aicad measure parts/switch_plate.py "bbox(switch_plate)"`: size 69.85 x 114.3 x 6mm, min z 0. This is the 2.75 x 4.5in plate, and the rim end is flat at z=0.
- `"distance(switch_plate.toggle.side[0], switch_plate.toggle.side[2])"`: 23.7744mm (0.936in).
- `"distance(switch_plate.toggle.side[1], switch_plate.toggle.side[3])"`: 10.3124mm (0.406in).
- `"bbox(switch_plate.screws)"`: y span 87.4374mm, less the 4.1mm hole, so the pitch is 83.3374mm (3.281in). The holes are centred, at x = 0.
- `"switch_plate.screws.wall.diameter"`: 4.1mm, the #6-32's `clearance()`.
- `"distance(switch_plate.body.end, switch_plate.recess.end)"`: 3mm, the face.
- `"distance(switch_plate.body.start, switch_plate.body.end)"`: 6mm overall, so a 3mm recess.
- `"distance(switch_plate.screws.wall, switch_plate.body.side[0])"`: 13.4313mm to the nearest outside face.
- `"distance(switch_plate.screws.wall, switch_plate.toggle.side[0])"`: 27.7315mm to the opening.
- `"switch_plate.body.start.area"`: 849.343mm², the rim on the wall.
- `"mass(switch_plate)"`: about 32.6g.

## Friction

- Wanted: a catalog or numbers table entry for a wall plate, a toggle opening, a switch yoke and a #6-32 wall-plate screw, as `aicad catalog` has for M3 and a 608. Had to write: constants from memory, marked typical, with no document to cite. Fix: a small US wiring-device table in `working-to-a-standard/resources/numbers.md` and `aicad catalog switch`, or `catalog 6-32`.
- Wanted: an inch screw in the catalog. Had to write: a custom `Bolt` with `clearances=`. I did not know that `clearance()` adds the printer's 0.3mm on top of the values given (a "normal" 4.0mm gave a 4.3mm hole) until I measured. Fix: the `aicad catalog bolt` hint, or the `Bolt` docs, should say whether `clearances=` values are final or get the `[fits]` allowance added.
- Wanted: a plate printed face down, clamped by screws through the face, without a `load-across-layers` warning. Had to write: an `allow()` with a physical reason, because the lint only knows the load points away from the bed. The skill (`designing-for-fdm`/`mounting-and-bracing`) says the lint "reads a load's direction, not the bending it causes". Fix: say in a skill how a clamped printed plate or cover is stated, or let the lint exempt a load that goes into a column held by an upright rim.
- Wanted: to run a geometric check inside `checks()` (the face's thickness measured from the model, a hole's web). Had to write: arithmetic from params and constants, which `--strict` then flags as never failing. I used `aicad measure` and `review` for the real evidence. Fix: a documented way to read a measured distance in `checks()`, such as `distance(a, b, at_least=)` for a Part.
- Wanted: `aicad review` to say which item needs a model-derived number. It lists "needs-judgement: no machine form" for 30+ items. Had to write: each answer by hand from the renders and measures. Fix: nothing blocking, but a per-item hint of the exact `aicad measure` expression would be quicker.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/switch_plate-1/project/out/switch_plate-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/switch_plate-1/project/out/switch_plate-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/switch_plate-1/project/out/switch_plate-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/switch_plate-1/project/out/switch_plate-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/switch_plate-1/project/out/switch_plate-iso-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/switch_plate-1/project/out/switch_plate-iso-section-xz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/switch_plate-1/project/out/switch_plate-iso-section-xz-41.67mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/switch_plate-1/project/out/compare/compare.png`