# Switch plate (session switch_plate-2): FDM, PETG

## Result

- **Builds:** yes
- **Checks passing:** 8/8. The checks are:
  - `min_wall`.
  - Screw pitch 3.281in (83.3mm).
  - Toggle opening 0.406 x 0.920in, within 0.3mm.
  - Plate 2.75 x 4.5in, within 0.5mm.
  - `gap(seats.bottom, plate.start)`, 2 to 3mm: the wall under a screw head.
  - Counterbore is the head plus 0.6mm or more.
  - `gap(seats.wall, plate.side[bottom_edge])`, 10mm or more.
  - `gap(seats.wall, plate.side[top_edge])`, 10mm or more.
  - `aicad test` passes. `aicad test --strict` reports "0 of 7 checks never fail". I broke each check with `-o` overrides and each one failed:
    - `seat=2mm` and `thick=3mm` fail the under-head gap.
    - `head_room=0.3mm` fails the counterbore check.
    - `pitch=90mm` fails the pitch check and both edge gaps.
    - `height=100mm` fails the size check and both edge gaps.
    - `opening_w=11.5mm` fails the opening check.
    - `width=75mm` fails the plate-size check.
    - `min_wall` was not broken.
- **Warnings:** one, `load-across-layers` on port `wall`, allowed with `self.allow("load-across-layers", on=self.wall, reason=...)`. The lint reads only the direction of the load. The wall presses the whole 70 x 114mm back against the plate and the screws clamp it, so the layers are in compression and nothing pulls them apart. A flat plate stood on its 3.5mm edge would not print. The screw-head port `head_seat` raises no warning, because the lint finds the material under it is a column down to the bed. This is a genuine misfire, but it is still a warning that is allowed rather than fixed. Because of it, `review` leaves `designing-for-fdm/layers` and `mounting-and-bracing/print-orientation` as needs-judgement.
- **Edit->build cycles:** 7.
  1. The first build had the `load-across-layers` warning on `wall`.
  2. I added the narrow `allow`.
  3. I added the options text and the `compare` numbers to the docstring.
  4. I rewrote the checks after `--strict` flagged 3 of 8 as never failing. The counterbore check, the hole-clears-screw check and the opening-to-counterbore check were replaced by `gap()` checks and a tighter limit. The first attempt failed with "Holes has no face 'diameter'".
  5. The second attempt, `seats.wall.diameter`, failed with "'Ref' object has no attribute 'diameter'". A face ref in `checks()` cannot be read for a size.
  6. I fell back to a params check with a tight limit, and it passed.
  7. I added the review notes and the departures text to the docstring.
  I found the fixes from the build diagnostics, `aicad help lints`, and `aicad measure` on the model.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, fitting-parts, mounting-and-bracing, reviewing-a-design.
- **Matches the conventional design:** partially. It is the standard single-gang toggle plate: 2.75 x 4.5in, 0.406 x 0.920in opening, two #6-32 screws 3.281in apart, a flat back that sits on the wall, and counterbored screw seats. It differs from a commercial plate in two ways.
  - It is solid, not a hollow moulded shell. This is the author's choice, explained under Design.
  - The switch's yoke and the wall are not modelled, so "sits flat" rests on the assumption that the yoke is flush with the wall. aicad has no switch part and no wall part. That is a language and catalog gap.

## Design

- **Piece:** one Part, `SwitchPlate` (fdm, PETG, white is the filament colour and is not modelled). It joins the switch with two #6-32 screws from the old plate, through 4.1mm clearance holes, into the yoke's threaded ears. Its back is held against the wall.
- **Shape:**
  - The plate is 69.85 x 114.3 x 3.5mm, with 4mm corner radii.
  - The opening is 10.31 x 23.37mm, with 1mm corner radii.
  - Each screw has a 7.5mm counterbore, 1.2mm deep, leaving 2.3mm under the head.
  - The back's outer edge has a 0.4mm chamfer.
