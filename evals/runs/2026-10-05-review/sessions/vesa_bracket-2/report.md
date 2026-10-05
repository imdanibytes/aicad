# VESA bracket (session vesa_bracket-2): CNC, aluminium 6061

## Result

- **Builds:** yes. `aicad build parts/vesa_bracket.py` is ok and `aicad test` passes (1 part, 18 checks). There is no `deprecated` diagnostic.
- **Checks passing:** 18/18. 14 are on the bracket: `min_wall(0.8mm)`, hole edge distances (sides and foot, and the top row against the fillet), stock, fillet = ball-nose radius, notch depth, hole depth, countersink material, countersinks clear the fillet, weight between the screw rows, monitor clears the flange and fillet, screw penetration, screw load, fillet stress. 4 are on the assembly: `no_interference(monitor, bracket)` and three `gap()` checks (monitor on the leg, flange on the shelf, monitor top at least 5mm under the flange).
- **Warnings:** one, `load-on-brace` on `hung.bracket.shelf` (flange top face, `load="up"`). It is allowed narrowly with `self.allow("load-on-brace", on=self.shelf, reason=...)`. The bracket hangs from screws, so the shelf's load points out of the top face by design. The lint's text assumes an upside-down bracket and offers no fix for a genuinely hung part (see Friction). The `unused-port` info on `monitor.top` was fixed by a `gap()` check that uses it.
- **Edit->build cycles:** 6 on the main part, plus 1 failure on the option file.
  - Cycle 1 was a stub. It built and raised `load-on-brace` for `load="up"` on the top face. The lint's own text and `aicad help lints` showed this is the hung-from-fixings case, so I allowed it narrowly instead of stating a false `"down"`.
  - Cycles 2 to 6 were the full part and assembly, a check clean-up with an underside port, the monitor's load and doc numbers, and the VESA-standard docstring paragraph. None failed.
  - The option file (`options/rear_flange.py`) failed once: `feature-failed chamfer ... not a valid solid`, because the countersink of a screw at 64mm reached the flange tip's edge. I moved that row to 58mm.
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts, mounting-and-bracing. I also read `working-to-a-standard` by name, since VESA MIS-D is a published standard.
- **Matches the conventional design:** partially.
  - **Matches:** a one-piece machined L with a leg carrying the VESA pattern and a flange screwed up into the shelf. It has an 8mm fillet, countersunk wood screws 12mm into the 18mm ply, and edges broken.
  - **Departure, the guidance:** it has no brace or gusset. `brace-below` and `arm-length` are for shelf brackets that carry a shelf, and I found nothing in the skills on a bracket hung from the shelf. I justified the omission with the fillet-stress check (9MPa).
  - **Departure, the author:** it is a billet (80mm plate cut to 125 x 255mm, about 0.82kg finished). A cheaper conventional version would be a bent steel L or extruded angle. The user asked for machined aluminium, and 6061 should not be bent. I did not lighten the leg with pockets.

## Design

- **Bracket** (cnc, aluminium_6061, one piece): leg 8mm x 120mm wide x 249mm tall, with the 100 x 100mm VESA pattern as four 4.5mm holes. The flange is 8mm x 76mm deep, running forward over the monitor, joined by an 8mm fillet. Four 4.5mm holes are countersunk from below for 4 x 20 DIN 7997 wood screws, two rows at 24mm and 64mm from the leg's back face. It joins the shelf by those screws (`fixings`, hardware 4x20; `shelf` port, `load="up"`). It joins the monitor by four M4 x 16 cap screws and washers (`vesa`, hardware M4; `monitor` port, `load="down"`).
- **Shelf** (context part, plywood, process none): 300 x 700 x 18mm, placed with `.at()`, its underside on the flange top. It is not made.
- **Monitor** (context part, custom `monitor_panel` material, process none): a 541 x 323 x 60mm block of 4.00kg, hung 25mm below the shelf on the leg's front face. It is not made.
- **Options:**
  1. One-piece L with the flange over the monitor (chosen). The monitor's weight line, 35mm in front of the leg, falls between the two screw rows, so no screw is levered out. The monitor sits 33mm from the wall.
  2. One-piece L with the flange behind the leg (`options/rear_flange.py`, built and compared). `aicad compare parts/vesa_bracket.py --option "rear options/rear_flange.py"` gave:

     | | chosen | rear flange |
     |---|---|---|
     | Checks | 18/18 | 4/6 |
     | Bracket mass | 822.4g | 823.1g |
     | Size | 300 x 700 x 366mm | 300 x 700 x 366mm |
     | Parts | 3 | 3 |
     | Screw pull at 5x weight | 52N | 235N (hand calculation, not an `aicad` number; allowed 100N) |
     | Monitor from wall | 33mm | 101mm |

     The rear option fails "weight between the screw rows" and "screw load".
  3. Two bolted plates: rejected, not modelled. A bolted corner would carry the monitor's moment through an 8mm joint.
  4. Through-bolts instead of wood screws: rejected. A screw takes about 52N at 5x the weight against 300N assumed capacity.
