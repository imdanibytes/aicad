# VESA bracket under a shelf (session vesa_bracket-2): CNC milling, 6061 aluminium

## Result

- **Builds:** yes. `aicad build parts/vesa_bracket.py` is ok, with no error and no `deprecated` diagnostic. `aicad test` passes all 4 parts.
- **Checks passing:** 19/19 on the assembly: 7 assembly checks plus the bracket's 12. They cover `min_wall`, fits-the-stock, pocket depth, hole depth, ISO 273 drills, hole edge distances, screw penetration, screw pull-out, head clearance, bend stress and plate lean. The assembly checks are two `no_interference`, three `gap`, and two sizing checks.
- **Warnings:** one, `load-on-brace` on `vesa_bracket.bracket.shelf`. It is allowed narrowly with `self.allow("load-on-brace", on=shelf, reason=...)` (`parts/bracket.py:136`). The bracket hangs from its wood screws in tension, so the shelf's force on the flange's top face points away from the face (+z). That is the lint's trigger for an upside-down bracket, but the part is the right way up. The reason is in the code and in "Friction".
- **Edit->build cycles:** about 10. Four of them failed, and the diagnostic text gave each fix:
  - `bad-joint`: a param named `vesa` clashed with a port of the same name. I renamed the param to `vesa_pitch`.
  - `ambiguous-joint`: the square VESA pattern joins at four turns. I added `turn=0*deg`.
  - `invalid-sketch`: the gusset polygon's points ran clockwise. I reordered them.
  - `unassigned-feature`: an inline `Datum` inside a loop. I assigned it with `self.add`.
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts, mounting-and-bracing. I also read `working-to-a-standard` by name, because VESA MIS-D is a published standard.
- **Matches the conventional design:** partially to yes. It is a one-piece milled L with these features:
  - a flange screwed up into the shelf's underside with 4 wood screws;
  - a hanging plate with 4 M4 clearance holes on the VESA 100 x 100 pattern;
  - a bend radius, and every edge broken.
  - What is short of fully conventional is the waste: a 7.1kg block for an 0.8kg part. A user who wants a lighter or cheaper part would pick a bent sheet part or a T-shaped lightened plate instead. I did not model those two.

## Design

The pieces, one line each:
- **Bracket**: CNC, aluminium_6061, milled from 3in plate. It is one piece with an 8mm flange and an 8mm plate (120 x 76.2 x 245mm, 808.8g).
  - It joins the shelf through 4 x 5 x 20 pan-head wood screws up into the plywood (flange holes 5.5mm).
  - It joins the monitor through 4 x M4 x 16 cap screws through its 4.5mm VESA holes into the monitor's threads.
- **Shelf** (context): process none, plywood, 600 x 300 x 18mm. The flange's top face sits flat under its underside, joined by `joint(bracket.shelf, shelf.underside)`.
- **Monitor** (context): process none, material `monitor`. This is a custom material with density 0.374g/cm3, so the 540 x 60 x 330mm block weighs 3998.7g. It joins the bracket by the hole pattern: `joint(bracket.monitor_screws, monitor.vesa, turn=0deg)`.

**Why the plate is 245mm tall.** The VESA centre is 185mm below the shelf. A 24-inch screen is about 330mm tall (assumed), so half of it is 165mm, plus a 20mm clearance under the shelf. The measured gap from the monitor's top to the shelf is 20mm.

**Options considered.**
1. A one-piece milled L with a 4mm bend radius. This is the one I chose.
2. The same L with two 8mm gussets, modelled in `options/vesa_bracket_gusseted.py`. `aicad compare parts/bracket.py options/vesa_bracket_gusseted.py` shows 808.8g against 843.2g (+34.4g, +4%). The size is identical and each has 12 of 12 checks. The bend's peak stress is already 9N/mm2 against 240N/mm2 yield without gussets, so they add mass and milling for no gain. The sheet is at `out/compare/compare.png`.
3. A bent sheet part. I did not model it: 6061-T6 cracks on a tight bend, and the user said machined.
4. A plate with no flange. I did not model it: it cannot be fixed to the shelf.

**Departures from skill conventions.**
- `mounting-and-bracing` is written for a shelf bracket (arm under a shelf, brace, wall leg). This is a hanger under a shelf, so the arm, brace, wall-fixing and hanging items do not apply.
- `machining-parts` asks for one or two setups, and this part has two. There is no rule for a block milled down to a plate, so the waste is the cost of the one-piece L.
- No counterbores or countersinks. The heads stand proud in open space, and a countersink would need a third setup.
- The `load-on-brace` allow described under Warnings.

