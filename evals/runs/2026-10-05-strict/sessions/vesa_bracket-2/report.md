# VESA bracket (session vesa_bracket-2): CNC machined, aluminium 6061

## Result

- **Builds:** yes. `aicad build parts/vesa_bracket.py` gives "ok — 16 checks passed" with no error and no `deprecated` diagnostic.
- **Checks passing:** 16/16.
  - Bracket: `min_wall(0.8mm)`, stock fit, step floor corner, step depth against the cutter, hole depth, countersink against head, VESA pitch and plate margins, screw length against the shelf (no break-through), M4 engagement, rear-screw pull against rating, plate bending stress.
  - Assembly: `no_interference` of bracket/monitor, bracket/shelf and monitor/shelf; `gap` of the monitor's top edge to the shelf (10 to 25mm); `gap` of the flange to the shelf (at most 0.01mm).
  - `aicad test` passes ("ok — 1 part passed"). `aicad test --strict` is covered under Warnings.
- **Warnings:** one, allowed.
  - `load-on-brace` on `hanging.bracket.shelf`. The bracket hangs from its four wood screws, so the shelf's pull on the flange is tension through the fixings, not a brace carrying a load. It is allowed on that one port with that reason: `self.allow("load-on-brace", on=self.shelf, reason=...)`.
  - `--strict` rebuilt the project 24 times and still warns `check-never-fails` on two checks, kept on purpose. Hole depth is 12mm in a 5.5mm hole (2.2 times) and 8mm in a 4.5mm hole (1.8 times), against the 4-times limit. Bending is about 7MPa at 4 times the weight, against the 120MPa limit (half of 6061-T6's 240MPa yield). Both margins come from the geometry: the 8mm plate and 12mm flange are sized by screw heads, machining and stiffness, not by strength. This is also written in the docstring.
  - I fixed the other six `check-never-fails` warnings from the first strict run: dropped three checks (shelf-edge distance, ISO 273 hole sizes, a thread-length minimum); made the step depth a real limit against `reach`, the cutter's flute length (75mm); gave the countersink its own param `sink_d` so the head-fit check can fail; added `screw_factor` (2.0) to the pull-out check.
- **Edit->build cycles:** 14.
  - Namespace clashes cost 3 builds: `duplicate-name` on `pilots` (a feature and a port), on `plate` (a param and a port), and on `vesa` (a monitor param against a port). The error text named the fix each time.
  - Joints cost 3 builds. `ambiguous-joint` said "turn 0 or 180" and `port-mismatch` said I could not turn the pattern 90deg. The fix was to remodel the shelf so its x is its depth and its pilot pattern matches the bracket's. `ambiguous-joint` then fired again on the square VESA pattern ("say which") and was fixed with `turn=0`.
  - `invalid-sketch` (rib polygon clockwise) cost 1 build.
  - The rest were chamfer-feature additions, strict-driven fixes and docstring figures.
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts, mounting-and-bracing.
- **Matches the conventional design:** partially.
  - Matches: a flange screwed up into the shelf with four wood screws, a hanging plate with four M4 clearance holes at 100 x 100mm, a radiused corner, broken edges, a billet with named setups.
  - Differs: I left out the gusset a shelf bracket normally has (the author's choice, with `compare` numbers and a stress check as the reason). Weight (910g) is higher than a sheet-steel commercial mount, because a machined L from billet is stocky.
  - Guidance gaps: aicad has no CNC lints, no stress model, no wood screw in the catalog, and the `load-on-brace` lint reads a hanger as an upside-down bracket (language). `mounting-and-bracing` is silent on objects hung from a shelf or ceiling (guidance).

## Design

**Pieces**
- `VesaBracket`: cnc, aluminium_6061. One L from one billet. A 120 x 80 x 12mm flange lies under the shelf, held by four 5 x 25mm countersunk wood screws in a 30 x 80mm pattern. An 8mm plate hangs from it, 245mm tall with a 3mm floor corner. The monitor's four M4 screws pass through the plate at 100 x 100mm, with the monitor on the front face.
- `Shelf`: plywood, process none, context. 300 x 600 x 18mm, with four 3.5mm x 14mm pilot holes. It joins the bracket by the hole patterns, `joint(shelf.pilots, bracket.fixings)`.
- `Monitor`: material `monitor`, process none, bought in. A 540 x 35 x 330mm block of 3.99kg with four VESA taps (tap drill M4.d - 0.7mm, 10mm deep), set up in `project.toml`. It joins the plate by `joint(bracket.monitor, monitor.vesa)`.
- `Hanging`, the main part, is the Assembly placing all three. It checks the clearances and interference.

**Options**
1. A plain L from one billet (chosen).
2. The same L with two 8mm gusset ribs, 60mm each way (`options/vesa_bracket_braced.py`, kept out of `parts/`).
3. Two flat plates bolted at a right angle (not modelled).

`aicad compare parts/vesa_bracket.py --option "braced options/vesa_bracket_braced.py"` gave:
- Both options have the same 80 x 120 x 245mm envelope and 16/16 checks.
- Bracket mass (`aicad measure "mass(hanging.bracket)"`): 909.8g plain, 987.4g braced (+77.6g, +8.5%).
- Braced has 3 extrusions against 1.
- Each rib is a web with deep square inside corners. The `inside-corners` rule would want about 20mm radii in an 8mm web.
- Plain bending stress at the plate root, under 4 times the weight, is about 7MPa, so the ribs buy stiffness nothing here needs.

Option 3 was rejected on judgement, not modelled: a bolted corner is a joint that can loosen under a monitor that hangs every day.

Load logic (`design_load` is 4kg x 9.81 x 4, about 157N):
- Weight sits `cog` = 60mm in front of the plate (assumed), so the rear screws see 124.8N each (`screw_pull`).
- Their rating is 20N/mm x 13mm of thread = 260N, with a further 2x in the check.
- Plate root bending is 7.4MPa.

**Departures from a skill's convention** (all also in the docstring)
- `mounting-and-bracing/brace-below`: no brace, for the reasons above.
- `arm-length`: the flange is the footprint set by the screw spacing, not 2/3 to 3/4 of the shelf's depth, because nothing rests on it.
- `wall-fixing` and `shelf-fixing`: the object hangs from a shelf, not a wall, so there is no "top screw within 15mm of the arm's top".
- `load-on-brace` is allowed once, as above.
- `machining-parts`: the L is cut as a step from the rear (the plate's rear face is the floor, the flange's underside the wall), not as a pocket. The vertical-corner rule does not arise, because the step runs out through the clamped margins and no vertical inside corner stays in the part.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's "Intake:" lists purpose, load, monitor, shelf, plain or fancy, process and material, and fixings, each marked given or assumed.
- `designing-an-object/options`: **holds**. Three options are listed with the choice and reason. The two plausible structures are both modelled, `aicad compare` was run, and its numbers are cited (909.8g against 987.4g, 1 against 3 extrusions, 16/16 checks for both).
- `designing-an-object/pieces`: **holds**. `inspect` shows bracket (cnc, aluminium_6061), shelf (none, plywood), monitor (none, monitor). The `Hanging` Assembly places them with `joint()`.
- `designing-an-object/loads`: **holds**. `bracket.shelf` has `load="up"`, `bracket.hang` has `load="down"`, and the pattern ports `fixings` and `monitor` carry hardware and no load. The face ports sit at the same interfaces as the patterns (flange top, plate front). There is no `load-unsupported` or `load-unstated` warning; the only warning is `load-on-brace` on `shelf`, allowed with a reason. The shelf and monitor are context or bought-in and state none.
- `designing-an-object/skills-answered`: **holds**. Every item of the four skills is answered below.
- `designing-an-object/checks-pass`: **holds**. `aicad build` gives "ok — 16 checks passed", `aicad test` passes, and the one warning is allowed narrowly on one port with a reason. `--strict` is covered under Warnings.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The departures are listed under Design and in the docstring.
- `fitting-parts/from-mating-part`: **holds**. Bracket holes use `clearance(M4)` = 4.5mm and `clearance(WOOD_5)` = 5.5mm. The monitor's tap drill is `M4.d - 0.7*mm`. The shelf pilot is `0.7 * WOOD_5.d` = 3.5mm. Measured: `hanging.bracket.vesa_holes.wall.diameter = 4.5mm` and `hanging.bracket.mount.wall.diameter = 5.5mm`.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector or opening.
- `fitting-parts/reach`: **not applicable**. There is no plug, and no `opening-too-small` warning.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no heat-set insert or self-tapping boss.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in. The screws pass through clearance holes, and the monitor is bolted flush.
- `machining-parts/stock`: **holds**. The docstring names the stock: a 6061 billet 85 x 135 x 250mm. The `stock` check requires depth + 1mm <= 85, width + 10mm <= 135 (5mm a side), and drop + 1mm <= 250. The part measures 80 x 120 x 245mm.
- `machining-parts/setups`: **holds**. The docstring names two setups, each with clamped faces, datum, features, and why no feature is cut through a clamped face. Setup 1: front face on parallels, side margins gripped, the step, foot trim and VESA holes cut from the rear; datum is the front face. Setup 2: stands on the foot, side faces gripped, the countersunk screw holes and top edge break cut from the top; datum is the foot. There is no undercut.
- `machining-parts/inside-corners`: **holds**. Check "the step's floor corner is the bull-nose cutter's 3mm radius or more, and a third of the plate or more (stress relief, typical)". It is the part's only inside corner, a floor corner of the 25mm bull-nose cutter (`corner=3mm`). The step runs out through the clamped margins, so no vertical inside corner stays in the part (see Design).
- `machining-parts/pocket-depth`: **holds**. Check "the step is no deeper than the cutter's flute and 4 times its diameter": 72mm against min(75, 100). Check "the screw holes are at most 4 times their diameter deep": 12mm in 5.5mm and 8mm in 4.5mm.
- `machining-parts/walls`: **holds**. `min_wall(0.8*mm)` is in `checks()` and passes. The thinnest section is the 8mm plate.
- `machining-parts/holes`: **holds**. Standard ISO 273 medium sizes, 4.5mm and 5.5mm, from `clearance()` with `[fits] clearance = "0mm"`. There are no tapped holes in the part. The monitor's M4 threads are named on `monitor.vesa` and `bracket.monitor` (`hardware=M4`) and in the docstring.
- `machining-parts/heads`: **holds**. The wood-screw heads are countersunk: `Chamfer(sink_d = 2.4mm)` on each hole. `bbox(hanging.bracket.sink)` is 40.3 x 90.3 x 2.4mm, so the cones are 10.3mm across over the 10mm head, and the flange keeps 9.6mm under them. Check "the countersinks take the 10mm screw head, with 3mm or more of flange left under it (typical)". The M4 cap heads sit proud behind the plate, with no flush need.
- `machining-parts/tolerances`: **holds**. No size is tighter than the shop's default; the clearance holes take the screws loosely. `project.toml` sets `[fits]` press and close to the machined values, unused.
- `machining-parts/edges`: **holds**. Every outside edge has a 0.5mm chamfer: both end outlines (`break_start`, `break_end`) and the five edges along y. Measured: `bbox(hanging.bracket.break_end_shelf)` is 0.5 x 119.5 x 0.5mm. The VESA mouths have 0.3mm chamfers on both faces (`bbox(hanging.bracket.break_holes_front)` shows 0.3mm). The flange's underside screw mouths (`break_mount_under`) also have 0.3mm; the countersinks are the top rims. There are no tapped holes. I did not render a close-up of every chamfer; the evidence is the features and their bboxes.
- `machining-parts/turned`: **not applicable**. Milled, not turned.
- `machining-parts/standard`: **holds**. The VESA MIS-D 100 pattern takes only its 100mm pitch and M4 screw from the standard. The check "the VESA holes are 100mm apart, given, and inside the plate" holds, and the pitch measures 100.0mm.
- `mounting-and-bracing/load-stated`: **holds**. Ports: `shelf` `load +z (up)`, `hang` `load -z (down)`, pattern ports without a load. There is no `load-unsupported` warning. The `load-on-brace` warning on the hanging face is allowed by `self.allow("load-on-brace", on=self.shelf, reason=...)`. The assembly does not restate the load on a forwarding port, because the part is mounted the same way up as modelled.
- `mounting-and-bracing/arm-under-shelf`: **not applicable** as written. The flange does not carry the shelf: the shelf carries the bracket and it hangs. Related lints: no `port-obstructed`, and `load-on-brace` allowed once.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no brace. The reasons and the compare numbers are under Design.
- `mounting-and-bracing/arm-length`: **not applicable**. It is not a shelf bracket; the 80mm flange under a 300mm shelf is a footprint.
- `mounting-and-bracing/wall-fixing`: **holds in substance, adapted**. There are four fixings in the flange against the "two or more" rule, named in the docstring's bill of materials as 5 x 25mm countersunk wood screws. The check "the wood screws stop 3mm or more short of the shelf's top" and the pull-out check cover them. There is no wall, so the top-screw rule does not apply.
- `mounting-and-bracing/shelf-fixing`: **holds**. The four screw holes pass up through the flange, `bracket.mount` through `profile.side["shelf"]`, into the pilot holes in the shelf.
- `mounting-and-bracing/hanging`: **not applicable**. There is no cabinet or rack; the load is a 4kg monitor on a plate.
- `mounting-and-bracing/print-orientation`: **not applicable**. It is machined, not printed.

## Measurements

- VESA 100 x 100mm (given), at the bracket: `aicad measure parts/vesa_bracket.py "bbox(hanging.bracket.vesa_holes)"` gives 104.5 x 104.5mm. Minus the measured 4.5mm hole diameter, the pitch is 100.0mm both ways. `"hanging.bracket.vesa_holes.wall.diameter"` = 4.5mm. There is no direct centre-to-centre measure, so I used the bbox less one diameter.
- VESA 100 x 100mm, at the monitor: `"bbox(hanging.monitor.taps)"` gives 103.3 x 103.3mm. Minus the 3.3mm tap, the pitch is 100.0mm.
- VESA pattern height: centre 180mm below the shelf underside (`hanging.bracket.vesa_holes.wall.center` z = -180mm).
- Shelf 18mm plywood (given): `"bbox(hanging.shelf.board)"` gives size (300, 600, 18)mm.
- Monitor about 4kg (given): `"mass(hanging.monitor)"` = 3991.46g.
- Hangs under the shelf: `"distance(hanging.bracket.shelf, hanging.shelf.underside)"` = 0mm, and `"distance(hanging.monitor.crown, hanging.shelf.underside)"` = 15mm.
- Bracket envelope: `"bbox(hanging.bracket)"` gives 80 x 120 x 245mm, and `"mass(hanging.bracket)"` = 909.79g.
- Screw holes: `"hanging.bracket.mount.wall.diameter"` = 5.5mm. The countersink measures 40.3 x 90.3mm on four holes, which is 10.3mm each.

## Friction

- Wanted: a wood screw, a VESA pattern or an M6 from `aicad catalog`. Had to write: a custom `Bolt(name="WOOD_5", ..., clearances=...)` with typical head sizes, and the VESA pitch as a number. Fix: catalog wood screws (countersunk 4 to 6mm) and a `vesa(100)` pattern helper.
- Wanted: to state a hanging load (the shelf pulls the bracket up out of its face, tension through screws) without a warning. Had to write: a narrow `allow("load-on-brace", on=self.shelf, reason=...)`. Fix: `mounting-and-bracing` should say how to port an object hung from a shelf or ceiling; the lint message only offers "model it upside down". The fix could also be a `hung=True` flag on a port.
- Wanted: to rotate a hole pattern at a joint (the shelf's 30 x 80mm pattern against the bracket's). Had to write: remodel the shelf with x as its depth so the patterns have the same orientation. Fix: let `joint()` turn a rectangular pattern by 90deg, or say in `help frames` that two hole patterns join only if their own u and v match.
- Wanted: to leave the joint turn open for a square pattern. Had to write: an explicit `turn=0*deg`, because `ambiguous-joint` fires on any symmetric pattern. Fix: accept any turn for a pattern symmetric under it, or default to the lowest.
- Wanted: a `measure` of the centre-to-centre distance between holes in a pattern (`vesa_holes.count` is refused for a feature). Had to write: `bbox(holes)` minus one diameter. Fix: `holes[i].center`, or `distance(a[0], a[3])`.
- Wanted: to name a part param `plate` and a port `plate`, or a param `vesa` and a port `vesa`. Had to write: renames in 3 cycles (`plate`, `vesa`, `pilots`; `sink` and `sink_d` also collided and I caught it before building). Fix: say in the skills that ports, params and features share one namespace.
- Wanted: to set the CNC rules as checks without hand-computing the step depth, load and stress. Had to write: my own formulas for pull-out, bending stress and cutter reach inside `check()`. Fix: a small helper such as `stress.bending(...)`, and CNC lints for step depth and corner radius (the skill itself says "No CNC lints yet").
- Wanted: `machining-parts/inside-corners` to cover an L-step cut from the rear. The item and its "Decide first" table speak of pockets and slots, not a stepped profile open at both ends. Had to write: a floor-corner reading, by judgement. Fix: add a stepped or L-profile row to the "Decide first" table, with its corner rule.
- Wanted: the same note for rib webs (what a rib in a machined bracket costs). Had to write: my own justification that ribs make deep square corners. Fix: put a machined gusset rule in `machining-parts`.
- Wanted: `aicad compare` to show the part that differs. Had to write: the cited numbers from `measure`, since the render hides the ribs behind the monitor. Fix: let `compare` take `--part` or a section.
- Wanted: `--strict` to perturb float params (a design factor or a rating) and context-part params. Had to write: those as plain floats and lengths that it lists under "not perturbed", with the one `check-never-fails` warning on a physical margin explained in the docstring. Fix: a `Param(float, perturb=True)`.
- Wanted: a cnc stock family such as `Stock(...)`. Had to write: three stock Length params and one check. Fix: a catalog of billet sizes with the `stock` check built in.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/vesa_bracket-2/project/out/hanging-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/vesa_bracket-2/project/out/hanging-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/vesa_bracket-2/project/out/hanging.bracket-from+x-y+z.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/vesa_bracket-2/project/out/hanging.bracket-from-x+y+z.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/vesa_bracket-2/project/out/hanging-front-section-xz-40mm.png`: through the rear wood-screw column, y = +40mm.
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/vesa_bracket-2/project/out/hanging-front-section-xz-50mm.png`: through the VESA holes' column.
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/vesa_bracket-2/project/out/hanging-right-section-yz-m15mm.png`: through the front wood-screw row.
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/vesa_bracket-2/project/out/hanging-right-section-yz-15mm.png`: through the rear wood-screw row.
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/vesa_bracket-2/project/out/compare/compare.png`