- **Departures from skill convention:**
  - mounting-and-bracing: a hung part. The shelf does not rest on an arm; the screws hold the flange up, so `load="up"` points out of its face and is allowed. No brace.
  - machining-parts: the one inside corner is a floor fillet (16mm ball-nose, R8), not a vertical inside corner, because the notch is cut from the front.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's `Intake:` block marks every line given or assumed: purpose, 4kg, 100 x 100mm, 18mm ply, aluminium 6061, tools, the monitor block, fixings. It also has a bill of materials.
- `designing-an-object/options`: **holds**. The docstring lists four options and the choice. Options 1 and 2 are both modelled (`parts/vesa_bracket.py`, `options/rear_flange.py`) and the `aicad compare` numbers are cited.
- `designing-an-object/pieces`: **holds**. Three parts (VesaBracket, Shelf, Monitor) placed by the `Hung` assembly with `.at()`. Bracket: cnc and aluminium_6061 from `project.toml [project]`. Shelf: `process = "none"`, `material = "plywood"`. Monitor: `process = "none"`, `material = "monitor_panel"`.
- `designing-an-object/loads`: **holds**. `aicad inspect hung.bracket` shows `monitor` at `load -z (down)` along the leg face, and `shelf` at `load +z (up)`, allowed narrowly. The two hole-pattern ports (`vesa`, `fixings`) carry none; the loads sit on the face ports at the same interfaces. `monitor.back` is `load="up"`. There is no `load-unsupported` and no `load-unstated`. The review notes the shelf has no stated load: it is a context part, and its pull-down is the same pull-off already allowed on the bracket's port.
- `designing-an-object/skills-answered`: **holds**. This section answers all 34 items.
- `designing-an-object/checks-pass`: **holds**. The build is ok, 18/18 checks pass, `aicad test` passes, and the one warning is allowed on its port with a reason. `aicad review` marks this item "holds".
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The docstring's "Departures" section gives the departures and the reasons. Screw length is 20mm, the 8mm flange plus 12mm of ply, which is 6mm short of the 18mm shelf's top (check "screws go 12mm into the 18mm shelf"). No web is under 2mm: the nearest edge to a hole is 7.75mm. No unfilleted root: the one inside corner is the R8 fillet.
- `fitting-parts/from-mating-part`: **holds**. `Holes(clearance(M4))` measures 4.5mm (`hung.bracket.vesa_holes.wall.diameter`). The wood-screw holes are `clearance(WOOD)`, with `WOOD` a custom `Bolt` (d=4mm), and measure 4.5mm. No bare round numbers.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector or opening.
- `fitting-parts/reach`: **holds**. There is no `opening-too-small` (`aicad review`: holds).
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There are no heat-set inserts or bosses.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit.
- `fitting-parts/sliding-fit`: **holds** (applied to the monitor hanging under the flange). The clearance is the param `drop_gap` (25mm). `gap(self.monitor.top, self.bracket.underside, at_least=5mm)` measures 17mm. `no_interference(monitor, bracket)` passes. `gap(monitor.back, bracket.monitor)` and `gap(shelf.underside, bracket.shelf)` are 0 (touching).
- `machining-parts/stock`: **holds**. The docstring names 6061-T6 plate, 80mm thick, cut to 125 x 255mm. The check "the stock holds the part, 1mm or more a machined side" passes (part 76 x 120 x 249mm).
- `machining-parts/setups`: **holds**. Two setups are named in the docstring with clamped faces and datums.
  - Setup 1: plate flat on its back face, gripped by the 125mm sides, datum the back face (x=0), cut from the front (+x).
  - Setup 2: the part upside down on the flange top, gripped by the leg's faces, datum the top face, cut from the underside.
  - No undercuts. The 16mm ball-nose is named for the fillet.