**Docstring contents.**
- `parts/vesa_bracket.py` holds the intake (each item marked given or assumed), the bill of materials, the options and the load path.
- `parts/bracket.py` holds the stock, the two setups with their clamped faces and datums, and the corner, hole and edge rules.

**Intake assumptions.**
- The monitor's centre of mass is 50mm in front of the plate.
- The design load is 3 x 4kg.
- The shelf front is 40mm in front of the monitor.
- The shelf is itself fixed to the wall (not designed here).

## Check items

designing-an-object:
- `designing-an-object/intake`: **holds**. The `parts/vesa_bracket.py` docstring "Intake" gives purpose, load, monitor, shelf, process, plain or fancy, and fixings, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists four options and the choice. Options 1 and 2 are both modelled, and the why cites `aicad compare` (808.8g vs 843.2g, 12/12 checks each, same size).
- `designing-an-object/pieces`: **holds**. There is one Part per piece: bracket (cnc, aluminium_6061, declared on the class), shelf (none, plywood) and monitor (none, monitor). `HungMonitor` is an Assembly that places them.
- `designing-an-object/loads`: **holds**.
  - `bracket.shelf` has `load="up"` and `bracket.monitor_face` has `load="down"`. The monitor's `back` has `load="up"`. The VESA pattern ports carry no `load=`.
  - The `monitor_screws` joint is covered by the face port `monitor_face` at the same interface.
  - There is no `load-unsupported` or `load-unstated` warning.
  - `aicad inspect parts/vesa_bracket.py` lists the loads.
- `designing-an-object/skills-answered`: **holds**. Every item of the four listed skills is answered below.
- `designing-an-object/checks-pass`: **holds**. The build is ok, 19/19 checks pass, and the one warning is allowed narrowly on its port with a reason.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The docstring's "Departures" section and the Design section above cover this.

fitting-parts:
- `fitting-parts/from-mating-part`: **holds**.
  - The VESA holes are `Holes(clearance(self.monitor_bolt))`, which gives 4.5mm: `bracket.vesa_holes.wall.diameter = 4.5mm`.
  - The screw holes use `clearance(self.wood_bolt)`, a custom `WOOD_SCREW` Bolt, which gives 5.5mm: `bracket.screw_holes.wall.diameter = 5.5mm`.
  - The monitor's tapped holes use M4.d minus the 0.7mm pitch.
  - Check: "clearance holes are ISO 273 medium drills".
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector or opening.
- `fitting-parts/reach`: **holds**. There is no `opening-too-small` warning, and the build has no plug.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no heat-set insert and no boss.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in. The monitor and the shelf are held flat by screws. They are covered by `gap(bracket.monitor_face, monitor.back, at_most=0.01mm)`, `gap(bracket.shelf, shelf.underside, at_most=0.01mm)` and `no_interference(bracket, monitor)`, all passing.

machining-parts:
- `machining-parts/stock`: **holds**. The `bracket.py` docstring names 6061 cast tooling plate, 3in (76.2mm) thick, sawn to 125 x 275mm. The flange depth is the stock's own thickness. Check "fits its stock: 125 x 275mm of 3in plate...".
- `machining-parts/setups`: **holds**. There are two setups in the docstring, each with its clamped faces and datum.
  - Setup 1: spindle along y, from the back. The plate lies on its front face (the datum), gripped by the 30mm margin above the flange. It cuts the pocket behind the plate and under the flange, the profile, and the VESA holes.
  - Setup 2: spindle along z. The part stands on its bottom edge, gripped by soft jaws between the VESA hole rows. It cuts the flange top face and the 4 screw holes.
  - Nothing is cut through a clamped face, and nothing is undercut.
