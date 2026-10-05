# Switch plate (session switch_plate-1): fdm, PETG

## Result

- **Builds:** yes (`aicad build parts/switch_plate.py` ends `ok — 6 checks passed`, with no error and no `deprecated` diagnostic; `aicad test` ends `ok — 1 part passed`).
- **Checks passing:** 6/6. The checks are:
  - `min_wall()`;
  - the countersink's face takes the 6.5mm head;
  - the cone leaves 2mm or more of straight hole wall;
  - the web between slot and countersink is at least 2mm;
  - the screws are 6mm or more from the outline;
  - the slot is at least the 0.406 x 0.936in standard opening.
- **Warnings:** one, `load-across-layers` on port `switch_plate.wall`, allowed narrowly with `self.allow("load-across-layers", on=self.wall, reason=...)` (the part-file line, cited in the `loads` item below). It is a misfire: the wall pushes on the whole flat back, so the plate is in compression between the wall and the screw heads, and nothing pulls its layers apart. The lint reads only that the load points away from the bed. Printing the plate on its edge would not sit flat.
- **Edit->build cycles:** 4 edits after the first build.
  1. Allow for `load-across-layers` (the only failure of the run). I found the fix in `aicad help lints`, which shows the lint exempts only a load pressing toward the bed. Mine points away from it, because the back is on the bed and the wall pushes up.
  2. Slot corners rounded to 1mm.
  3. Docstring edit citing the `aicad compare` numbers, and a clearer check name.
  4. Docstring edit naming the standard, with `typical` marked on each constant.
  I also built `options/switch_plate_counterbore.py` and ran `compare`, which is not a cycle of the part.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, fitting-parts, mounting-and-bracing, reviewing-a-design. I also read `working-to-a-standard` by name.
- **Matches the conventional design:** partially.
  - **Matches:** a flat rounded-rectangle plate of the standard size, a toggle slot, two countersunk screw holes at the yoke spacing, a flat back on the bed, and a thicker plate so it does not crack.
  - **Short of yes (guidance):** every dimension (plate size, screw spacing, slot, 6-32 screw, head) comes from memory. aicad's catalog has no wall-plate, switch or 6-32 entry, and `working-to-a-standard` has no US wiring-device table. I marked each value typical, and a test fit on the user's switch is still due.
  - **Short of yes (author):** the yoke and the screw length to the yoke are not modelled, so no check covers the screw's far end.

## Design

- **Piece:** one part, `SwitchPlate` (fdm, PETG), one piece. It is screwed to the switch's yoke with the user's 2 existing 6-32 screws (bought-in, reused, in the bill of materials; no Assembly).
- **Shape:**
  - Plate 2.75 x 4.5in (69.85 x 114.3mm), 3.5mm thick, 4mm corner radius, 1mm front-edge fillet.
  - Toggle slot 0.406 x 0.936in plus 0.3mm print allowance (10.61 x 24.07mm), with 1mm corner radii.
  - Two 4.2mm holes at 3.281in (83.34mm) centres, each with a 1.25mm 45deg countersink (6.7mm across at the face) for a 6.5mm head.
  - A 0.4mm chamfer round the back face.
- **Print:** back face on the bed. That face is large and flat, and it is the face that must sit flat on the wall. Nothing overhangs: the cones narrow downward and the slot and holes are vertical. The clamp is compression through the plate, layer on layer.
- **Options considered:**
  - 1. A flat 3.5mm plate with countersunk holes (chosen).
  - 2. The same plate with flat counterbores for a pan head. It is modelled in `options/switch_plate_counterbore.py` (outside `parts/`). `aicad compare parts/switch_plate.py --option "counterbore options/switch_plate_counterbore.py"` gives both at 69.85 x 114.3 x 3.5mm, 33.996g against 33.896g, 6/6 checks each, one allowed lint each. The only difference is Chamfer against a second Holes. The counterbore leaves 1.3mm of floor under the head (3.5 minus 2.2) against 2.25mm of straight wall under the cone, and it has a sharp inside corner. Both are reasons it is likelier to crack.
  - 3. A rimmed plate or one on stand-offs: rejected, since the user asked for flat against the wall.
