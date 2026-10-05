# Switch plate (session switch_plate-2): FDM, PETG

## Result

- **Builds:** yes. `aicad build parts/switch_plate.py` returns "ok — 8 checks passed" with an empty diagnostics list, so no errors and no `deprecated`. `aicad test` on the project returns "ok — 2 parts passed".
- **Checks passing:** 8/8 on the main part (the option B file also passes 8/8). The checks are:
  - `min_wall`;
  - the hole spacing equals the yoke's 3.281in, computed from the measured hole-face-to-slot distance;
  - 2mm or more of plate under the screw seat;
  - `gap(screw_holes.wall, opening.side)` at least 8mm;
  - `gap(screw_holes.wall, body.side)` at least 12mm;
  - slot corners rounded at least 1mm;
  - the head fits its countersink with at least 0.2mm a side;
  - the plate is at least 3.5mm thick.
- **Warnings:** none on the chosen design. Option B (`parts/switch_plate_counterbore.py`) has `potential-overhang` x2 on its counterbore's flat 7.5mm roof. It is allowed on `self.seat` alone, with the span in the reason.
- **Edit->build cycles:** 4.
  - Cycle 1 built clean first time.
  - Cycle 2 replaced a trivial "param equals constant" check with `gap()` checks. It was clean.
  - Cycle 3 refactored the seat into `make_seats()` and added option B.
  - Cycle 4 fixed the one failure, `import-error: No module named 'switch_plate'` in the option file. I found the fix by grepping the `enclosure` example, which uses `from parts.pcb import ...`.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, fitting-parts.
- **Matches the conventional design:** yes. It is a 2.75 x 4.5in flat single-gang toggle plate with a rounded toggle slot, two #6-32 clearance holes on the 3.281in yoke spacing with 45deg countersunk seats, and a flat back. Two things differ from a retail plate. It is a flat 4mm slab, not a moulded 2.5mm skin with a rim. It has no back relief for the yoke ears, because I assumed a flush yoke.

## Design

**Pieces:** one `SwitchPlate` Part, FDM, PETG, white (a filament colour, not modelled).
- It is carried by two bought-in #6-32 screws into the switch yoke (hole-pattern port `fixings`, `hardware=#6-32`).
- Its back rests on the wall (face port `wall`, `load="-z"`).

**Orientation:** the front face is on the bed at z=0, with the back (wall side) up at z=4mm. The bed face is the smoothest and the one the room sees. It prints with no support. The back stays plain, so it sits flat on the wall.

**Options:**
- **A (chosen):** a flat plate with a 45deg countersink at each screw.
- **B:** the same plate with flat-bottomed counterbores. It is kept in `parts/switch_plate_counterbore.py`.
- **C:** a plate with a moulded rim. Rejected, because the rim would hold the plate off the wall and the user wants it flat against it.
- **Compare, A vs B:** `aicad compare parts/switch_plate.py --option "counterbore parts/switch_plate_counterbore.py"` gives:

  | Option | Size | Mass | Checks | Lints |
  |---|---|---|---|---|
  | A | 69.85 x 114.3 x 4mm | 38.9949g | 8/8 | none |
  | B | 69.85 x 114.3 x 4mm | 38.9292g | 8/8 | allowed x2 |

  Mass does not separate them. A needs no allowance. B's counterbore ledge is a flat 7.5mm bridge, and it is also a sharp inside corner right at the hole.
- **Cracking when tightened:** the ways the design avoids it are in the docstring.
  - There is 2.4mm of plate under each seat (4mm less a 1.6mm cone).
  - The seat is a cone, not a ledge.
  - The holes are clearance holes of 4.3mm.
  - The slot's corners are r1.5 and the plate's are r3.
  - The holes are 13.3mm from the plate end and 27.6mm from the slot.
  - The material is PETG.