- `machining-parts/inside-corners`: **holds**. The notch has no vertical inside corner: it is open on three sides. Its one inside corner is the R8 floor fillet. Check "the inside corner is a floor fillet of the 16mm ball-nose's radius, 1mm or more" passes. This departs from "1.3 times the cutter radius and a third of depth" (see Design and Friction).
- `machining-parts/pocket-depth`: **holds**. Check "the notch is no deeper than 4 times its narrowest width, 120mm" (68mm against 480mm) passes. Check "each hole is no deeper than 4 times its diameter" (8mm against 18mm) passes.
- `machining-parts/walls`: **holds**. `min_wall(0.8mm)` passes, with 8mm walls. The nearest hole-to-edge distance is 10.25mm, from `distance(hung.bracket.vesa_holes.wall, hung.bracket.profile.side[bottom])`.
- `machining-parts/holes`: **holds**. The M4 holes are ISO 273's 4.5mm and the wood-screw holes are 4.5mm for a 4mm screw. Neither is tapped, since the M4 thread is in the monitor. The thread is named in the docstring and on the `vesa` port (`hardware=M4`).
- `machining-parts/heads`: **holds**. The wood-screw heads are countersunk by `self.sink`, a 1.75mm Chamfer on each hole edge. `bbox(hung.bracket.sink)` is 48 x 68mm in plan (x 20 to 68mm, y -34 to 34mm), giving the 8mm head diameter. Check "wood-screw heads sink into the flange's underside, 3mm or more left" gives 6.25mm. The M4 cap-screw heads stand proud on the leg's back face and are not required flush.
- `machining-parts/tolerances`: **holds**. No fit is tighter than the shop default. The project `[fits]` is set to the machined values (`clearance = "0mm"`, `press = "-0.015mm"`, `close = "0.01mm"`), and the docstring says every size is at about +-0.1mm.
- `machining-parts/edges`: **holds**. 0.5mm chamfers on both outline faces (`edges_far`, `edges_near`) and the five long outside edges (`break_*`). 0.3mm on the VESA hole mouths, both faces. No tapped holes.
- `machining-parts/turned`: **not applicable**. The part is milled.
- `machining-parts/standard`: **holds**. It follows VESA FDMI MIS-D, 100 x 100mm (user-given, `VESA` constant with its source), M4 typical, placed square and centred. See `working-to-a-standard` in Friction.
- `mounting-and-bracing/load-stated`: **holds**. Both loaded face ports state their load in the part's own axes, as above. There is no `load-unsupported`; `load-on-brace` on `shelf` is allowed narrowly.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. The flange does not carry a shelf; it is hung from one. There is no `port-obstructed`. The `load-on-brace` is the allowed hung-from-fixings case.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no brace. The 8mm fillet carries 9MPa at 5x weight (check "fillet's bending stress ... under a third of 240MPa"). A gusset under the flange would stand where the monitor hangs.
- `mounting-and-bracing/arm-length`: **not applicable**. This is a hung flange, not a shelf bracket's arm. The monitor sets the flange (76mm of a 300mm shelf).
- `mounting-and-bracing/wall-fixing`: **not applicable**. Nothing is on a wall. The equivalent is the shelf: four screws, two rows, and the weight line (x=43mm) between the rows at 24 and 64mm (check "weight falls between the two screw rows").
- `mounting-and-bracing/shelf-fixing`: **holds** (read as the bracket fixed to the shelf). Four holes through the flange (`shelf_holes`, `fixings` port, 4x20 named). The check "screws go 12mm into the 18mm shelf" passes. `bbox(hung.bracket.shelf_holes[0])` gives a 4.5mm hole centred at x=24, y=-30mm.
- `mounting-and-bracing/hanging`: **not applicable**. This is not a cabinet or rack on a wall.
- `mounting-and-bracing/print-orientation`: **not applicable**. It is machined, with no `load-across-layers`.

## Measurements