- **Departures from a skill's convention:** none that matter.
  - `designing-for-fdm` asks for 2mm of wall under a screw load. I have 3.5mm of plate and 2.25mm of straight wall under the cone.
  - The `load-across-layers` allow is a departure from `mounting-and-bracing`'s print-orientation item. That item is written for brackets and hooks, and the plate is neither.

## Check items

- `designing-an-object/intake`: **holds**. The docstring records purpose, load, plain or fancy, switch and fixings, process and colour, each marked given or assumed.
- `designing-an-object/options`: **holds**. Three options are listed, the counterbore is modelled, and the `aicad compare` numbers are cited (above and in the docstring).
- `designing-an-object/pieces`: **holds**. One Part with process fdm and material petg from `project.toml`; `aicad inspect` shows "process fdm (project default) material petg". There is no Assembly, because it is a one-piece object.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows `port wall -> body.start load +z (up)` and `port fixings -> screws hardware 6-32 pattern, 2 holes` (no `load=`, as the rule says). The wall face carries "up" at the same interface, and there is no `load-unsupported` or `load-unstated`.
- `designing-an-object/skills-answered`: **holds**. Every listed skill's items are answered here.
- `designing-an-object/checks-pass`: **holds**. 6/6 checks pass, and the one warning is allowed on `on=self.wall` with its reason.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See Design.
- `designing-for-fdm/orientation`: **holds**. The docstring says the back face is on the bed and why. It is modelled that way (z = 0), and `print_direction = [0, 0, 1]`.
- `designing-for-fdm/layers`: **holds, with one allowed warning**. The plate does not bend: it is clamped flat against the wall, so the load is compression through the layers (the docstring says so). The only `load-across-layers` warning is a misfire, allowed with a reason, as above.
- `designing-for-fdm/bed-face`: **holds**. `aicad measure parts/switch_plate.py "switch_plate.body.start.area"` gives 7504.59mm². The `bottom` render shows a flat face, and nothing reaches below z = 0 (`bbox` min z 0mm).
- `designing-for-fdm/overhangs`: **holds**. There is no `potential-overhang` warning and no allow for it. The countersinks narrow downward, in the section render `switch_plate-front-section-xz-41.6687mm.png`.
- `designing-for-fdm/round-tops`: **holds**. The holes (4.2mm, `switch_plate.screws[0].diameter`) run along the print direction with no roof, and they are under 5mm anyway. The slot is rectangular with vertical walls.
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof, because the plate prints flat on its back with every opening open through it.
- `designing-for-fdm/walls`: **holds**. There is no `thin-wall` warning. `min_wall()` passes, and the plate is uniformly 3.5mm.
- `designing-for-fdm/hollow`: **not applicable**. There is no hollow or pocket over a solid base.
- `designing-for-fdm/corners`: **holds**. The slot's inside corners are 1mm radius (`slot_corner`), and the outline corners are 4mm. There is no bending path.
- `designing-for-fdm/flex`: **not applicable**. There is no flexing feature.
- `designing-for-fdm/bed-chamfer`: **holds**. `Chamfer(0.4mm, edges_of=self.body.start)` (line `self.bed_edge`). The section render shows it at the edges.
- `designing-for-fdm/standard`: **holds, with a gap**. The plate sizes are named (single-gang plate, NEMA WD 6) but taken from memory, not from the standard. Each constant is marked typical on its line, and the docstring says a test fit is due.
- `fitting-parts/from-mating-part`: **holds**. The screw holes are `clearance(SCREW_632)`, a custom `Bolt(6-32)`, 4.2mm. The slot is sized from the 0.406 x 0.936in toggle opening plus the printer's 0.3mm allowance (`slot_play`).
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector.
- `fitting-parts/reach`: **holds**. There is no `opening-too-small` warning.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no insert or boss. The screws thread into the switch yoke, not the plate.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in. The toggle passes through the slot with a 0.3mm allowance, stated as the param `slot_play`.
- `mounting-and-bracing/load-stated`: **holds**. Same evidence as `designing-an-object/loads`: the back face carries `load="up"`, and the build has no `load-unsupported`.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. It is a plate with no arm or shelf, and there is no `port-obstructed` or `load-on-brace`.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no brace.
- `mounting-and-bracing/arm-length`: **not applicable**. There is no shelf bracket.
- `mounting-and-bracing/wall-fixing`: **holds**. Two screws pass through the plate, 83.34mm apart (`switch_plate.screws[0].center`, `[1].center`), straddling the slot; the user's old screws, into the switch's yoke on the box, not studs or plasterboard.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. There is no shelf.
- `mounting-and-bracing/hanging`: **not applicable**. It is not a cabinet or rack.
- `mounting-and-bracing/print-orientation`: **not applicable as written, with one allowed warning**. It is a flat wall plate, not a bracket or hook. The `load-across-layers` warning is allowed narrowly (see Warnings).
- `reviewing-a-design/intake`: **holds**. I re-read the user's words against the docstring.
  - Given and in the model: US single toggle, white (a filament colour, not modelled), PETG, the two old screws, flat against the wall, no cracking when tightened.
  - Everything else is marked assumed or typical.
  - The alternative compared (counterbore) is one the words leave open.
  - Bought-part facts (6-32 size, head, screw spacing, slot) have no datasheet or catalog entry in aicad; I marked each typical from memory and said so.
