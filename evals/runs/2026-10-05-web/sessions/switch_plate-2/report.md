# Switch plate (session switch_plate-2): fdm, PETG

## Result

- **Builds:** yes. `aicad build parts/switch_plate.py` is ok with no error and no diagnostic, and `aicad test` on the project passes (1 part).
- **Checks passing:** 12/12. The checks are:
  - `min_wall()`;
  - the plate is no deeper than 5/32in, so the old 1/2in screws still reach;
  - at least 8mm of the screw is below the plate;
  - the seat takes the oval head;
  - the hole clears the thread by 0.2mm or more;
  - the head cannot pass through the hole;
  - at least 2mm of full-diameter hole wall under each seat;
  - at least 2mm of plastic between a seat's rim and the toggle opening;
  - at least 2mm of plastic between a seat's rim and the plate's end;
  - the opening is NEMA-sized, 0.401 x 0.925in up to 1mm more;
  - the opening's corners are rounded 1mm or more;
  - the screw spacing is 2-3/8in.
- **Warnings:** none in the final build. Along the way, `load-across-layers` fired on a back port loaded "up" and on ports on the countersink cones loaded "down". Neither was allowed or hidden. I moved the stated load to the front face (see Design, loads, and Friction).
- **Edit->build cycles:** 7.
  1. First build: `load-across-layers` on the back port, load "up" (the wall holding the plate up). I read the lint text and the `aicad help lints` entry.
  2. I moved the load to the countersink cone faces, load "down". The lint still fired, so I suspected my chamfer on the hole's back edge.
  3. I moved the bed chamfer to before the hole cuts. It still fired, so the chamfer was not the cause.
  4. I probed a flat front-face port, load "down", in a scratch file. It was silent, so I put the port on the front face (the face the holes pass through, as the loads item says). The lint cleared and `mounting-and-bracing` dropped out of the build's skills.
  5. I added the 11 checks and the option file. The option, kept in `parts/`, failed its land check, so I moved it to `options/`, which `aicad test` does not build.
  6. I fixed the docstring numbers from `aicad compare`.
  7. I fixed a docstring claim about the hole chamfer that I could not support.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, fitting-parts.
- **Matches the conventional design:** partially. The author could have done more and the guidance fell short:
  - The plate's overall size, screw spacing, toggle opening, 4mm depth and countersunk seat all come from public pages, and the oval-head 6-32 screw is modelled.
  - ANSI/NEMA WD 6 is paywalled, so I could not read the standard or its drawing. The plate's corner radius (4mm) and the opening's corner radius (1mm) are my assumptions.
  - A moulded commercial plate has a thin skin with ribs behind. This is a plain 4mm solid plate. The cause is the author's choice, to print flat and strong.

## Design

**The piece.** One Part, `SwitchPlate`: fdm, PETG, in `parts/switch_plate.py`. The plate is 69.85 x 114.3 x 4mm with 4mm corner radii. It has a 13/32 x 15/16in toggle opening with 1mm corner radii, and two screw holes on the centre line, 60.325mm (2-3/8in) apart. Each hole is 4.01mm, the 0.154in close fit for a 6-32 plus the project's 0.1mm printer allowance, and has an 82deg countersink 7.0mm across for the oval head. It is joined to the switch by the old plate's two 6-32 x 1/2in screws into the switch strap. The screws, the switch and the box are not modelled; the bill of materials is in the docstring.

**Options.**
1. A flat 4mm plate with countersunk seats (chosen).
2. The same plate with counterbored seats, modelled in `options/switch_plate_cbore.py` and compared. `aicad compare parts/switch_plate.py --option "counterbored options/switch_plate_cbore.py"` gives:
   - both 69.85 x 114.3 x 4mm;
   - 38.92g against 38.82g;
   - no lints in either;
   - counterbored 11/12 checks.
   
   The counterbore fails the "2mm of full-diameter wall under the head" check. It leaves 1.7mm against the countersink's 2.28mm, and it bears the head on a flat shoulder with a sharp inside corner, where a printed plate cracks.
3. A thin 2mm ribbed plate like a moulded one. I rejected it in the docstring: it does not sit flat, and the thin skin round the holes cracks first.

**Why it should not crack.**
- A 2.28mm land under each cone.
- A cone seat, not a shoulder.
- 0.25mm of slack a side round the thread, so it does not bind.
- 14.75mm of plastic between a seat and the opening.
- 1mm fillets in the opening's corners.
- PETG.
- The clamp load runs through the layers in compression.