- `machining-parts/inside-corners`: **holds**. The pocket is open at both x ends and the bottom, so it has no vertical inside corner. The one inside corner is the bend's floor corner, left by a bull-nose end mill with a 4mm corner radius (`corner=4mm`). Check "the bend's inside radius is the end mill's 4mm corner radius, a floor corner as the cutter leaves it". See "Friction" for the rule against depth.
- `machining-parts/pocket-depth`: **holds**. The checks are "pocket behind the plate and under the flange: no deeper than 4 times its narrowest width" (68.2mm deep against 120mm wide) and "drilled holes no deeper than 4 times their diameter" (8mm through 4.5mm and 5.5mm holes).
- `machining-parts/walls`: **holds**. `min_wall(0.8*mm)` reports "thinnest wall is 8mm".
- `machining-parts/holes`: **holds**. The holes are ISO 273 medium drills, M4 4.5mm and M5 5.5mm, from `clearance()` with `[fits] clearance = "0mm"`. This part has no tapped hole. The monitor's M4 thread is named on `monitor.vesa` (`hardware=M4`) and in the docstring.
- `machining-parts/heads`: **not applicable**. No head must sit flush: the M4 cap heads (7mm) stand in the open space behind the plate, and the pan heads (10mm) stand on the flange's underside. The docstring says why there are no counterbores or countersinks.
- `machining-parts/tolerances`: **holds**. Nothing is tighter than the shop default of about +-0.1mm. The 100mm VESA pitch is a pattern, not a fit, and there is no bearing, dowel or locating face. `[fits] press` and `close` are the machined values and unused. This is stated in the docstring.
- `machining-parts/edges`: **holds**. The code applies a 0.5mm chamfer to both end profiles (`break_start`, `break_end`) and the five convex long edges (`break_shelf_tip` and the other four). It applies a 0.3mm chamfer to the four hole mouths (`mouth_front`, `mouth_back`, `mouth_top`, `mouth_under`). There is no tapped hole.
- `machining-parts/turned`: **not applicable**. The part is milled, not turned.
- `machining-parts/standard`: **holds**.
  - It follows VESA FDMI MIS-D 100 x 100 with M4, named as `VESA_PITCH = 100*mm` with its source on the line, and measured in Measurements.
  - The monitor side is `aicad measure "hung_monitor.monitor.holes[0].center"` = (-50, -5.38, -235) in the bracket's frame, in line with the bracket's holes.
  - The pattern's own spec is not in the catalog.

mounting-and-bracing:
- `mounting-and-bracing/load-stated`: **holds**. `shelf` is `load="up"`, as the shelf holds the bracket up through its screws. `monitor_face` is `load="down"`, with the monitor hanging along the face. There is no `load-unsupported` warning. The one `load-on-brace` is allowed on its port with the reason (see Warnings). The bracket is modelled upright, so no forwarding port is needed.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. Nothing is carried on an arm's top face. The flange is pressed up against the shelf's underside and the monitor hangs from it. See "Friction" for the one lint that does fire here.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no brace or gusset in the chosen design. Option 2's gussets sit below the flange but were not chosen.
- `mounting-and-bracing/arm-length`: **not applicable**. This is a hanger, not a shelf bracket with an arm. The flange (76.2mm) lies wholly under the shelf's 300mm depth, with the flange-to-shelf-edge check at 20mm or more.
- `mounting-and-bracing/wall-fixing`: **not applicable**. It is not wall-mounted, and it has no wall leg. For the equivalent, the flange has 4 wood screws in a 2 x 2 pattern at x = +-40mm, with the front pair at y = 24mm and the back pair at y = 62mm. The front screws' pull-out under 3 x 4kg is 132N each, against a half-capacity limit of 150N (25N/mm x 12mm of thread in plywood, typical). Check "the front screws' pull-out under 3 x 4kg is 132N each...".
- `mounting-and-bracing/shelf-fixing`: **holds**. It is the same item in the opposite sense: the shelf is fixed to the flange by 4 screw holes through it, `bracket.screw_holes` with `hardware=WOOD_SCREW`. The 5 x 20 screws go 12mm into the 18mm shelf and leave 6mm whole. Check "a 5 x 20 screw is 12mm into the plywood and leaves 6mm unpierced".
- `mounting-and-bracing/hanging`: **not applicable**. It is not a wall-hung cabinet or rack, and it uses no cleat.
- `mounting-and-bracing/print-orientation`: **not applicable**. The part is milled, not printed.

## Measurements