- 100 x 100mm pattern: `aicad measure parts/vesa_bracket.py "bbox(hung.bracket.vesa_holes[0])" "bbox(hung.bracket.vesa_holes[3])" --root <project>`. The holes are centred at (y=-50, z=12.5)mm and (y=50, z=112.5)mm, so 100mm both ways, centred on y=0. The full bbox of the four holes is y +-52.25mm, z 10.25 to 114.75mm.
- Hole diameter: `hung.bracket.vesa_holes.wall.diameter = 4.5mm`. The count is 4.
- Monitor weight: `mass(hung.monitor) = 4000.92g`. The user said about 4kg.
- Shelf: `bbox(hung.shelf)` is size 300 x 700 x 18mm. The 18mm ply is given.
- Bracket: `bbox(hung.bracket)` is 76 x 120 x 249mm. `mass(hung.bracket) = 822.42g`.
- Monitor on the leg: `distance(hung.monitor.back, hung.bracket.monitor) = 0mm`. Flange on the shelf: `distance(hung.shelf.underside, hung.bracket.shelf) = 0mm`. Monitor clear of the flange: `distance(hung.monitor.top, hung.bracket.underside) = 17mm`.

## Friction

- Wanted: a hung-from-above port (a flange screwed to a shelf's underside) stated `load="up"` with no lint. Had to write: `load="up"` on the top face plus `allow("load-on-brace", ...)`. Fix: `load-on-brace` should treat "hangs from its fixings" as valid for a port with a hole-pattern fixing at the same interface, or the mounting skill should say how to state a ceiling or shelf-underside hang. The lint's fix text only covers upside-down brackets.
- Wanted: a gusset or brace guidance for a hung bracket. Had to write: a fillet and a stress check, with `brace-below` and `arm-length` marked not applicable. Fix: say in `mounting-and-bracing` whether a hung L needs a brace, and that the shelf-bracket items do not apply.
- Wanted: the inside-corner check for a floor fillet. Had to write: a check that the fillet equals the ball-nose's radius. Fix: `machining-parts/inside-corners` should cover floor fillets and a through-cut notch, since its "third of depth" rule gives about 40mm for a 120mm-deep cut.
- Wanted: VESA hole patterns in the catalog or in `working-to-a-standard`'s numbers (nothing found by `aicad catalog vesa`). Had to write: a named constant with the user's 100mm and an assumed M4. Fix: add VESA MIS-D, with its screw lengths and thread engagement, to the resources.
- Wanted: to see the bracket in the default `--views iso`. Had to write: `--part bracket` with `--views from-x-y+z`, because the monitor hides the bracket. Fix: a `--hide` option for context parts, or documentation of `--part`.
- Wanted: to place the context parts without wrong-looking `unused-port` or `load-unstated` messages. Had to write: `.at()` placement and a `gap()` for every port. Fix: none strictly, but an example of a context shelf or monitor on a hole-pattern port would help.
- Wanted: to remove stale renders from `out/`. Had to write: single-file `rm` commands. A glob after `cd` was refused by the safety check, which misresolved the path to `/Users/danibytes/workspace/aicad/project/out/*` (path not seen elsewhere).

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-2/project/out/hung-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-2/project/out/hung-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-2/project/out/hung-from-x-y+z.png` (the assembly from behind)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-2/project/out/hung-from+x-y+z-section-xz.png` (section through the flange, leg and monitor at y=0)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-2/project/out/hung.bracket-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-2/project/out/hung.bracket-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-2/project/out/hung.bracket-from-x-y+z.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-2/project/out/hung.bracket-from+x+y-z.png` (the underside, countersinks)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-2/project/out/hung.bracket-from+x-y+z-section-xz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-2/project/out/hung.bracket-from+x-y+z-section-xz-30mm.png` (through the screw holes)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-2/project/out/hung.bracket-from+x-y+z-section-xz-50mm.png` (through the VESA holes at y=50)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-2/project/out/hung.bracket-from+x-y+z-section-yz-4mm.png` (through the leg's four VESA holes)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-2/project/out/hung.bracket-from+x-y+z-section-xy-245mm.png` (through the four wood-screw holes in the flange)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-2/project/out/compare/compare.png` and `compare.md` (chosen design against the rear-flange option)