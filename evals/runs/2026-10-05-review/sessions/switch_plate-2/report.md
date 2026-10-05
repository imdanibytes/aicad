# Switch plate (session switch_plate-2): fdm, PETG

## Result

- **Builds:** yes. `aicad build parts/switch_plate.py --root <project>` gives "ok — 9 checks passed", with no warnings and no `deprecated` diagnostic. `aicad test <project>` passes (1 part passed).
- **Checks passing:** 9/9 on the one part. They are: `min_wall`; the plate is the standard single-gang 2.75 x 4.5in; the screw holes are 3.281in (83.3mm) apart; the toggle opening is at least a 0.4 x 0.9in lever slot; the countersink takes the head with play; 2mm or more of wall is left under the countersink; 5mm or more of plate to the edge; 10mm or more from the opening; the opening's inside corners are 1mm or more.
- **Warnings:** none in the final build. Two came up on the way and were fixed in the geometry. No `allow()` is used.
  - `load-across-layers` on the `wall` port, when the plate printed back-face down: the wall's +z reaction runs along the print direction and away from the bed. I fixed it by printing the front face down (`print_direction = [0, 0, -1]`), so the clamp presses toward the bed.
  - `potential-overhang` (67.5deg, x2), from a bed chamfer taken with `edges_of=plate.end`. It also chamfered the countersink rims lying on the bed. I fixed it by chamfering only the outline and the opening, with `edges_between=(plate.end, plate.side)` and `(plate.end, opening.side)`.
- **Edit->build cycles:** 8.
  1. The first build gave the `load-across-layers` warning. I found the fix by reading the lint text and `aicad help lints`: a load pressing toward the bed over a solid column is exempt.
  2. Switching the print direction and the chamfer face gave the `potential-overhang` warning, whose text named the bed chamfer face together with the countersink face.
  3. Chamfering only the outline built clean.
  4. I added the opening's bed chamfer.
  5. I rewrote the docstring for the front-down orientation.
  6. I added the compare numbers to the docstring.
  7. I corrected the screw-length and edge-distance numbers in the docstring.
  8. I derived the countersink width from `screw.head_d + head_play`.
  The alt counterbore file and `aicad compare` were extra builds that edited nothing in `parts/`.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, fitting-parts. Printed back-down, the build also listed `mounting-and-bracing`, via `load-across-layers`. It is not listed now.
- **Matches the conventional design:** yes. It is the standard US single-gang toggle plate, 2.75 x 4.5in, with two #6-32 countersunk holes 3.281in apart above and below a 10.5 x 23.8mm toggle slot. It is flat-backed and printed as a solid 4mm plate. It leaves out the moulded plate's raised rim and hollow back, which I judged unprintable without support and weaker as a print (option 3 in the docstring).

## Design

- **Pieces:** one Part, `SwitchPlate`, fdm and PETG (from `project.toml`). It joins the wall by its back face (port `wall`, `load="up"`) and the old screws through port `screws` (hole pattern, `hardware=SCREW_6_32`). The screws are bought in, so they are in the bill of materials and are not modelled.
- **Model:**
  - A rounded-rectangle `Extrude` 69.85 x 114.3 x 4mm with 3mm corners, modelled as it sits on the wall (back at z=0, front at z=4).
  - The toggle opening is a rounded-rectangle cut-`Extrude` with 1mm corners.
  - Two `Holes(clearance(SCREW_6_32))` are 83.34mm apart, i.e. 3.281in.
  - A `Chamfer` of 1.95mm on the hole edge makes a 90deg countersink 8mm across.
  - The 0.4mm bed chamfer is on the front outline and the opening.
