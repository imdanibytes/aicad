# Switch plate (session switch_plate-1): fdm, PETG

## Result

- **Builds:** yes. `aicad build parts/switch_plate.py` is ok, with no diagnostics. `aicad test` passes (1 part).
- **Checks passing:** 8/8 (min_wall; screw-head bearing ring at least 1mm; plate at least 2mm thick under a screw; hole edge at least 2 diameters from the plate's side, from its end and from the toggle opening; opening corners filleted at least 1mm; bed chamfer 0.4 to 0.5mm).
- **Warnings:** none in the final build. The first build had one `load-across-layers` on the `wall` port. I had stated `load="up"` (+z), but +z is the print direction because the wall's normal is z in my axes. The real load is the plate's weight carried up the wall's face by the screws and friction, so I restated it as `load="+y"`. The clamping force is compression through the layers, which is not a layer-pulling load. No `allow()` is used.
- **Edit->build cycles:** 3.
  - Cycle 1: the `load-across-layers` warning above. I found the fix by reading the lint text and `inspect`.
  - Cycle 2: a refactor for the option file (`extras()` and `wall_face()` hooks). It built clean.
  - Cycle 3: docstring edit with the compare numbers.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, fitting-parts, mounting-and-bracing. I also read `working-to-a-standard` by name.
- **Matches the conventional design:** partially.
  - It matches on the NEMA WD 6 single-gang "standard" plate, the toggle opening, the yoke screw spacing and the 6-32 screw holes.
  - It departs from the injection-moulded plate in having no skirt or rim: it is a flat 3mm plate.
  - The values are typical, from memory of makers' drawings. No source I was allowed to read gives them: the guidance was silent (see friction).

## Design

Pieces: one Part, `SwitchPlate` (PETG, process fdm, printed). It is screwed to the switch's yoke by 2 x 6-32 screws from the old plate. These are bought in, listed in the docstring's bill of materials, and modelled as their holes. The switch, yoke and wall box are not modelled.

Options considered:
1. **Flat 3mm plate, back on the bed (chosen).** The whole back is one flat face on the wall. Nothing overhangs or bridges.
2. **Plate with a 1.6mm x 2mm perimeter skirt** (the moulded plate's shape), in `options/switch_plate_skirt.py`.
   - `aicad compare parts/switch_plate.py --option "skirt options/switch_plate_skirt.py"` gives flat 69.85 x 114.3 x 3mm, 29.258g, 8/8 checks, no lints. The skirt version is 69.85 x 114.3 x 5mm, 30.706g, 8/8, no lints.
   - Compare does not separate them. I chose flat on structure: the skirt holds the middle 2mm off the yoke ears, so the screws bend the plate as they pull it down, which is the load that cracks printed plates. Flat is also what "sit flat against the wall" says.
3. **Printed on its edge.** Rejected: the layers would run across the plate's bending, and it would be a 114mm tower of a 3mm wall.

Not cracking when tightened:
- 3mm of PETG, not PLA.
- A head bearing ring of 1.15mm all round each hole.
- Hole edges more than 2 diameters from the plate's edges and the opening (13.3mm to the end, 27mm to the opening).
- Opening corners filleted 1.5mm.
- The plate lies flat, so the screws clamp it rather than bend it.

Departures from a skill's convention:
- **Wall port load.** The `load=` convention says "into the face". I state `+y`, along the wall face, because the weight is carried in shear and friction and the clamp load is compression. A port `load="up"` would be +z and would wrongly trigger `load-across-layers`. See friction.
- **Opening not from `clearance()`.** The toggle opening is the standard's size (10.3 x 23.7mm), not a `clearance()` of a catalog part. The toggle is not in the catalog, and the standard's opening already has about 0.8mm of slack a side.
- **Skills not followed literally.** `mounting-and-bracing` is written for brackets, so most of its items do not apply to a plate.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake lists purpose, load, plain or fancy and constraints, each marked given or assumed (`parts/switch_plate.py`, lines 3-21).
- `designing-an-object/options`: **holds**. Three options are listed, and the chosen one's why cites the `aicad compare` numbers. The skirt option is modelled in `options/switch_plate_skirt.py` and builds 8/8.
- `designing-an-object/pieces`: **holds**. One Part with process fdm and material petg (`inspect`: "process fdm (project default) material petg"). A one-piece object needs no Assembly.
- `designing-an-object/loads`: **holds**. `inspect` shows the port `switch_plate.wall -> body.start load +y`. The `fixings` hole-pattern port takes no `load=`, and the load is stated on the face port at the same interface (the plate's back). There is no `load-unsupported` or `load-unstated`, and `review` reports none.
- `designing-an-object/skills-answered`: **holds**. Every item of the four skills is answered in this section.
- `designing-an-object/checks-pass`: **holds**. Build ok, 8/8 checks, no warnings. `review` reports "holds" for it.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Departures are named in Design and in the docstring.
- `designing-for-fdm/orientation`: **holds**. The docstring says the back lies on the bed: it is the flat face, the bed's face is the flattest, it is large (70 x 114mm), and the load is along the layers. It is modelled that way up, and `print_direction` is [0,0,1].
- `designing-for-fdm/layers`: **holds**. The plate bends only about in-plane axes. The clamp is compression through the layers. There is no `load-across-layers` warning in the final build (`review` lists "no load-across-layers").
- `designing-for-fdm/bed-face`: **holds**. The back is one flat 70 x 114mm face with nothing reaching below it. See `out/switch_plate-bottom.png` (looking up at the back) and `out/switch_plate-along-z.png`.
- `designing-for-fdm/overhangs`: **holds**. Every wall is vertical, there is no `potential-overhang`, and there is no `allow()`. The section `out/switch_plate-right-section-yz.png` shows straight walls.
- `designing-for-fdm/round-tops`: **holds**. The only round holes are the two screw holes, 4.29mm across (`measure switch_plate.screws.wall.diameter` = 4.2878mm), under the 5mm `max_round_top`. The toggle opening is a rounded rectangle cut straight through the plate, and the plate is flat on the bed, so its walls are vertical and have no roof.
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof anywhere.
- `designing-for-fdm/walls`: **holds**. `min_wall()` passes. The plate is 3mm and uniform, and 2mm or more is needed under a screw. `review` reports the thinnest web as 2.5mm, which is at the bed chamfer. Check `plate at least 2mm thick`.
- `designing-for-fdm/hollow`: **not applicable**. There is no hollow or pocket over a base.
- `designing-for-fdm/corners`: **holds**. The toggle opening's inside corners are 1.5mm fillets (param `opening_corner`, check `the opening's corners are filleted 1mm or more`). The plate has no standoffs or bosses, and the outside corners are 4mm.
- `designing-for-fdm/flex`: **not applicable**. No flexing feature.
- `designing-for-fdm/bed-chamfer`: **holds**. `Chamfer(0.5mm, edges_of=self.body.start)` (line 106). The check `the bed chamfer is 0.4 to 0.5mm` passes. The chamfer is visible at the back edge in `out/switch_plate-front-section-xz-41.65mm.png`.
- `designing-for-fdm/standard`: **holds**. Sizes are named constants with their source (NEMA WD 6 single-gang plate, yoke screw spacing, #6-32). The constants are marked typical where taken from makers' drawings (lines 76-86). The outline's 4mm corner radius is a typical value (a `corner` param), not a standard's. See Measurements.
- `fitting-parts/from-mating-part`: **holds**. The screw holes are `clearance(SCREW_6_32)`, from a custom `Bolt` of 6-32 sizes (4.288mm, which is 0.157in plus the 0.3mm printer allowance). The toggle opening is the standard's opening, not a round number added to the toggle's size, and the allowance is not added twice. The toggle itself is not in the catalog.
- `fitting-parts/plug-envelope`: **not applicable**. No connector.
- `fitting-parts/reach`: **holds**. There is no `opening-too-small` (`review` marks this "holds").
- `fitting-parts/bearing-seat`: **not applicable**. No bearing.
- `fitting-parts/insert-boss`: **not applicable**. No insert or boss. The screws go into the yoke's tapped ears, not into the plastic.
- `fitting-parts/press-stated`: **not applicable**. No press fit.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in. The plate is screwed flat, so a `gap()` or `no_interference` has nothing to measure.
- `mounting-and-bracing/load-stated`: **holds**. The wall port states `load="+y"`, along the face (see Result and Design). There is no `load-unsupported`.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. It is not a bracket or hook, and `review` shows no `port-obstructed` or `load-on-brace`.
- `mounting-and-bracing/brace-below`: **not applicable**. No brace.
- `mounting-and-bracing/arm-length`: **not applicable**. No shelf or arm.
- `mounting-and-bracing/wall-fixing`: **holds**. There are two fixings in the plate, at y = +/-41.67mm. The 15mm-from-the-arm rule does not apply because there is no arm. The screws go into the yoke's ears, which the wall box carries, so there are no studs or anchors to name.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. No shelf.
- `mounting-and-bracing/hanging`: **not applicable**. Not a cabinet or rack.
- `mounting-and-bracing/print-orientation`: **holds**. The back is on the bed and the load is in the layers' plane. There is no `load-across-layers` warning.

`aicad review parts/switch_plate.py` gave 2 hold, 0 fail and 33 needs-judgement. Each needs-judgement item is answered above. The review's notes were:
- `designing-an-object/explained`: its prompts on screw length, webs under 2mm and unfilleted roots do not apply. There is no blind hole, the thinnest web is 2.5mm, and there are no roots.
- `designing-for-fdm/walls`: its hole-wall measure is covered by the edge-distance checks.
- `fitting-parts/sliding-fit`: it asks for a `gap()` and `no_interference`, but nothing here slides or drops in (not applicable, as above).

## Measurements

- **Plate 2.75 x 4.5in (69.85 x 114.3mm), 3mm thick.**
  - `aicad measure parts/switch_plate.py "bbox(switch_plate)"` gave size (69.85mm, 114.3mm, 3mm).
  - 2.75in is 69.85mm and 4.5in is 114.3mm, so this matches.
- **Screw centre spacing 3.281in (83.34mm), centred on the opening.**
  - `aicad measure ... "switch_plate.screws[0].center"` gave (0, -41.6687, 1.75)mm, and `switch_plate.screws[1].center` gave (0, 41.6687, 1.75)mm.
  - The spacing is 83.337mm, which matches.
- **Toggle opening 0.406 x 0.935in (10.31 x 23.75mm).**
  - `aicad measure ... "bbox(switch_plate.toggle)"` gave size (10.3124mm, 23.749mm, 2.5mm).
  - The 2.5mm is the cut's span after the 0.5mm back chamfer takes the first 0.5mm of the 3mm plate. The opening goes through the whole plate.
- **Screw hole.**
  - `aicad measure ... "switch_plate.screws.wall.diameter"` gave 4.2878mm.
  - That is 0.157in (3.988mm) plus the 0.3mm printer allowance for a 3.5mm 6-32 screw.
- **Mass.** `aicad measure ... "mass(switch_plate)"` gave 29.258g.
- **Given by the user:** the standard toggle, the two screws and "sit flat". The back is one flat 70 x 114mm face on z = 0, as in the bottom render.

## Friction

- Wanted: the standard single-gang plate's sizes (plate, toggle opening, screw spacing, #6-32 screw) from a document I could read. Had to write: values from memory, marked typical, and a custom `Bolt` for 6-32. Fix: add a wall-plate/NEMA WD 6 and a #6-32 entry to `working-to-a-standard`'s `numbers.md` or the catalog; the catalog has only metric bolts and 'catalog switch' finds nothing.
- Wanted: to say the plate rests on a wall and is held by screws, with the wall in the part's x-y plane. Had to write: `load="+y"` along the face, after `load="up"` (+z, into the face) gave `load-across-layers`. The `load=` text says "into the face" and `"up"` on a face held against a wall, but in my axes "up" was wall-normal. Fix: say in `mounting-and-bracing` or `designing-an-object/decisions.md` that a plate screwed flat to a wall states its weight's direction along the face, and that a clamp load through the thickness needs no `load=`. The lint also reads a compression along the print direction as a pull.
- Wanted: `compare` to tell a flat plate from a skirted one on stiffness or crack risk. Had to write: the argument in the docstring, since compare gave only size, mass, checks and lints. Fix: compare could note which structure carries the load differently.
- Wanted: `aicad render --views front` to show the face of a plate lying in x-y. Had to write: `along-z` and `bottom`, as `front` looks along +y and shows the plate edge-on. Fix: help text or a skill note on which view shows a flat plate's face.
- Wanted: `Holes(...).through(face)` to take a countersink or counterbore for a pan head. Had to write: plain clearance holes, since a front-face recess would sit over the bed and `Holes(counterbore=)` is not available yet. Fix: M6a's hole vocabulary.
- Wanted: to measure each hole's own diameter by index (`screws[0].wall.diameter`). Had to write: `screws.wall.diameter` (all holes), since `distance(screws[0].wall, ...)` is `unknown-path`. Fix: document which patterned roles take `[i]`.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/switch_plate-1/project/out/switch_plate-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/switch_plate-1/project/out/switch_plate-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/switch_plate-1/project/out/switch_plate-along-z.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/switch_plate-1/project/out/switch_plate-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/switch_plate-1/project/out/switch_plate-right-section-yz.png` (section yz:0, through both screws and the toggle opening)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/switch_plate-1/project/out/switch_plate-front-section-xz-41.65mm.png` (section through the upper screw hole)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/switch_plate-1/project/out/switch_plate-front-section-xz.png` (section xz:0, through the toggle opening)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/switch_plate-1/project/out/compare/compare.png` (flat vs skirt)