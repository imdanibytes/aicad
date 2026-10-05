# Arca-Swiss camera plate (session arca_plate-1): CNC, aluminium 6061

## Result

- **Builds:** yes. `aicad build parts/arca_plate.py` gives "ok — 18 checks passed", with no error, no warning and no `deprecated` diagnostic. `aicad test <project>` gives "ok — 1 part passed".
- **Checks passing:** 18/18.
  - Plate (14 checks): `min_wall(0.8mm)`, the 38mm Arca-Swiss width, the 45deg flank, a top face of at least 25mm, the stock bar, the stock thickness, the counterbore (DIN 974-1, 11mm), 3mm or more of plate under it, the 6.6mm clearance, hole depths, the 0.4mm edge break, the pin hole's depth, the 15um dowel press, the web, and the dowel offset.
  - Assembly (3 checks): the dowel is 3mm proud, its diameter matches the hole's nominal, and it is at least 1.25 diameters deep in the plate.
- **Warnings:** none in the final build. The lip option, which is outside `parts/`, had one `port-obstructed` warning on its camera face. I allowed it on that port with a reason: the lips stand on that face by design.
- **Edit->build cycles:** 7.
  1. The port `screw` clashed with the param `screw` (`duplicate-name`). The message named the fix.
  2. The end-face `Chamfer` failed with `feature-failed` and no reason, because the profile had a `.fillet()` on it. Replacing the fillets with explicit 45deg segments fixed it.
  3. The same fillet/chamfer problem, finished in the previous step.
  4. A `TypeError: must be real number, not Quantity` in `checks()`. It came from passing a length to `atan2`. I fixed it with `/ mm`.
  5. The lip option's `port-obstructed` warning, fixed with a narrow `allow` on its port.
  6. A real bug. I had computed the flank's top width as `w - land - bevel`, so the flank ran 5mm in while rising 4mm, about 38.7deg. My own 45deg check passed anyway, because it was computed from the params. I found it by running `aicad query "faces(plate, tag=*body.side[bevel])"`, which showed a normal of (0.62, 0, 0.78). I fixed it with a `top_u()` / `flank_run()` pair that the check now reads, then re-queried (see Measurements).
  7. Docstring numbers updated after `aicad compare`.
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts. I also read working-to-a-standard by name, since no build lists it.
- **Matches the conventional design:** partially.
  - Conventional: a 38mm dovetail with 45deg flanks, a 1/4-20 screw with a recessed head, a break on every edge, and an anti-twist feature.
  - Guidance: no skill or resource has Arca-Swiss numbers. The 38mm width, 45deg flank, 12mm height and 4mm rise are typical values written from memory (see Friction).
  - Author: I used one round screw hole rather than the usual adjustable slot. I did not give the profile a taller dovetail.
  - Language: aicad has no threads, so 1/4-20 UNC is only named. It has no tolerance model, so the dovetail's 38.0/37.9mm band is only in the docstring.

## Design

- **Plate** (CNC, aluminium 6061).
  - It is cut from 40 x 12mm flat bar, 95mm long.
  - The profile is a 38mm dovetail with 45deg flanks, widest at the clamp side. It has a 1mm vertical land, a 4mm flank, and a 30mm-wide top flat above the flank.
  - It has an 11mm counterbore (6.75mm deep) from the underside. A 6.6mm clearance hole goes through, with the 1/4-20 screw named on the port `camera_screw`.
  - A 4mm blind pin hole, 5mm deep and 25mm along the length, is sized `fit(4mm, "press")`, so it is 3.985mm.
  - Every edge is broken 0.4mm.
  - It joins the camera through the screw, the pin and its top face. It joins the clamp through the dovetail and its underside.
- **Dowel pin** (bought in, `process = "none"`, steel). It is Ø4 x 8mm, pressed 5mm into the plate with `joint(plate.pin_seat, pin.foot)`, standing 3mm proud into the camera's pin hole.
- **Screw:** a 1/4-20 UNC cap screw, bought in and named in the bill of materials. It is not a Part, but the plate carries its holes.
- **Options:**
  1. A pressed dowel pin (chosen).
  2. A 2mm lip at each end of the top, with the 90mm base sitting between them (`options/arca_plate_lip.py`, a `Plate` subclass).
  3. Friction only with a cork pad. I did not model it, since it is what twists.
  - `aicad compare parts/arca_plate.py --option "lip options/arca_plate_lip.py"` gave:

    | | pin plate | lip plate |
    |---|---|---|
    | Size | 38 x 90 x 15mm | 38 x 96 x 14mm |
    | Mass | 91.58g | 98.12g |
    | Checks | 18/18 | 11/11 |
    | Parts | 2 | 1 |

  - The lip plate needs 14mm bar, a 2mm face pocket and a camera base of exactly 90mm. I chose the pin.