- **Custom bolt:** the catalog has no #6-32, so `SCREW_6_32 = Bolt(d=3.5mm, head_d=7.6mm, head_h=2.3mm, clearances normal 3.8mm)`. `clearance()` gives a 4.1mm hole.
- **Options:**
  1. A countersunk solid plate, printed front face down (chosen).
  2. The same plate counterbored, in `alt/switch_plate_counterbore.py`. I compared it with `aicad compare parts/switch_plate.py --option "counterbore alt/switch_plate_counterbore.py"`.
     - Both are 69.85 x 114.3 x 4mm. Mass is 38.99g countersunk against 38.84g counterbored.
     - The countersunk plate has 9/9 checks and no lint. The counterbored one has 1/2 checks and `potential-overhang` x2.
     - Its failed check is the 2mm of plate left under the head (only 1.5mm remains). Its pocket floor is an 8mm bridge, and it leaves a square ledge under the head.
  3. A moulded-style plate with a raised rim and hollow back. I did not model it; the docstring rejects it on overhang and thin-back grounds.
- **Why it should not crack:** the plate is 4mm thick. The 45deg cone spreads the head's load. A countersink leaves 2.05mm of full-diameter hole wall (4 - 1.95). The screw holes sit 13.43mm from the edge. The opening's corners are rounded 1mm.
- **Orientation:** the front face lies on the bed, so `print_direction = [0, 0, -1]`. It is the largest flat face and the smoothest, and the only load is a compression through the layers that points toward the bed. The back face against the wall is the top surface of the print, flat, with nothing standing out of it.
- **Departures from a skill's convention:** none, apart from the 4mm thickness, which exceeds the skill's 2mm screw wall because the countersink consumes 2mm of it. The countersink rims on the bed carry no chamfer, since a chamfer there overhangs 67.5deg. The docstring says so.

## Check items