**Sits flat.** The back is a flat face, about 7529mm², that lies on the bed and on the wall. Only its outline and the opening's back edge carry the 0.4mm elephant's-foot chamfer.

**Loads.** The screw heads press the plate down onto the wall. I state this on a "front" port, `load="down"`, on the face the holes pass through. The wall's reaction is the same force, up. The hole pattern is the "fixings" port (`hardware=6-32`, no load). `mounting-and-bracing` is not listed, since nothing hangs from the plate.

**Departures from a skill's convention.**
- `designing-for-fdm` asks for the bed chamfer on the bed face's edges. The two screw holes' back edges have none, because the 0.25mm of slack a side takes the flare and the lint stayed quiet. I did not test whether a chamfer there would raise a warning.
- Standard: I cannot take every dimension from WD 6.

## Check items

- `designing-an-object/intake`: **holds**. The docstring lists purpose, load, plain or fancy, and constraints. Each is marked given or assumed, and each size carries its source page.
- `designing-an-object/options`: **holds**. The docstring lists three options and the chosen one. The two plausible ones are modelled, and the "why" cites `aicad compare` (`out/compare/compare.md`) and its numbers.
- `designing-an-object/pieces`: **holds**. One Part, fdm and PETG from `project.toml`; the screws are in the bill of materials.
- `designing-an-object/loads`: **holds**. Port "front" has `load="down"` on a face that bears (the front face, where the screw heads press), and there is no `load-unsupported`, `load-on-brace` or `load-across-layers` warning. The hole-pattern port "fixings" has no `load=`; the load is on the face port at the same interface.
- `designing-an-object/skills-answered`: **holds**. This section answers every item of the three skills.
- `designing-an-object/checks-pass`: **holds**. `aicad build` says "ok — 12 checks passed" with no warning, and `aicad test` passes.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Departures are in Design and the docstring.
- `designing-for-fdm/orientation`: **holds**. The docstring says the back lies on the bed because it is the large flat face that lies on the wall and the countersinks open upward. It is modelled that way, with `[fdm] print_direction = [0,0,1]`.
- `designing-for-fdm/layers`: **holds**. Nothing bends, hooks, clamps or flexes. The clamp load runs through the layers in compression, and the build has no `load-across-layers` warning.
- `designing-for-fdm/bed-face`: **holds**. `aicad measure parts/switch_plate.py "switch_plate.body.start.area"` gives 7528.79mm², which is the face before the chamfer is applied. `out/switch_plate-bottom.png` shows a clean flat back, and `bbox` gives z from 0mm.
- `designing-for-fdm/overhangs`: **holds**. There is no `potential-overhang` warning. The cones open upward, and the model has no allow().
- `designing-for-fdm/round-tops`: **not applicable**. The holes' axes are along the print direction, so they are not round tops in an upright wall.
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof.
- `designing-for-fdm/walls`: **holds**. `min_wall()` passes, there is no `thin-wall` warning, the plate is uniform 4mm, and the check "2mm or more of full-diameter hole wall under each seat" passes at 2.28mm.
- `designing-for-fdm/hollow`: **not applicable**. There is no hollow.
- `designing-for-fdm/corners`: **holds**. The opening's corners are filleted 1mm (check "the opening's corners are rounded 1mm or more"), and the outline's corners are 4mm. The load path has no other inside corner.
- `designing-for-fdm/flex`: **not applicable**. There is no flexing feature.
- `designing-for-fdm/bed-chamfer`: **holds**, with the departure above: `Chamfer(0.4mm, edges_of=self.body.start)` on the outline and the opening's back edge, 0.4mm, inside the 0.4 to 0.5 range. The two screw holes' back edges are left square, which the docstring says.
- `designing-for-fdm/standard`: **does not hold** in full. The opening, the 2-3/8in screw spacing, the plate size and the screw size come from public pages and are named constants with their source. I could not read ANSI/NEMA WD 6, so the plate's corner radius and the opening's corner radius are assumed (marked in the docstring). The screw's head diameter and height are assumed (see Friction).
- `fitting-parts/from-mating-part`: **holds**. `Holes(clearance(SCREW_6_32, "close"))`; the measured hole is 4.0116mm. The toggle opening is not a catalog part: it is sized from named constants of the NEMA opening (0.401 x 0.925in) and a maker's 13/32 x 15/16in. The check "the opening is the switch's NEMA WD 6 size" tests it.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector.
- `fitting-parts/reach`: **holds**. There is no `opening-too-small` warning.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no insert or boss.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in; the plate is clamped by its screws, and the switch is not modelled.