- **Departures from a convention:**
  - The flanks are cut with a 45deg chamfer mill, not the round end mill the skill assumes. They face up and out, so there is no undercut.
  - The bottom's long edges are broken by hand-deburring, because they face the fixture in setup 2.
  - The dovetail width is a locating face, so I state it as 38.0 to 37.9mm.
  - working-to-a-standard's "every dimension from the document" is followed only in part (see Friction).
- **Setups:**
  1. Underside up, gripped by the long sides: the counterbore and the through hole.
  2. Top up on a fixture, held by the screw through its own counterbore and two side pins: the dovetail, the pin hole, the ends and the breaks.

## Check items

- `designing-an-object/intake`: **holds**. The docstring lists purpose, load, anti-twist, plain or fancy, size, process, profile, fixing and tolerances, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists three options and chooses one. Two structures are modelled and compared with `aicad compare`; the numbers are in the Design section and the docstring.
- `designing-an-object/pieces`: **holds**. `Plate` is cnc aluminium_6061 and `Pin` is none/steel, placed by the `ArcaPlate` Assembly with a `joint`. `aicad inspect` shows both.
- `designing-an-object/loads`: **holds**. `camera -> body.side[top]` has load -z (down), and `clamp -> body.side[bottom]` has load +z (up). `camera_screw` is a hole-pattern port with no load, and the load at that interface is on `camera`. The build has no `load-unsupported` warning.
- `designing-an-object/skills-answered`: **holds**. This section answers every item of the three skills.
- `designing-an-object/checks-pass`: **holds**. 18/18 checks pass, with no warnings and no `deprecated` diagnostic.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See Design, "Departures", and the docstring.
- `fitting-parts/from-mating-part`: **holds**.
  - The screw hole is `clearance(UNC_1_4)`, measured at 6.6mm.
  - The pin hole is `fit(pin_d, "press")`, measured at 3.985mm.
  - The counterbore is DIN 974-1's 11mm, with a check that it exceeds the 9.5mm head.
  - The counterbore is a standard's number, not `clearance()`.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector or Plug.
- `fitting-parts/reach`: **holds**. The build has no `opening-too-small` warning.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no insert or boss.
- `fitting-parts/press-stated`: **holds**. The check "the dowel is pressed in by 15um, inside the project's press fit: its hole is 3.985mm" computes `pin_d - fit(pin_d, "press")`.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing in this design slides or drops in. The pin is pressed. The camera's pin hole is not modelled.
- `machining-parts/stock`: **holds**. The docstring names the 40 x 12 x 95mm bar. The check "stock: cut from 40 x 12mm flat bar, 95mm long; every size within it" and the stock-size check both pass.
- `machining-parts/setups`: **holds**. Two setups, each named in the docstring with its clamped faces and datum. The flanks face up, so there is no undercut.
- `machining-parts/inside-corners`: **not applicable**. There is no pocket, slot or step with a vertical inside corner. The flank-to-vertical corner is a 135deg corner along the length, and every vertical corner of the outline is an outside corner.
- `machining-parts/pocket-depth`: **holds**. The check "hole depths at most 4 times their diameters (typical): through hole and counterbore" and the "pin hole at most 4 times its diameter deep (typical)" check both pass. The depths are 12/6.6, 6.75/11 and 5/4.
- `machining-parts/walls`: **holds**. `min_wall(0.8 * mm)` is in `Plate.checks()` and passes.
- `machining-parts/holes`: **holds**. 6.6mm is ISO 273's clearance and 4mm is a standard drill, reamed. 1/4-20 UNC is named on the `camera_screw` port's `hardware=` and in the docstring. The plate has no tapped hole.
- `machining-parts/heads`: **holds**. The 11mm counterbore (DIN 974-1) is 6.75mm deep, 0.4mm more than the head. `measure distance(cbore.bottom, camera)` gives 5.25mm of plate under it, and a check requires 3mm or more.
- `machining-parts/tolerances`: **holds**. The only fits are the dowel's press, stated in a check, and the dovetail's 38.0 to 37.9mm, stated in the docstring. `[fits]` is set to `clearance` 0, `press` -0.015mm and `close` 0.01mm. Everything else is at the shop's default.
- `machining-parts/edges`: **holds**. A 0.4mm break is on every outside edge: the profile's corners as chamfer segments, both end faces, and the three hole mouths, each with a `Chamfer`. The 135deg land/flank corners are already open. The bottom's long edges are modelled as a chamfer and made by hand-deburring. A check requires 0.2 to 0.5mm.
- `machining-parts/turned`: **not applicable**. The part is milled.
- `machining-parts/standard`: **does not hold**. The Arca-Swiss dovetail is a de-facto standard with no table in any skill. The 38mm width and 45deg flank are typical values I wrote down myself, with no source document, and I marked them typical.

