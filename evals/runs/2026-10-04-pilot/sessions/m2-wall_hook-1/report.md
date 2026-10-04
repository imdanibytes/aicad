# Wall hook (session m2-wall_hook-1): FDM, PETG

## Result

- **Builds:** yes. `aicad build parts/wall_hook.py` gives "ok", no error and no `deprecated` diagnostic. `aicad test <project>` gives "ok — 1 part passed".
- **Checks passing:** 9/9. The checks are:
  - `min_wall()`
  - the loop gap is at least 25mm
  - the lip stands at least 10mm above the seat
  - the lower screw's head clears the root fillet
  - the lower screw is within 15mm of the seat
  - the countersink reaches the head's width and leaves at least 2mm of plate
  - the upper screw is at least 3 screw diameters from the plate's top
  - the screws are at least 25mm apart
  - the arm is at least 5mm thick everywhere, including the lip's foot
- **Warnings:** none. There were no lints and no `allow()`.
- **Edit->build cycles:** 4.
  1. First build: the `tip_thick()` check raised `TypeError: unsupported operand type(s) for ** or pow(): 'Quantity' and 'int'`. I read the error.
  2. Fix: do the square root on floats (`self.sweep / mm`).
  3. Refactor: the outline moved into an `outline()` method so a second file can override it, and `options/wall_hook_straight.py` was added. It built clean.
  4. The docstring was updated with the `compare` numbers. It built clean.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, fitting-parts, mounting-and-bracing
- **Matches the conventional design:** yes. It has a back plate with two countersunk screw holes, and a curved arm with a lip, printed on its side. The curved arm is a quarter-circle underside, thick at the root and thinner at the lip. aicad had no countersink feature, so the countersink is a 45deg `Chamfer` on each hole's rim.

## Design

**Pieces.** There is one Part, `WallHook` (fdm, PETG), so it has no joints. The project declares fdm and PETG, and the class repeats them.
- Plate: 5 x 70 x 20mm, with two M4 clearance holes through its thickness, each countersunk to an 8mm head.
- Arm: the seat is flat, 15mm above the plate's foot, with a 4mm root fillet and a 3mm fillet at the lip.
- Underside: a 24mm-radius quarter circle sweeping up to the lip.
- Lip: 6mm thick, standing 14mm above the seat.
- Ports: `seat` (`load="down"`), `back` (`load="up"`), and `fixings` (a hole pattern with `hardware=M4`, no load).
- Bed face: a 0.5mm chamfer round the face on the bed (the `end` face, at y=-10).

**Options.**
1. A J hook with a curved arm and lip, printed on its side. I chose this one.
2. The same J with a straight arm and a square elbow, in `options/wall_hook_straight.py`. I modelled it as a subclass overriding `outline()`, outside `parts/`.
   - `aicad compare parts/wall_hook.py --option "straight options/wall_hook_straight.py"` gives both 38 x 20 x 70mm, both 9/9 checks and no lints.
   - Mass is 20.225g for the curve against 23.363g for the straight arm, so the curve is 13% lighter.
   - The arm is 15mm thick at the root in both. The curved one thins to 6.9mm at the lip's foot.
   - The only difference `compare` reports is mass. I chose the curve for that and because the user described the conventional hook that way.
3. A straight peg printed standing on its plate. It is not modelled: its root would be loaded across the layers.

**Print orientation.**
- It lies on its side, with y as the build direction (`[fdm] print_direction = [0,1,0]`), so the arm's bend lies in the layers' plane.
- Each screw hole is 4.8mm across, under the 5mm round-top limit. Its countersink cone is 45deg, and the build raised no overhang warning.

**Assumed, not given.** Everything except the process and material, and the "two countersunk screw holes" in the conventional-design line, is marked assumed in the docstring:
- 3kg load
- 25mm loop
- 0.4mm nozzle
- 4mm countersunk wood screws, in studs or with wall plugs

**Departures from a skill's convention** (both in the docstring):
- mounting-and-bracing has no brace below the arm and no 2/3-to-3/4 arm rule. Those are a shelf bracket's, and the thick root does the bracing.
- The "top screw within 15mm of the arm's top" rule is read for the screw nearest the arm. That screw is 9mm above the seat, as low as the head and the fillet allow. The second screw is high on the plate for lever against the pull that tips the plate off the wall.

## Check items