**Departures from a skill's convention:**
- The `designing-for-fdm` bed-chamfer item says to chamfer the bed face's edges. I did, at 0.5mm on the outside edge and the slot edge. The screw holes' mouths take a larger 1.6mm countersink instead, because that is the seat.
- The plate's strength depends on bending and compression, not layer orientation. I stated that in the docstring, not as a print-on-its-side decision.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's "Intake:" block records purpose, load, plain or fancy, size, screws, fitting and process or material, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring names A, B and C, picks A, and says why. It cites the `aicad compare` numbers above. Both A and B are modelled.
- `designing-an-object/pieces`: **holds**. There is one Part with `process = "fdm"` and `material = "petg"`, so no Assembly is needed. The screws are bought in and listed in the docstring's bill of materials.
- `designing-an-object/loads`: **holds**.
  - `aicad inspect` shows `port wall -> body.end load -z` on the back face the wall pushes into.
  - `fixings` is a hole-pattern port with `hardware=` and no `load=`. The wall port sits at the same interface, where the holes exit.
  - The build has no load-unsupported, load-across-layers or load-on-brace warning.
- `designing-an-object/skills-answered`: **holds**. Every item of the three skills is answered in this section.
- `designing-an-object/checks-pass`: **holds**. 8/8 pass, there are no warnings, and `aicad test` passes.
- `designing-an-object/measured`: **holds**. The sizes are in Measurements. The user gave no explicit numbers, so these are the assumed standard sizes.
- `designing-an-object/explained`: **holds**. Design lists the departures, and the docstring does too.
- `designing-for-fdm/orientation`: **holds**. The docstring "Orientation:" paragraph says the front face is on the bed and why. `print_direction` is the default +z, and the part is modelled that way up.
- `designing-for-fdm/layers`: **not applicable**. A flat cover plate does not bend, hook, clamp or flex. Its only load is compression onto the wall, and there is no load-across-layers warning.
- `designing-for-fdm/bed-face`: **holds**. The bed face is a 69.85 x 114.3mm flat. The only features in it are the slot and two countersink mouths, and nothing reaches below z=0 (`bbox` min z = 0mm). See `out/switch_plate-bottom.png`.
- `designing-for-fdm/overhangs`: **holds**. There is no `potential-overhang` warning and no `allow()` in the chosen part. The countersink is a 45deg cone: `seat.faces.area` 41.94mm² per cone gives a cone height of about 1.6mm over a 1.6mm radial run.
- `designing-for-fdm/round-tops`: **holds**. The holes are 4.3mm (`aicad measure ... screw_holes.wall.diameter` gives 4.3mm), under the 5mm limit. The slot is a rounded rectangle cut through a flat plate, not a round top. The 7.5mm countersink mouth is a 45deg cone.
- `designing-for-fdm/bridges`: **not applicable**. Option A has no flat roof. Option B's roof is allowed narrowly, with its 7.5mm span in the reason.
- `designing-for-fdm/walls`: **holds**. `min_wall()` passes, and there is no `thin-wall` warning. The plate is 4mm, with 2.4mm under each seat. Check "2mm or more of plate under each screw's seat" passes.
- `designing-for-fdm/hollow`: **not applicable**. The plate is a single slab with no hollow or pocket over a base.
- `designing-for-fdm/corners`: **holds**. The slot's inside corners are r1.5mm (`slot_corner`, with a check), and the plate's outer corners are r3mm. Nothing else has an inside corner on the load path.
- `designing-for-fdm/flex`: **not applicable**. There is no snap, clip or flexing feature.
- `designing-for-fdm/bed-chamfer`: **holds**. Line `self.edge = Chamfer(self.bevel, edges_of=self.body.start)` with `bevel` 0.5mm. `aicad measure ... "switch_plate.edge.faces.count"` gives 16 faces, which are the outer edge and the slot's edge.
- `designing-for-fdm/standard`: **not applicable**. No published standard document is in the permitted sources. The US plate and yoke sizes are named constants (`PLATE_W`, `PLATE_H`, `YOKE_SCREWS`, `TOGGLE_W`, `TOGGLE_H`), each marked typical or assumed in the docstring.
- `fitting-parts/from-mating-part`: **holds**. The line `Holes(clearance(self.screw), ...)` uses a custom `SCREW_6_32 = Bolt(...)` with `clearances` normal=4.0mm, which gives a 4.3mm hole. The countersink mouth is the head diameter plus the `seat_gap` param, 7.5mm.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector or plug.
- `fitting-parts/reach`: **holds**. There is no `opening-too-small` warning, and there are no plugs.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no heat-set insert and no self-tapping boss. The screws go into the switch yoke's threads.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in. The plate sits on the wall, and the screws pass through clearance holes.

## Measurements