## Measurements

- Length about 90mm: `aicad measure parts/arca_plate.py "bbox(arca_plate.plate)" --root <project>` gives size (38mm, 90mm, 12mm).
- Dovetail width 38mm: the same bbox, x from -19 to 19.
- Plate to its top face, 12mm: `"distance(arca_plate.plate.camera, arca_plate.plate.clamp)"` = 12mm.
- Flank at 45deg: `aicad query parts/arca_plate.py "faces(arca_plate.plate, tag=*body.side[bevel])"` gives normal (0.707107, 0, 0.707107).
- Screw hole: `"arca_plate.plate.screw_hole.wall.diameter"` = 6.6mm.
- Counterbore: `"arca_plate.plate.cbore.wall.diameter"` = 11mm, and `"arca_plate.plate.cbore.bottom.center"` is at z = 6.75mm.
- Pin hole: `"arca_plate.plate.pin_hole.wall.diameter"` = 3.985mm, centre y = 25mm.
- Pin proud: `"bbox(arca_plate.pin)"` gives z 7 to 15mm, so it stands 3mm above the top at z = 12mm.
- Plate under the counterbore: `"distance(arca_plate.plate.cbore.bottom, arca_plate.plate.camera)"` = 5.25mm.
- Mass: `"mass(arca_plate)"` = 91.58g.

## Friction

- Wanted: the Arca-Swiss dovetail's sizes (width, flank, depth, plate thickness) and the clamp's orientation. Had to write: typical values from memory, in the docstring and as named constants. Fix: a row for Arca-Swiss in `working-to-a-standard/resources/numbers.md`, with the profile drawing and its orientation. I could not tell whether the dovetail is widest at the clamp side or at the camera side.
- Wanted: a tripod 1/4-20 screw from `aicad catalog`. Had to write: `Bolt(name="1/4-20 UNC", ..., clearances={...})` by hand. `aicad catalog 1/4` and `aicad catalog UNC` find nothing. Fix: add imperial screws (1/4-20, 3/8-16) to the catalog, or say in `aicad catalog bolt` that none exist.
- Wanted: to know whether `clearance()` adds `[fits] clearance` to a custom `Bolt`'s `clearances=` values. Had to write: I measured 6.6mm, with `[fits] clearance` at 0, so I could not tell. Fix: say so in the `aicad catalog bolt` text.
- Wanted: a trustworthy `check()` for a derived size such as a 45deg flank. Had to write: a check computed from the same params as the geometry, which passed while the geometry was 38.7deg, because it was tautological. Fix: have the skill say a check must measure the built model (`aicad query` or `measure`), or add a measured-angle helper.
- Wanted: a `Chamfer(edges_of=end_face)` on an extrude whose profile has `.fillet()` corners. Had to write: explicit 45deg segments in the profile. The build gave `feature-failed ... chamfer d=0.4mm failed` with no reason. Fix: a reason in the message, such as "tangent edge chain".
- Wanted: `machining-parts` guidance on holding a profiled bar whose side faces are cut, and on downward-facing breaks. Had to write: an invented fixture held by the part's own counterbore, with the bottom's edges hand-deburred. The skill's tabs and vice-sides advice does not cover a part cut on its long sides. Fix: a worked fixture and tab example, and a rule for edges that face the fixture.
- Wanted: a pressed dowel with `no_interference`. Had to write: no `no_interference`, since the 15um overlap would fail it, so I used a check naming the 15um interference. Fix: let `no_interference` take an allowed overlap for press fits, or say how a pressed pin is meant to be checked.
- Wanted: a pin or lip anti-twist convention. Had to write: my own pin and lip, with sizes guessed (a 25mm offset, a 4mm Ø). No skill covers mounting something to a camera or preventing rotation about a screw. Fix: a rule of thumb for an anti-rotation feature (a pin offset, a lip, a second screw).
- Wanted: the build to list `mounting-and-bracing` consistently. It was listed for the failed build (`load across camera`, `clamp`), was absent for the passing one, and returned for the lip option. Fix: make the listing rule clear: a loaded face square to its load does not list it.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/arca_plate-1/project/out/arca_plate-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/arca_plate-1/project/out/arca_plate-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/arca_plate-1/project/out/arca_plate-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/arca_plate-1/project/out/arca_plate-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/arca_plate-1/project/out/arca_plate-iso-section-yz.png` (through the screw, the counterbore and the pin, length-wise)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/arca_plate-1/project/out/arca_plate-front-section-xz.png` (through the screw hole and the counterbore, at y = 0)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/arca_plate-1/project/out/arca_plate-front-section-xz-25mm.png` (through the dowel, the dovetail profile and the pin hole, at y = 25mm)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/arca_plate-1/project/out/compare/compare.png` and `compare.md`