- `designing-an-object/intake`: **holds**. The docstring records purpose, load, plain or fancy, process and material, fixings, loop size and where it goes, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists three options with the choice and why. The two plausible structures were both modelled, and the why cites `aicad compare` (20.225g against 23.363g, same size, 9/9 checks each).
- `designing-an-object/pieces`: **holds**. One Part with process fdm and material petg; `aicad inspect` shows "process fdm (own) material petg". It is a one-piece object, so there is no Assembly.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows `seat` with load -z (down), `back` with load +z (up), and `fixings` with hardware M4 and no load. The `back` port is the face port at the screws' interface. The build has no `load-unsupported` warning.
- `designing-an-object/skills-answered`: **holds**. Every item of the four listed skills is answered here.
- `designing-an-object/checks-pass`: **holds**. The build is ok, 9/9 checks pass, there are no warnings, and `aicad test` passes.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The Design section and the docstring state both departures.
- `designing-for-fdm/orientation`: **holds**. The docstring says the profile face lies on the bed because the 3kg pull bends the arm in the bed's plane. `project.toml` sets `print_direction = [0, 1, 0]`, and the part is modelled as it hangs.
- `designing-for-fdm/layers`: **holds**. The J's bend lies in the x-z plane, which is the layers' plane. The loads run along z, and the build has no `load-across-layers` warning.
- `designing-for-fdm/bed-face`: **holds**. The bed face (`body.end`, y=-10) is the whole 696mm² profile. `aicad render parts/wall_hook.py --views along-y` shows it flat, with nothing reaching below it (`out/wall_hook-along-y.png`). The measure `wall_hook.body.end.center` = (13.09, -10, 20.18) confirms it is the minimum-y face.
- `designing-for-fdm/overhangs`: **holds**. There is no `potential-overhang` warning and no `allow()`. The countersink cone is 45deg.
- `designing-for-fdm/round-tops`: **holds**. The screw holes are 4.8mm (`measure wall_hook.screws.wall.diameter` = 4.8mm), under the 5mm limit. The countersinks widen the hole at its mouth, and the lint does not flag them.
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof.
- `designing-for-fdm/walls`: **holds**. `min_wall()` passes and there is no `thin-wall` warning. The thinnest parts are the 5mm plate and the 6mm lip.
- `designing-for-fdm/hollow`: **not applicable**. The part has no pocket or hollow.
- `designing-for-fdm/corners`: **holds**. The root fillet is `corner` = 4mm and the lip's seat fillet is `lip_corner` = 3mm, both on the load path and both over 1mm (`outline()`, the `.fillet(self.corner)` and `.fillet(self.lip_corner)` lines).
- `designing-for-fdm/flex`: **not applicable**. There is no flexing feature. The hook is rigid.
- `designing-for-fdm/bed-chamfer`: **holds**. `Chamfer(0.5mm, edges_of=self.body.end)` is the `flare` feature. `measure wall_hook.flare.faces.area` = 160.9mm², so the chamfer is applied round the bed face's outline.
- `designing-for-fdm/standard`: **not applicable**. No published standard applies.
- `fitting-parts/from-mating-part`: **holds**. The holes are `Holes(clearance(self.screw))` from the catalog M4, and the countersink is sized from the screw's head width: `sink_size()` = (head 8mm + 0.4 - 4.8)/2 = 1.8mm. The `countersink reaches the head's width...` check passes.
- `fitting-parts/plug-envelope`: **not applicable**. The hook has no connector.
- `fitting-parts/reach`: **holds**. There is no `opening-too-small` warning, and the hook has no plugs.
- `fitting-parts/bearing-seat`: **not applicable**. The hook has no bearing.
- `fitting-parts/insert-boss`: **not applicable**. The hook has no insert.
- `fitting-parts/press-stated`: **not applicable**. The hook has no press fit.
- `fitting-parts/sliding-fit`: **not applicable**. The hook has no sliding or drop-in part.
- `mounting-and-bracing/load-stated`: **holds**. `seat` has `load="down"` on the flat seat face, and `back` has `load="up"` on the plate's back. There is no `load-unsupported`, `load-on-brace` or `port-obstructed` warning.
- `mounting-and-bracing/arm-under-shelf`: **holds**. The seat is the arm's flat top face, 390mm² (`measure wall_hook.body.side[seat].area`). It is the loaded port and nothing stands on it. The section render `out/wall_hook-front-section-xz.png` shows it.
- `mounting-and-bracing/brace-below`: **not applicable**. The hook is a solid J with no separate brace or gusset. The thick root (15mm at the plate) does the bracing.
- `mounting-and-bracing/arm-length`: **not applicable**. This is a hook, not a shelf bracket. The arm is as long as the 25mm loop needs (`seat_len` 27mm).
- `mounting-and-bracing/wall-fixing`: **holds** for the screw nearest the arm, which is the departure stated above. The hook has two screws in the plate, at z=24 and z=58 (`measure bbox(wall_hook.screws[0])` centre z=24; the pair's centre is z=41, from `wall_hook.screws.wall` at (1.6, 0, 41)). The lower one is 9mm above the seat (check "within 15mm of the seat") and its head clears the 4mm fillet (check "lower screw's head clears the root's fillet"). The screws go into a stud, or into plasterboard with the named 15kg-rated plugs (bill of materials).
- `mounting-and-bracing/shelf-fixing`: **not applicable**. The hook has no shelf.
- `mounting-and-bracing/hanging`: **not applicable**. The hook is not a hung cabinet or rack.
- `mounting-and-bracing/print-orientation`: **holds**. The hook is printed on its side, with its load along the layers and no `load-across-layers` warning. The docstring says so.

## Measurements

The user's sizes were: PETG, FDM, and a back plate with two countersunk screw holes.
- The loop gap is my assumed 25mm:
  - `aicad measure parts/wall_hook.py "distance(wall_hook.body.side[front], wall_hook.body.side[tip_inside])"` = 27mm. That is at least 25mm, as the check asserts.
- Overall size:
  - `aicad measure parts/wall_hook.py "bbox(wall_hook)"` = size (38, 20, 70)mm.
- Mass:
  - `aicad measure parts/wall_hook.py "mass(wall_hook)"` = 20.225g.
- Screw holes:
  - `aicad measure parts/wall_hook.py "wall_hook.screws.wall.diameter"` = 4.8mm. Two holes: `bbox(wall_hook.screws[0])` = x 0 to 3.2mm, centred on z=24. The countersinks add 1.8mm on each side of the hole's rim, to 8.4mm across.
- Lip height:
  - Lip top is z=29 against seat z=15, so the lip stands 14mm above the seat. This comes from the `tip_rise` check, not a direct measure. `distance(seat, tip_top)` = 14.7mm is the nearest-point distance to the filleted top.

## Friction

- Wanted: a square root of a length in a `check()`. Had to write: `math.sqrt` on floats (`self.sweep / mm`, then `* mm`), after `Quantity ** 2` raised TypeError on the first build. Fix: support `**` and `sqrt` on `Quantity`, or say in the README that arithmetic past `*` and `/` needs floats.
- Wanted: to measure each hole of a `Holes` feature (`wall_hook.screws[0].wall.center`). Had to write: `bbox(wall_hook.screws[0])` for one hole, and `wall_hook.screws.wall` (both holes together) for the rest. Fix: `screws[i].wall` should resolve, or the README should say only `bbox(screws[i])` works. The `unknown-path` error's hint lists `screws.wall`, not `screws[i]`.
- Wanted: to place screw holes by height above the foot. Had to write: a mid-face offset computed by hand, `(arm + corner + height)/2`. The front face starts at the root's fillet, so its centroid is not at (arm+height)/2, as the example's hook assumes. Fix: a `Holes(at=...)` that takes a datum or a point, or an example that notes the fillet shifts the centroid.
- Wanted: a countersink on a `Holes`. Had to write: `Chamfer(size, edges_between=(front, screws.wall))`. It worked and produced no lint. Fix: a one-line "countersink" idiom in the features table, with a size formula from the screw head.
- Wanted: a catalog countersunk screw. `aicad catalog countersunk` returns "no catalog item matches". Had to write: the head width as a param (`head` = 8mm) on the part. Fix: a catalog entry for a countersunk or wood screw (the skill already says the catalog lacks one), or a `Bolt` head style.
- Wanted: a clear rule for a hook's screws against mounting-and-bracing/wall-fixing, "the top one within 15mm of the arm's top". That rule reads as a shelf bracket's (leg below the arm), and a hook's plate rises well above the arm. Had to write: a stated reading and a departure. Fix: the item should say which screw it constrains when the plate extends above the arm.
- Wanted: `compare` to show what differs between two profiles. It reported only mass, since the part, params and joints were identical. Fix: add the size, the bbox and the feature list of each, or a section view.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-pilot/sessions/m2-wall_hook-1/project/out/wall_hook-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-pilot/sessions/m2-wall_hook-1/project/out/wall_hook-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-pilot/sessions/m2-wall_hook-1/project/out/wall_hook-front-section-xz.png` (section through both countersunk holes, y=0)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-pilot/sessions/m2-wall_hook-1/project/out/wall_hook-along-y.png` (as the nozzle sees it, the bed face)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-pilot/sessions/m2-wall_hook-1/project/out/compare/compare.png` (curved against straight arm)

Project files: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-pilot/sessions/m2-wall_hook-1/project/` holds `project.toml`, `.gitignore` (`out/` and `.aicad/`), `parts/wall_hook.py`, and `options/wall_hook_straight.py` (the straight-arm option, kept out of `parts/`).