- `reviewing-a-design/views`: **holds**. Rendered and looked at:
  - `switch_plate-iso.png`: whole plate, countersinks and slot.
  - `switch_plate-front.png`: front view.
  - `switch_plate-bottom.png`: the flat back and the bed face.
  - `switch_plate-right-section-yz.png`: a yz:0 section through the slot and both screws.
  - `switch_plate-front-section-xz-41.6687mm.png` and `switch_plate-iso-section-xz-41.6687mm.png`: a section through a screw hole's axis, showing the cone and straight wall.
- `reviewing-a-design/sizes`: **holds**. See Measurements. Walls between features:
  - `aicad measure parts/switch_plate.py "distance(switch_plate.toggle.side, switch_plate.countersink.faces)"` = 26.28mm (slot to countersink).
  - `"distance(switch_plate.countersink.faces, switch_plate.body.side)"` = 12.17mm (countersink to the outline).
  - `"bbox(switch_plate.countersink.faces)"` shows 6.7mm across the face for the 6.5mm head.
  - Straight wall under the cone is 2.25mm (3.5 minus 1.25).
- `reviewing-a-design/evidence`: **holds, with gaps**. Every listed item is answered above. The screw followed end to end:
  - head seat: the 6.7mm countersink takes the 6.5mm head;
  - clearance: the 4.2mm hole against the 3.5mm shank;
  - thread: the switch's yoke, which is not modelled;
  - length: 1/2in, 12.7mm, 9.2mm beyond the plate, assumed enough for the yoke and engagement (a test fit settles it);
  - far end: the yoke, so nothing of the plate's is in its path.
  I could not model the yoke or switch, since the catalog has none, and a check comparing params with params counts as no evidence about the model. Four of the six checks are of that kind; the web and edge-margin ones have large margins and only guard a changed param (the web is 26mm as drawn).
- `reviewing-a-design/break-checks`: **holds**. I broke each check with `-o` and it failed:
  - `-o t=2.5mm`: the 2mm-wall check failed.
  - `-o sink=0.5mm`: the sink-takes-head check failed.
  - `-o screw_pitch=34mm`: the web check failed.
  - `-o height=100mm`: the edge-margin check failed.
  - `-o slot_w=8mm`: the slot check failed.
  - `-o screw_pitch=30mm`, `-o height=90mm` and `-o t=1mm` broke the geometry first (`feature-failed`) instead.
- `reviewing-a-design/objections`: **holds**. I walked the object's life; the objections and answers:
  - **Made:** back face down, no support, no overhang. A large 114mm PETG plate may warp or lift at the corners, so print with a brim or a draft shield. This is not modelled.
  - **Installed:** two old screws through the countersinks into the yoke, driven from the front with nothing in their path. The yoke and screw engagement are not modelled, so a test fit is due.
  - **Used:** the toggle passes through a slot with 0.3mm play. It was not checked against a real switch.
  - **Taken apart:** unscrew. The plate is one piece.
  - **Cracking:** the objection is that a printed plate cracks when a screw is overtightened. The answer is a 3.5mm plate (about 2mm for a bought one), the load spread over a 45deg cone, 2.25mm of straight wall, a rounded slot, and PETG over PLA.
  - **Left open:** the dimensions are from memory, not a standard.