## Measurements

- Plate size 2.75 x 4.5in (69.85 x 114.3mm), depth 4mm:
  `aicad measure parts/switch_plate.py "bbox(switch_plate)"` gives `size (69.85mm, 114.3mm, 4mm)`, min z 0.
- Screw spacing 2-3/8in (60.325mm):
  `"bbox(switch_plate.screws)"` gives size y 64.3366mm, which is 60.325mm plus one hole diameter of 4.0116mm. The centres are at y = ±30.1625mm, from `"bbox(switch_plate.seat_0)"` and `"bbox(switch_plate.seat_1)"`.
- Hole diameter: `"switch_plate.screws.wall.diameter"` gives 4.0116mm (0.154in plus the 0.1mm allowance).
- Countersink: `"bbox(switch_plate.seat_0)"` gives size 7.0048 x 7.0048 x 1.72164mm, and the land is therefore 2.278mm.
- Toggle opening 13/32 x 15/16in: `"bbox(switch_plate.opening)"` gives size 10.3187 x 23.8125mm, which is 13/32in = 10.319mm and 15/16in = 23.8125mm.
- Web between seat and opening: `"distance(switch_plate.opening.side, switch_plate.seat_0.side)"` gives 14.7538mm.
- Mass: `"mass(switch_plate)"` gives 38.92g.
- The user gave no sizes beyond "ordinary US single switch, two old screws". All sizes are marked assumed, with the source pages beside the constants.

## Friction

- Wanted: a load on the plate that matches its physics (the wall holds it up, or the screw heads press it down onto the wall) with no warning. Had to write: the port on the front face with `load="down"`. A back port loaded "up" and ports on the countersink cone faces loaded "down" both raised `load-across-layers` ("pulls the layers apart"). For the cone faces I never found what the lint reads; a flat front face over a solid column is silent. Fix: say in `designing-an-object/resources/decisions.md` which face to state a clamp load on for a thin plate printed flat, and whether a curved face (a cone) is read by the lint.
- Wanted: a 6-32 (imperial) screw from `aicad catalog`. Had to write: a custom `Bolt(name="6-32", d=0.138*inch, ..., clearances={...})`. `aicad catalog 6-32` and `#6` find nothing. Fix: the catalog could carry the common US sizes (#4, #6, #8, 1/4in) or the help could point to a US plate-screw example.
- Wanted: a countersink at the oval head's 82deg angle. Had to write: a tapered cut (`Extrude(circle, depth, taper=41*deg, cut=True)`). The README's countersink recipe, `Chamfer` on the hole's rim, is 90deg only. Fix: a one-line note in `fitting-parts/resources/decisions.md` that a tapered cut gives other angles.
- Wanted: `aicad measure` of the countersink's diameter. Had to write: `bbox(switch_plate.seat_0)`, because the cone face has no `diameter` (not cylindrical). Fix: a diameter for a cone at its rim.
- Wanted: the standard's own drawing. I searched for ANSI/NEMA WD 6 and found only a catalogue entry (paywalled); the opening (0.401 x 0.925in) and the 4.490in height came from archtoolbox.com. Not found: the plate's corner radius, the tolerances in the standard, the oval head's height and diameter (ASME B18.6.3 tables). I took head_d 0.262in from the flat-head screw size and head_h of 2.3mm as assumed. Fix: none in aicad; `working-to-a-standard` could say to mark a paywalled standard's missing numbers as assumed, as I did.
- Sources disagreed: one search summary gave 3.281in as the "device mount" spread, while three pages (kyleswitchplates.com twice, wallplate.store) give 2-3/8in for the device mount and 3-9/32in for the box mount. I used 2-3/8in.
- `aicad test` builds every file in `parts/`, so the counterbored option, which fails a check, lives in `options/`. Compare works from there. Fix: the docs could say a failing option goes outside `parts/` (the skill says only "cannot build").
- `bbox(switch_plate.opening)` reports min z = 0.4mm, because the bed chamfer is applied after the cut. The size is right but the z range is misleading.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/switch_plate-2/project/out/switch_plate-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/switch_plate-2/project/out/switch_plate-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/switch_plate-2/project/out/switch_plate-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/switch_plate-2/project/out/switch_plate-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/switch_plate-2/project/out/switch_plate-iso-section-yz.png` (through both screw holes)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/switch_plate-2/project/out/switch_plate-iso-section-xz.png` (through the toggle opening)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/switch_plate-2/project/out/compare/compare.png`, with `compare.md` beside it (the countersunk against the counterbored option)