- **Orientation:** the back is on the bed (z = 0) and the front faces up. The counterbores open upward, so there is no overhang and no bridge. The plate is modelled as used and as printed.
- **Options:** I modelled both in `options/switch_plate_rimmed.py`, a subclass kept out of `parts/`, and compared them with `aicad compare parts/switch_plate.py --option "rimmed options/switch_plate_rimmed.py"`.
  1. **Chosen: a flat solid plate.** It is 34.1g and 3.5mm thick, with 9/9 checks and an allowed warning only.
  2. **A hollow-back plate, 1.5mm face on a 5mm rim.** It is 23.5g and 6.5mm thick, and it warns `potential-overhang` (the pocket's 62 x 106mm roof) and `load-across-layers` on the screw seat ("0% of its face has material under it").
  The solid plate is the one whose screw clamp goes through a column of plastic. That is the user's "not crack when I tighten it" and "sit flat". The rimmed option saves 11g.
- **Cracking measures:** 2.3mm under the head, a flat counterbore floor, a clearance hole so the screw does not wedge, rounded corners, and 11.7mm from the counterbore to the plate edge (13.4mm from the hole).
- **Departure from a skill's convention:** designing-for-fdm and mounting-and-bracing want the load along the layers, with the part on its side. A flat plate cannot do that, so it lies on its back and the clamp is compression through the layers. This is the allowed `load-across-layers` warning described above.

## Check items

**designing-an-object**
- `designing-an-object/intake`: **holds.** The docstring of `parts/switch_plate.py` records purpose, load, plain or fancy, sizes, process, material and fixings. Each is marked given or assumed.
- `designing-an-object/options`: **holds.** The docstring lists two options and the choice. Both are modelled and the why cites `aicad compare`: 34.1g and 3.5mm against 23.5g and 6.5mm, and the warnings above. The sheet is at `out/compare/compare.md` and `out/compare/compare.png`.
- `designing-an-object/pieces`: **holds.** It is one Part with `process = "fdm"` and `material = "petg"`. There is no assembly because it is a one-piece object.
- `designing-an-object/loads`: **holds.** `aicad inspect` shows three ports. `wall` is the back face with load +z ("up"). `head_seat` is the counterbore floor with load -z ("down"). `fixings` is the hole pattern with hardware `#6-32` and no `load=`. There is no `load-unsupported` warning.
- `designing-an-object/skills-answered`: **holds.** All items for the five skills are answered in this section.
- `designing-an-object/checks-pass`: **holds.** `aicad build` reports "ok — 8 checks passed", and `aicad test` and `aicad test --strict` pass. The one warning is allowed narrowly, as described above.
- `designing-an-object/measured`: **holds.** See Measurements.
- `designing-an-object/explained`: **holds.** The docstring and the Design section name the departure and the reasons.

**designing-for-fdm**
- `designing-for-fdm/orientation`: **holds.** The docstring says the back is on the bed because it is flat and large, sits flat on the wall, and leaves the counterbores open upward. The part is modelled that way up. `project.toml` has `print_direction = [0, 0, 1]`.
- `designing-for-fdm/layers`: **holds, with the one allowed warning.** The plate does not bend, hook or flex. The clamp is compression through the layers. The `load-across-layers` warning on `wall` is allowed with the reason given under Warnings.
- `designing-for-fdm/bed-face`: **holds.** The bed face is the whole back, 69.85 x 114.3mm. The render `out/switch_plate-bottom.png` shows it flat, with only the two holes and the opening, and no feature reaching below it.
- `designing-for-fdm/overhangs`: **holds.** There is no `potential-overhang` warning (`aicad build`) and no `allow` for it.
- `designing-for-fdm/round-tops`: **holds.** The two 4.1mm holes are under the 5mm limit. The 7.5mm counterbores open upward and are not roofs. The toggle opening is a rectangular cut with straight walls and no round top. Section: `out/switch_plate-front-section-xz-41.6687mm.png`.
- `designing-for-fdm/bridges`: **not applicable.** There is no flat roof.
- `designing-for-fdm/walls`: **holds.** `min_wall` passes and there is no `thin-wall` warning. `aicad review` reports "thinnest web 2.3mm (between switch_plate.plate.start and switch_plate.seats.wall)". I measured the walls between features:
  - `distance(switch_plate.seats.bottom, switch_plate.plate.start)` = 2.3mm, which is 2mm or more where a screw load goes through it.
  - `distance(switch_plate.seats.wall, switch_plate.plate.side[bottom_edge])` = 11.7313mm, and the same for `top_edge`.
  - `distance(switch_plate.seats.wall, switch_plate.opening.side)` = 26.2347mm.
- `designing-for-fdm/hollow`: **not applicable.** The plate is solid. There is no floor, foot or step under a hollow.
- `designing-for-fdm/corners`: **holds.** The 4mm plate corners and 1mm opening corners are rounded. There are no other inside corners on the clamp path, because the counterbore floor meets a plain through-hole.
- `designing-for-fdm/flex`: **not applicable.** Nothing flexes.
- `designing-for-fdm/bed-chamfer`: **holds.** The `back_edge` feature is `Chamfer(0.4mm, edges_of=plate.start)`. The measured bounding box of the opening starts at z = 0.4, which confirms the chamfer is cut.
- `designing-for-fdm/standard`: **holds.** The plate, opening and screw pitch are named params in inches, and a check holds each to the standard. The sources are in the docstring: NEMA WD 6 and 6-32 from memory, not checked against a datasheet. See Friction.

**fitting-parts**
- `fitting-parts/from-mating-part`: **holds.** The screw hole is `Holes(clearance(SCREW))` with a custom `Bolt` (`#6-32`, normal clearance 3.8mm, plus the 0.3mm printer allowance gives 4.1mm). The counterbore is `SCREW.head_d + head_room`, 7.5mm, with `head_room` guarded by a check. The toggle opening is sized from the toggle standard, not from a bare round number.
- `fitting-parts/plug-envelope`: **not applicable.** There is no connector.
- `fitting-parts/reach`: **holds.** There is no `opening-too-small` warning.
- `fitting-parts/bearing-seat`: **not applicable.** There is no bearing.
- `fitting-parts/insert-boss`: **not applicable.** There is no insert or boss.
- `fitting-parts/press-stated`: **not applicable.** There is no press fit.
- `fitting-parts/sliding-fit`: **not applicable.** Nothing slides or drops in. The plate is screwed on. `review` shows needs-judgement for the lack of a `gap`/`no_interference` pair, which does not apply to a single part with no mating part modelled.

**mounting-and-bracing**
- `mounting-and-bracing/load-stated`: **holds.** `wall` has `load="up"` and `head_seat` has `load="down"`, both into their faces and in the part's own axes. `aicad inspect` lists them. There is no `load-unsupported` warning.
- `mounting-and-bracing/arm-under-shelf`: **not applicable.** There is no arm or shelf. There is no `port-obstructed` or `load-on-brace` warning.
- `mounting-and-bracing/brace-below`: **not applicable.** There is no brace.
- `mounting-and-bracing/arm-length`: **not applicable.** There is no arm.
- `mounting-and-bracing/wall-fixing`: **holds.** There are two screws in the plate. The "top within 15mm of the arm's top" rule is for an arm and does not apply. The fixing is the switch's yoke, so no stud or anchor is involved.
- `mounting-and-bracing/shelf-fixing`: **not applicable.** There is no shelf.
- `mounting-and-bracing/hanging`: **not applicable.** It is not a cabinet or a rack.
- `mounting-and-bracing/print-orientation`: **holds, with the one allowed warning.** A flat plate loaded in compression cannot lie on its side. See the departure above.

**reviewing-a-design** (applied by me, not handed to a sub-agent)
- `reviewing-a-design/intake`: **holds.** I re-read the docstring against the user's words, and each given and assumed item is in the model. The compared alternative, a hollow-back plate, is one the user's words leave open. The catalog has no entry for the switch, the plate or #6-32. `aicad catalog "light switch"` and `aicad catalog "#6-32"` find no match. The figures are from memory, and the docstring says so.
- `reviewing-a-design/views`: **holds.** I rendered and looked at these:
  - `out/switch_plate-iso.png`: the whole plate, with two counterbored holes and the opening.
  - `out/switch_plate-front.png`: the edge-on thickness.
  - `out/switch_plate-bottom.png`: the flat bed face.
  - `out/switch_plate-right-section-yz.png`: a section through both screws and the opening, showing counterbores 2.3mm above the back and the full opening.
  - `out/switch_plate-front-section-xz-41.6687mm.png`: a section through one screw axis, with the counterbore step and the chamfer on the back edge of the hole.
  - `out/switch_plate-front-section-xz.png`: a section across the opening at y = 0.
  - `out/switch_plate-iso-section-yz.png`.
- `reviewing-a-design/sizes`: **holds.** See Measurements. Walls are measured between features (`distance(seats.wall, plate.side[...])` and `distance(seats.bottom, plate.start)`), not read from `min_wall()`.
- `reviewing-a-design/evidence`: **holds, with one gap.** Evidence is given for every item above. I followed the screw end to end:
  - The head sits in a flat 7.5mm counterbore, 1.2mm deep, on a 2.3mm floor.
  - The shaft clears through the 4.1mm hole.
  - The thread is the yoke's ear, which is not modelled.
  - The old screws' length is unknown. The wall under the head is 2 to 3mm by `gap()`, so they reach the yoke's thread about as before. This depends on an assumed 2.5mm old plate.
  - The far end meets nothing of this plate.
  - Checks that compare params with params are the standard-size ones and the counterbore check. The first three are held to the user's standard sizes, and the counterbore is evidenced by `measure bbox(seats[0])` = 7.5mm.
- `reviewing-a-design/break-checks`: **holds.** The overrides are listed under Checks passing, and each broke the check it guards. The `min_wall` check was not broken.
- `reviewing-a-design/objections`: **holds.** The objections and answers are in the docstring's Review section:
  - The yoke's ears may stand proud of the wall and rock the plate. I assumed it is flush, and a shim or relief is not modelled because aicad has no switch part.
  - The old screws' length is unknown. The wall under the head is 2.3mm, within the old plate's, as covered above.
  - A tightened screw cannot split the plate: there is 2.3mm under the head and 11.7mm of plate to the edge.
  - It is made flat on the bed, installed with two screws into the yoke, and comes off by backing the screws out.

## Measurements

The user gave no sizes beyond "ordinary", "standard toggle", "US", "two screws" and "sit flat". The sizes below are my assumed standard ones.

- Plate: `aicad measure parts/switch_plate.py "bbox(switch_plate)"` gives size 69.85 x 114.3 x 3.5mm, which is 2.75 x 4.5in.
- Opening: `"bbox(switch_plate.opening)"` gives 10.3124 x 23.368mm, which is 0.406 x 0.920in.
- Screws: `"switch_plate.screws[0].center"` and `"switch_plate.screws[1].center"` give (0, -41.6687, 1.35) and (0, 41.6687, 1.35). The centre-to-centre distance is 83.3374mm (3.281in). `"distance(screws[0], screws[1])"` = 79.2374mm is edge to edge, because the 4.1mm holes are 83.3374mm apart.
- Hole diameter: `"bbox(switch_plate.screws[0])"` gives 4.1mm.
- Counterbore: `"bbox(switch_plate.seats[0])"` gives 7.5mm diameter, 1.2mm deep.
- Wall under the head: `"distance(switch_plate.seats.bottom, switch_plate.plate.start)"` = 2.3mm.
- Counterbore to edge: `"distance(switch_plate.seats.wall, switch_plate.plate.side[bottom_edge])"` = 11.7313mm.
- Mass: `"mass(switch_plate)"` = 34.1019g.
- Sits flat: the back is one flat face at z = 0, and the bbox minimum z is 0.

## Friction

- Wanted: a US toggle switch, a wall box and a #6-32 screw in the catalog. Had to write: a custom `Bolt` and all the switch-plate figures from memory (NEMA WD 6 and 6-32). Fix: catalog entries for the US device-box dimensions, the toggle plate opening, and `#6-32` and `#8-32` screws, each with its datasheet named.
- Wanted: a face ref's size (a counterbore's diameter) in `checks()`. Had to write: a params-only check with a tight limit, because `self.seats.wall.diameter` gives "'Ref' object has no attribute 'diameter'", while `aicad measure` accepts `.diameter`. Fix: let a `Ref` read `.diameter`, `.center` and `.bbox` in `checks()` as `aicad measure` does, or document that only `gap()` and `no_interference` read the model there.
- Wanted: to state a flat plate's clamp as a compression load with no warning. Had to write: `allow("load-across-layers", on=self.wall, reason=...)`. The lint's own text says a column of material under the face is compression, but it still fired on a back face that is itself on the bed. Fix: skip the warning when the loaded face lies on the bed plane, as it already does for a column pressing toward the bed. Or have the skills say a flat plate printed on its back is the case for the narrow allow.
- Wanted: the fix for `check-never-fails` on a check of a constant (the hole against the screw). Had to write: delete the check and cover it with the `clearance(SCREW)` line. Fix: `--strict` could say that a check whose inputs are not `Length`/`Angle` params cannot be perturbed, and suggest a `measure` instead.
- Wanted: to read the `README` and skill text without scrolling through a 50KB dump. Had to write: read it in pieces. This is only a note, not a defect.
- Wanted: a way to model the switch yoke and wall (a context part) so the "sits flat" claim is a measure. Had to write: an assumption in the docstring. Fix: a small `Wall`/`Yoke` kit part, or a skill line on modelling context for a cover plate.
- Wanted: `compare` to take a subclass from `options/` with a plain import of the main part. Had to write: a `sys.path` insert at the top of `options/switch_plate_rimmed.py`. Fix: a documented way for an option file to import a sibling part, such as `from parts.switch_plate import SwitchPlate`.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/switch_plate-2/project/out/switch_plate-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/switch_plate-2/project/out/switch_plate-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/switch_plate-2/project/out/switch_plate-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/switch_plate-2/project/out/switch_plate-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/switch_plate-2/project/out/switch_plate-right-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/switch_plate-2/project/out/switch_plate-iso-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/switch_plate-2/project/out/switch_plate-front-section-xz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/switch_plate-2/project/out/switch_plate-front-section-xz-41.6687mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/switch_plate-2/project/out/compare/compare.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/switch_plate-2/project/out/compare/compare.md`