- `designing-an-object/intake`: **holds**. The docstring "Intake" lists purpose, load, plain or fancy, and constraints (process, material, white, the two old screws, flat on the wall, no cracking). Each is marked given or assumed. The plate size, screw pitch, opening size, screw head size and 4mm thickness are marked assumed.
- `designing-an-object/options`: **holds**. The docstring lists 3 options, the chosen one and why. The structurally plausible alternative (counterbore) is modelled in `alt/switch_plate_counterbore.py` and compared, with the numbers above.
- `designing-an-object/pieces`: **holds**. One physical piece, one Part (`switch_plate`), fdm/PETG from the project. The screws are bought in. No Assembly is needed.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows `port switch_plate.wall -> switch_plate.plate.start load +z (up)`. The wall's reaction on the back face points into it. The screw pattern port `screws` has `hardware=` and no `load=`, and the load is stated on the face port at the same interface. There is no `load-unsupported`, `load-unstated`, `load-on-brace` or `port-obstructed` warning in the build, and `aicad review` reports "no load-unsupported; no load-unstated".
- `designing-an-object/skills-answered`: **holds**. Every item of the 3 listed skills is answered below.
- `designing-an-object/checks-pass`: **holds**. The build is ok, 9/9 checks pass and there are no warnings. `aicad review` marks it "holds".
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The docstring's "Departures" section and this report say that only the 4mm thickness and the bare countersink rims on the bed depart. For the review hint about screw length: the docstring assumes 1/2in screws. 12.7mm less the 4mm plate leaves 8.7mm past the plate, and the plate is 1 to 1.5mm thicker than a typical old one. The docstring names the risk and says to buy 6-32 x 1/2in if the old screws are shorter. The thinnest web is 3.6mm (`aicad review`); there is no web under 2mm and no boss root.
- `designing-for-fdm/orientation`: **holds**. The docstring says the front face is on the bed, why, and that `print_direction = [0, 0, -1]` in `project.toml`. The model is as used, with the back at z=0.
- `designing-for-fdm/layers`: **holds**. Nothing bends, hooks, clamps or flexes. The only load is the screws' clamp, a compression toward the bed. There is no `load-across-layers` warning in the build (`aicad review`: "no load-across-layers").
- `designing-for-fdm/bed-face`: **holds**. `aicad measure parts/switch_plate.py "switch_plate.plate.end.area"` gives 7454.54mm², a flat face over 70 x 114mm. `bbox(switch_plate)` is z 0 to 4mm, so nothing is below it. Render: `out/switch_plate-along-z.png`.
- `designing-for-fdm/overhangs`: **holds**. There is no `potential-overhang`. The only down-facing face is the 45deg countersink cone, which is at the limit (max 45deg). No `allow()` is used.
- `designing-for-fdm/round-tops`: **holds**. The screw holes are 4.1mm across (`measure switch_plate.fixings.wall.diameter` = 4.1mm), under 5mm. The 10.5 x 23.8mm opening has upright walls, and the print's up-direction is along its axis, so no round top is formed.
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof. The counterbore option had one and was rejected for it.
- `designing-for-fdm/walls`: **holds**. `check min_wall` passes and there is no `thin-wall` warning. The plate is a uniform 4mm, and the thinnest web is 3.6mm (`aicad review`). A countersink leaves 2.05mm of hole wall (`check "2mm or more of full-diameter hole wall..."`).
- `designing-for-fdm/hollow`: **not applicable**. The plate is solid, with no hollow or pocket over a base.
- `designing-for-fdm/corners`: **holds**. The opening's inside corners are 1mm (`open_r`, check "the toggle opening's inside corners are rounded 1mm or more"). The outline's corners are 3mm. There is no boss or standoff root.
- `designing-for-fdm/flex`: **not applicable**. There is no flexing feature.
- `designing-for-fdm/bed-chamfer`: **holds**. `self.bed` chamfers the front outline 0.4mm, and `self.bed_opening` does the same to the opening's edge on the bed. The countersink rims on the bed have no chamfer. The docstring says why: a chamfer there overhangs 67.5deg, which the `potential-overhang` warning showed in cycle 2. Render: `out/switch_plate-front-section-xz-41.67mm.png`.
- `designing-for-fdm/standard`: **not applicable**, with a caveat. No published-standard geometry in the working-to-a-standard sense is modelled. The plate's size and screw pitch are NEMA WD 6 / UL 514 typical values, labelled assumed in the docstring and checked in `check()`. No document was available to cite, and no skill or catalog entry carries them.
- `fitting-parts/from-mating-part`: **holds**. The holes are `clearance(self.screw)` from the custom `SCREW_6_32` (4.1mm). The countersink width is `self.screw.head_d + self.head_play` (a param, 0.4mm), not a bare number. The opening's size is the toggle lever's, not hardware, and is a labelled assumed param.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector or Plug.
- `fitting-parts/reach`: **holds**. There is no `opening-too-small` warning (`aicad review`: "no opening-too-small").
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no insert or self-tapping boss. The screws thread into the switch's yoke.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in. The plate is one Part with no mating part to `gap()` or `no_interference` against. `aicad review` flags "no check named gap", and that is the reason it does not apply.

## Measurements

The user gave no explicit sizes. These are the sizes that follow from the request.

- Flat against the wall, back face at z=0: `aicad measure parts/switch_plate.py "bbox(switch_plate)"` gives min (-34.925, -57.15, 0), size 69.85 x 114.3 x 4mm. `"switch_plate.plate.start.area"` is 7700.68mm², equal to `"switch_plate.wall.area"`, so the back is one flat face.
- The old screws' holes are 3.281in apart: `"bbox(switch_plate.fixings[0])"` is centred at y=-41.67 and `"bbox(switch_plate.fixings[1])"` at y=+41.67, so 83.34mm, i.e. 3.281in.
- The clearance hole for #6-32 is 4.1mm: `"switch_plate.fixings.wall.diameter"` = 4.1mm.
- The countersink is 8mm across at the front face, a 90deg cone. `"switch_plate.countersink.faces"` has area 104.83mm² for 2 cones; one cone is 52.4mm², which matches a cone from 4.1mm to 8mm across.
- 2.05mm of hole wall is left under the countersink (4 - 1.95). The check "2mm or more of full-diameter hole wall..." passes.
- The toggle opening is 10.5 x 23.8mm: `"bbox(switch_plate.opening)"` is 10.5 x 23.8mm, and `"switch_plate.opening.side[1].center"` is x=5.25mm.
- The hole wall is 27.72mm from the opening (`"distance(switch_plate.fixings.wall, switch_plate.opening.side[0])"`) and 13.43mm from the plate edge (`"distance(switch_plate.fixings.wall, switch_plate.plate.side[2])"`).
- Mass is 38.99g (`"mass(switch_plate)"`).