## Measurements

- Plate width 2.75in = 69.85mm and height 4.5in = 114.3mm: `aicad measure parts/switch_plate.py "bbox(switch_plate)"` gives size 69.85 x 114.3 x 3.5mm.
- Screw spacing 3.281in = 83.34mm: `"switch_plate.screws[0].center"` = (0, -41.6687, 1.325) and `"switch_plate.screws[1].center"` = (0, 41.6687, 1.325), so 83.3374mm apart.
- Screw hole diameter: `"switch_plate.screws[0].diameter"` = 4.2mm, which is `clearance(6-32)`.
- Toggle slot: `"bbox(switch_plate.toggle.side)"` gives size 10.6124 x 24.0744mm, which is 0.406 x 0.936in (10.3124 x 23.7744mm) plus the 0.3mm allowance.
- Countersink face: `"bbox(switch_plate.countersink.faces)"` gives 6.7mm across, against a 6.5mm head.
- Mass: `"mass(switch_plate)"` = 33.99g.
- The user gave no sizes, only the standard switch, the two old screws, flat against the wall, and no cracking.

## Friction

- Wanted: a catalog entry or reference for a US wall plate and switch, a 6-32 screw and its head, and the toggle slot. Had to write: every number from memory, marked typical in a custom `Bolt(...)` and params. Fix: add 6-32 and 8-32 to the catalog, and a US wiring-device row in `working-to-a-standard`'s numbers.
- Wanted: to state that the wall pushes on the plate's back without `load-across-layers` firing. Had to write: an `allow()` with a reason, because the load points away from the bed in a plate printed back-down. Fix: `aicad help lints` should say a wall or fixing load on a flat face held between wall and screw heads is compression; or allow a compression load on a face covering the whole footprint; or `mounting-and-bracing` should say how a flat plate (not a bracket) states it.
- Wanted: a way to measure a width (a rectangle's x extent) or web between two features. Had to write: `bbox(switch_plate.toggle.side)` for the slot, and `distance(a, b)` on face sets. Fix: a `size(feature)` or `width(face)` in `aicad measure`, and `measure` accepting a feature such as `toggle.bbox` instead of `not-measurable: ... is a feature; measure one of its faces`.
- Wanted: `aicad measure "distance(screws[0], screws[1])"` to give centre-to-centre (83.34mm). Got 79.14mm, the nearest edge-to-edge between the two holes' faces, which I had to work around with `.center`. Fix: say so in `measure --help`, or add `center_distance(a, b)`.
- Wanted: `aicad query "faces(switch_plate, normal=-z)"` with `--root` after the target. Got `bad-target no such file` until I put the arguments in the other order. Fix: the error should say which argument order query expects, or accept both orders.
- Wanted: to find where `compare` takes an option file outside `parts/`. Found: it works, and `from parts.switch_plate import SwitchPlate` imports fine from `options/`. Fix: say in the `designing-an-object` skill that a subclass can import from `parts/`.
- Wanted: a counterbore as one feature. Had to write: two `Holes` on one face, as `fitting-parts` says (`Holes(counterbore=...)` is marked as coming with M6a).

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/switch_plate-1/project/out/switch_plate-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/switch_plate-1/project/out/switch_plate-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/switch_plate-1/project/out/switch_plate-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/switch_plate-1/project/out/switch_plate-right-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/switch_plate-1/project/out/switch_plate-front-section-xz-41.6687mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/switch_plate-1/project/out/switch_plate-iso-section-xz-41.6687mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/switch_plate-1/project/out/compare/compare.png`

The files are `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/switch_plate-1/project/parts/switch_plate.py`, `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/switch_plate-1/project/project.toml` and the option file `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/switch_plate-1/project/options/switch_plate_counterbore.py`. I did not commit, and I left no scratch scripts.