The user gave no numeric sizes ("ordinary" single US toggle switch, the two screws from the old plate). So these measure the assumed conventional sizes, all marked assumed in the docstring.

- Overall size 2.75 x 4.5in x 4mm: `aicad measure parts/switch_plate.py "bbox(switch_plate)"` gives size (69.85mm, 114.3mm, 4mm). That is 2.75in x 4.5in x 4mm.
- Screw-hole spacing 3.281in (83.34mm): `aicad measure parts/switch_plate.py "distance(switch_plate.screw_holes.wall, switch_plate.opening.side)"` gives 27.5807mm. The slot's half-height is 11.938mm and the hole's radius is 2.15mm. So the spacing is 2 x (27.5807 + 11.938 + 2.15) = 83.337mm. `aicad build` reports `spacing=83.3374mm`, and the hole centres are at y = ±41.669mm.
- Edge distance: `... "distance(switch_plate.screw_holes.wall, switch_plate.body.side)"` gives 13.3313mm (at least 12mm).
- Slot: `... "switch_plate.opening.side.area"` gives 231.017mm². The build reports `slot_w=10.414mm` and `slot_h=23.876mm` (0.41 x 0.94in).
- Screw hole: `... "switch_plate.screw_holes.wall.diameter"` gives 4.3mm, and `... "switch_plate.screw_holes.wall.count"` gives 2.
- Mass: `... "mass(switch_plate)"` gives 38.9949g.

## Friction

- Wanted: a catalog entry for the US standard switch-plate screw (#6-32), or a plate size. `aicad catalog switch` and `aicad catalog "wall plate"` returned nothing, and only M2.5 to M5 exist. Had to write: a custom `Bolt(name="#6-32", d=0.138*inch, ..., clearances=...)`, with the head size and clearance values from my own knowledge. Fix: add imperial screws (#4 to #10) to the catalog, or say in `fitting-parts` that "a US house means imperial screws, so write a custom Bolt".
- Wanted: to know whether `clearance()` of a custom Bolt adds the `[fits]` 0.3mm on top of the `clearances["normal"]` I gave. Had to write: a measure after the build. It does add it, so 4.0 became 4.3. Fix: state in the `Bolt` or `fitting-parts` docs that `clearances=` values are the ISO figure and the project allowance is added on top.
- Wanted: `min_wall()` to say something useful for a thin slab. Had to write: nothing; I accepted it. It passes with "thinnest wall is 29.718mm" for a 4mm plate, so the heuristic seems to measure something else here. I could not tell what from the output. Fix: name the pair of faces it measured, or report 4mm.
- Wanted: to know how to import a sibling part file for an option (a subclass in a second file). Had to write: `from parts.switch_plate import SwitchPlate`, found only after an `import-error` and a grep of the `enclosure` example. Fix: put a line in `designing-an-object` step 2, "option files import with `from parts.x import X`".
- Wanted: to measure one of two hole instances, or the hole pitch directly (`screw_holes.wall[0].center`). Had to write: a `distance(holes.wall, opening.side)` and the arithmetic. Fix: allow indexing a Holes pattern's faces in measure, or have `.at()` or `.pitch` report the pattern's centres.
- Wanted: `Chamfer(edges_between=(self.body.start, self.screw_holes.wall))`, a countersink, which `designing-for-fdm` mentions only in the hollow section. Had to write: it worked on the first try. Fix: a countersink line in the fitting-parts table, "a screw head that must sit flush: `Chamfer(d, edges_between=(face, holes.wall))`".
- Wanted: a `--section` plane for a hole not at x or y = 0, and a zoomed view of the seat. Had to write: `--section xz:41.67`, but the 800x600 render is too small to read the 1.6mm cone. Fix: a `--zoom` or `--highlight` crop option, or a `--part`/feature crop.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/switch_plate-2/project/out/switch_plate-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/switch_plate-2/project/out/switch_plate-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/switch_plate-2/project/out/switch_plate-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/switch_plate-2/project/out/switch_plate-bottom.png` (the bed face, with the two countersink rings)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/switch_plate-2/project/out/switch_plate-iso-section-yz.png` (through both holes and the slot)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/switch_plate-2/project/out/switch_plate-iso-section-xz-41.67mm.png` (through the upper screw hole)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/switch_plate-2/project/out/compare/compare.png`