## Friction

- Wanted: a plain face-down print for a part whose clamp load presses toward the bed, plus a bed chamfer on the face's outline only. Had to write: `edges_between=(plate.end, plate.side)` and `edges_between=(plate.end, opening.side)`, after `edges_of=plate.end` chamfered the countersink rims too and raised `potential-overhang`. Fix: a line in `designing-for-fdm` on `Chamfer(..., edges_of=face)` also taking hole and countersink rims, and a pointer to `edges_between=(face, part.side)` for the outline.
- Wanted: to know which way to model and print a part pressed onto a wall by screws. The `wall` port with `load="up"` and `print_direction` +z raised `load-across-layers`, though the clamp is compression. Had to write: print the front face down (`print_direction = [0, 0, -1]`) so the load presses toward the bed, which silences it. Fix: an example or note in `mounting-and-bracing` or `designing-for-fdm` for a flat plate screwed to a wall (a cover plate or escutcheon), saying which face to print down and why the lint fires on a back-down print.
- Wanted: the NEMA/UL switch-plate dimensions and #6-32 sizes. Had to write: my own values, labelled assumed (2.75 x 4.5in, 3.281in pitch, a 10.5 x 23.8mm opening, a 7.6mm head). Fix: a catalog entry or a skill resource for common wall-plate and imperial fastener sizes (#4 to #10 screws are missing).
- Wanted: to say a hole pattern's hardware is a custom bolt. Had to write: `Bolt(name="#6-32", ..., clearances={...})` and `hardware=self.screw`, which worked. The `aicad catalog bolt` output only says "your own: Bolt(...)", for a metric M2 example. Fix: an imperial example.
- Wanted: a render view looking along the plate (the brief's `--views iso,front`). Had to write: render `front` too, which shows the plate edge-on because the plate lies in xy. I added `top`, `back` and sections `xz:41.67` and `yz:0` (the `front` ones are the useful views) to see the face. Fix: `--views` with `top` listed in the brief for flat parts.
- Wanted: `aicad review` for `designing-an-object/explained` to check the screw length. It says "every screw: its length is at most what it clamps plus the blind hole's depth", but the catalog's `Bolt` has no length and the model has no switch to clamp into. Had to write: the docstring assumes 1/2in screws and states the margin. Fix: a `Bolt` length param, or say in the skill that screw length is a docstring item for through-clearance holes.
- Wanted: `aicad build --help` to say which skills a build lists and why. It listed `mounting-and-bracing` only while a lint fired. Fix: none needed.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/switch_plate-2/project/out/switch_plate-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/switch_plate-2/project/out/switch_plate-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/switch_plate-2/project/out/switch_plate-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/switch_plate-2/project/out/switch_plate-back.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/switch_plate-2/project/out/switch_plate-along-z.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/switch_plate-2/project/out/switch_plate-front-section-xz-41.67mm.png` (through a screw hole's countersink)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/switch_plate-2/project/out/switch_plate-iso-section-xz-41.67mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/switch_plate-2/project/out/switch_plate-top-section-xz-41.67mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/switch_plate-2/project/out/switch_plate-front-section-yz.png` (through the toggle opening)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/switch_plate-2/project/out/switch_plate-iso-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/switch_plate-2/project/out/switch_plate-top-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/switch_plate-2/project/out/compare/compare.png` (countersunk against counterbored; `compare.md` is beside it)