The user's sizes and what I derived from them:
- **VESA 100 x 100, bracket side.** `aicad measure parts/vesa_bracket.py "hung_monitor.bracket.vesa_holes[0].center" "...vesa_holes[1].center" "...vesa_holes[2].center" "...vesa_holes[3].center"` gives (-50, 4, -235), (-50, 4, -135), (50, 4, -235) and (50, 4, -135) mm. That is a 100 x 100mm square, centred at z = -185mm.
- **VESA hole diameter.** `... "hung_monitor.bracket.vesa_holes.wall.diameter"` = 4.5mm (M4 clearance).
- **Monitor side.** `... "hung_monitor.monitor.holes[0].center" "hung_monitor.monitor.holes[3].center"` gives (-50, -5.38, -235) and (50, -5.38, -135), in line with the bracket's holes in x and z.
- **Weight about 4kg.** `... "mass(hung_monitor.monitor)"` = 3998.68g.
- **Shelf 18mm plywood.** `... "bbox(hung_monitor.shelf)"` gives a size of (600, 300, 18)mm.
- **Wood screw holes.** `... "hung_monitor.bracket.screw_holes.wall.diameter"` = 5.5mm. `... "hung_monitor.bracket.screw_holes[0].center"` = (-40, 24, -4), and `[3]` = (40, 62, -4).
- **Clearance under the shelf.** `... "distance(hung_monitor.monitor.top, hung_monitor.shelf.underside)"` = 20mm.
- **Bracket size and mass.** `... "bbox(hung_monitor.bracket)"` gives (120, 76.2, 245)mm. `... "mass(hung_monitor.bracket)"` = 808.836g.
- **Compare numbers.** `aicad compare parts/bracket.py options/vesa_bracket_gusseted.py` gives 808.836g against 843.247g.

## Friction

- Wanted: to state the load of a part that hangs from screws in tension (a ceiling or under-shelf mount). Had to write: `load="up"` on the flange's top face, plus a narrow `allow("load-on-brace", ...)` with a reason. Fix: a hanger convention in `mounting-and-bracing` (a "hung from a screws-in-tension face" load that does not trip `load-on-brace`), or a `hardware=` pattern port that can carry its own `load=`.
- Wanted: to joint two square hole patterns (the bracket's and the monitor's VESA). Had to write: `turn=0*deg` after an `ambiguous-joint` error. Fix: the README's joint section or `aicad help frames` could say a square or symmetric pattern needs an explicit turn.
- Wanted: a port named `vesa` next to a param `vesa`. Had to write: the monitor's param `vesa_pitch`. Fix: the `duplicate-name` message could say up front to rename the param; it appeared late (`bad-joint`), as a joint error.
- Wanted: a Sketch polygon from points. Had to write: the points counterclockwise after an `invalid-sketch` error. Fix: the README's polygon row could say points must be counterclockwise.
- Wanted: to build the gusset's datum inline in a loop. Had to write: `self.add(f"gusset_plane_{i}", Datum.frame(...))`. Fix: the error message was clear; the README's loop idiom mentions `self.levels` but not `self.add` for a `Datum`.
- Wanted: a check that uses a part's mass (monitor = 4kg). Had to write: a measure only (`mass(monitor)` = 3998.68g), with the monitor's density tuned in `project.toml`. Fix: a `mass()` usable inside `check()`.
- Wanted: the VESA standard. Had to write: constants in the code, with a source comment. Fix: `aicad catalog vesa` gave "no catalog item matches". A VESA MIS-D row (100 x 100, M4, hole depth, screw length) in `working-to-a-standard`'s `numbers.md` would help. That skill is also not listed by the build even though VESA is a standard.
- Wanted: the `machining-parts` inside-corner rule applied to a through pocket. Had to write: an argument that the pocket has no vertical inside corner, since the rule "at least a third of the cavity's depth" would ask 20mm or more for a 68mm-deep pocket. Fix: the skill could say what to do when the pocket is open at its ends, or when the corner is a floor corner.
- Wanted: setups and clamped faces checked. Had to write: docstring text only. Fix: no CNC lints exist yet (`machining-parts` says so). A check that a feature is not on a clamped face would help.
- Wanted: to measure a hole pitch directly. Had to write: four `.center` measures and read the pitch off them. Fix: `distance(hole[0], hole[1])` measured between faces, not centres.
- Wanted: `mounting-and-bracing` for a hanger. Had to write: six of its eight items marked not applicable. Fix: a hanger or ceiling-mount section in that skill.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/vesa_bracket-2/project/out/hung_monitor-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/vesa_bracket-2/project/out/hung_monitor-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/vesa_bracket-2/project/out/hung_monitor-right-section-yz-50mm.png` (through the VESA holes: bracket plate and monitor)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/vesa_bracket-2/project/out/hung_monitor-right-section-yz-40mm.png` (through the wood screw holes and the flange-shelf joint)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/vesa_bracket-2/project/out/vesa_bracket-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/vesa_bracket-2/project/out/vesa_bracket-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/vesa_bracket-2/project/out/vesa_bracket-from+x+y-z.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/vesa_bracket-2/project/out/vesa_bracket-from-x+y+z.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/vesa_bracket-2/project/out/compare/compare.png`

The compare sheet's text is `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/vesa_bracket-2/project/out/compare/compare.md`. I did not look at the two `vesa_bracket-from...` renders after making them.