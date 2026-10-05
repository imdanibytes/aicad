# VESA bracket (session vesa_bracket-1): cnc, aluminium 6061

## Result

- **Builds:** yes
- **Checks passing:** 15/15 on the main assembly `parts/vesa_bracket.py`; `aicad test` passes all 5 files (bracket 10/10, in_stock 16/16, vesa_bracket 15/15, monitor and shelf have no checks). The checks are:
  - Assembly: gap(flange, shelf underside) at most 0.01mm; gap(web, monitor back) at most 0.01mm; no_interference(bracket, monitor); no_interference(bracket, shelf); gap(monitor top, shelf underside) at least 20mm.
  - Bracket: min_wall(0.8mm); hole depth at most 4 diameters; M4 holes 2 diameters or more from the web's edges; M5 holes 2 diameters or more from the flange's edges; M5 thread engagement 1.5 to 2 diameters; M5 tip proud at most 1mm; pocket depth at most 4 times its width; floor corner at least the ball-nose radius; web corner stress under the 6061-T6 fatigue limit at 5 times the weight; most loaded M5 pull under a tenth of proof load.
  - Stock file `parts/in_stock.py`: 6 gaps between the bracket's faces and the bar's faces.
- **Warnings:** none in the normal build. `in_stock.py` allows `load-unsupported` on the bracket child, because the bar is only a blank (reason in the allow). The `unused-port` infos were removed by moving the stock-check ports into a subclass in `in_stock.py`.
- **`--strict`:** 7 `check-never-fails` warnings remain, each with a reason it cannot fail under +-10% of a length param:
  - hole depth at most 4 diameters: web 8mm, limit 18mm; a rule-limit margin.
  - pocket depth: 52mm against 508mm; the same kind of rule margin.
  - web corner fatigue: about 14MPa against 95MPa; the 5 times factor is already inside the number.
  - M5 pull: about 250N against 820N allowed; it depends on constants, not on a length param.
  - gap(flange, shelf), gap(web, monitor), gap(monitor face, bar front): these check that a joint or `.at()` seats flush; params do not move the seat, only a wrong joint or offset would break them.
- **Edit->build cycles:** about 14. Failures and how found:
  - `bad-port` on the hole-pattern ports came from `face=` plus a chamfered hole mouth. I bisected by removing one chamfer at a time, then dropped `face=`.
  - Two `ambiguous-joint` errors (180deg for the flange pattern, 90deg multiples for the VESA square). Fixed with `turn=0deg`, confirmed with `bbox` that the web faces the shelf's front edge.
  - `fits(bracket, inside=bar)` reports a solid bar as interference. Replaced by face-to-face `gap()` checks.
  - The bar needed ports.
  - A `load-unsupported` on the bar-only assembly, allowed narrowly.
  - Probing showed checks cannot read bbox or mass at build time.
  - Three tautology checks removed after `--strict`.
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts, mounting-and-bracing, reviewing-a-design. I also read working-to-a-standard by name, as it says to.
- **Matches the conventional design:** partially.
  - Structure, VESA 100 pattern, loads, fixings and sizes are conventional.
  - Author: I left out a gusset or brace (reason under Design).
  - Guidance: the skills have no VESA table and no "hanging from a shelf underside" case.
  - Language: a check cannot read the model's size, so the stock check went through gaps in an extra assembly.

## Design

The pieces:
- **Bracket:** `parts/bracket.py`, cnc, aluminium_6061, one piece. An 8mm web carries the monitor on four M4 clearance holes (4.5mm) at 100 x 100mm. A 10mm x 60mm flange carries four M5 holes tapped at 4.2mm, pulled up into the shelf. It joins the shelf by `joint(shelf.screws, bracket.shelf_screws, turn=0deg)` and the monitor by `joint(bracket.monitor_screws, monitor.vesa_screws, turn=0deg)`, both by hole pattern.
- **Shelf:** `parts/shelf.py`, plywood 18mm, process none, a context part with four 5.5mm clearance holes.
- **Monitor:** `parts/monitor.py`, process none, a 540 x 45 x 330mm block; its density (material `monitor_standin` in `project.toml`) makes it weigh 4kg. Four 3.3mm tapped M4 holes in its back stand for the monitor's own thread.
- **In-stock check:** `parts/in_stock.py` puts the bracket in a 127 x 63.5 x 285mm bar.
- The docstring of `parts/vesa_bracket.py` holds the intake (each line marked given or assumed), the bill of materials (4 x M5x30 cap screws with large washers and thread-locker; 4 x M4x16), the options and the loads.

Options:
- **A, chosen:** a full-width L. The bracket is 890.6g.
- **B:** a T with a 60mm riser and a 127mm VESA plate, in `options/vesa_t.py`. 715.0g, 175g lighter.
- `aicad compare parts/vesa_bracket.py --option "t options/vesa_t.py"` gives the same 600 x 250 x 378mm envelope and assembly mass 6518.9g against 6343.3g. The sheet is `out/compare/compare.png` and `compare.md`.
- I chose A because a monitor gets pushed and leant on, and a 60mm strip twists far more than a full-width web. A's web also lies flat on the table in setup 1, and A is one pocket where B is a pocket plus a profile.
- A bolted two-plate bracket was considered but not modelled; it adds a joint under daily load.

Departures from a skill's convention:
- mounting-and-bracing wants a brace and an arm of 2/3 to 3/4 of a shelf's depth. Here the monitor hangs along the web in tension and the shelf carries the bracket, so there is no brace. The corner has a 6mm fillet, and the bending is checked at 5 times the weight.
- The flange's `shelf` port is `load="down"` (the shelf's contact on its top); the screws carry the pull-up and a hole pattern takes no load. The shelf's underside is loaded "up", the flange pressing on it.
- machining-parts wants plate and one setup. This part is a block cut in two setups from a 127 x 63.5mm bar. About 7kg of bar becomes 0.9kg of part, and the docstring says so.
- Assumed numbers of mine: monitor 330mm tall with VESA centred, its centre of gravity 50mm in front of the web, the resulting 30mm gap under the shelf, and a 5 times safety factor.

## Check items

- `designing-an-object/intake`: **holds**. The docstring of `parts/vesa_bracket.py` lists purpose, load, interface, location, process, finish and fixings, each marked given or assumed.
- `designing-an-object/options`: **holds**. Two structures (L and T) are both modelled; the compare numbers are cited (890.6g against 715.0g) and the sheet is `out/compare/compare.md`.
- `designing-an-object/pieces`: **holds**. One cnc 6061 part, plus the shelf and monitor as process none context parts; `aicad inspect` shows each part's process and material.
- `designing-an-object/loads`: **holds**.
  - `aicad inspect parts/vesa_bracket.py` shows bracket.monitor load -z (down), bracket.shelf load -z (down), shelf.underside load +z (up), monitor.vesa load +z (up).
  - The hole-pattern ports (shelf.screws, bracket.monitor_screws, bracket.shelf_screws, monitor.vesa_screws) carry no load; the loads sit on the faces beside them.
  - No `load-unsupported`, `load-unstated` or `load-on-brace` warning appears.
- `designing-an-object/skills-answered`: **holds**. Every item of every listed skill is answered here.
- `designing-an-object/checks-pass`: **holds**. `aicad review` says "holds checks-pass: the build is ok; 15 of 15 checks pass; no unallowed warning". `aicad test` passes all 5 files.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The departures are in Design and in the docstring. `aicad review` flags this item for judgement only for screw length (M5x30 = 1.6 washer + 18 shelf + 10 flange engaged + 0.4 proud, within what it clamps) and unfilleted roots (the one inside corner has a 6mm fillet).
- `fitting-parts/from-mating-part`: **holds**.
  - M4 holes use `clearance(M4)`, measured 4.5mm.
  - M5 flange holes are `M5.d - THREAD_PITCH`, measured 4.2mm (a tap drill).
  - Shelf holes use `clearance(M5)`, measured 5.5mm.
  - The monitor's holes are `M4.d - 0.7`, measured 3.3mm.
  - No bare round numbers appear in any hole.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector or plug.
- `fitting-parts/reach`: **holds**. No `opening-too-small` warning (`aicad review`: "holds reach").
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no insert or boss.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit.
- `fitting-parts/sliding-fit`: **holds**. Nothing slides; the seats are measured by the `gap(... at_most=0.01mm)` checks in `HangingMonitor.checks`, plus `no_interference(bracket, shelf)` and `no_interference(bracket, monitor)`. `gap(monitor.top, shelf.underside)` is 30mm.
- `machining-parts/stock`: **holds**.
  - The `bracket.py` docstring names 6061 flat bar 127 x 63.5mm (5 x 2.5in, a typical stock size), sawn 285mm long.
  - `parts/in_stock.py` checks six gaps to the bar: width, front and sides flush (at most 0.01mm); flange end 1 to 5mm; flange top 1 to 6mm; foot 19.5 to 20.5mm.
  - Broken with `-o bracket_in_stock.bracket.depth=70mm` (the tip gap fails) and `-o bracket_in_stock.foot=30mm` (the foot gap fails).
- `machining-parts/setups`: **holds**. Two setups are named in the `bracket.py` docstring.
  - Setup 1: the bar lies on its front face (the datum) held by toe clamps on the 20mm foot; the cutter comes down from +y for the pocket, the VESA holes and facing the end.
  - Setup 2: the bar stands on its foot in a vice gripping the foot's side faces; the cutter comes down from +z for the flange facing, the tapped holes and the top edge.
  - Nothing is cut under an overhang.
- `machining-parts/inside-corners`: **holds**. The pocket has no vertical inside corner (open at both sides and the foot). The floor corner, web to flange, is a 6mm fillet from a 12mm ball-nose. Check `the floor corner ... at least the 12mm ball-nose's 6mm radius`, failed with `-o corner=2mm`.
- `machining-parts/pocket-depth`: **holds**. Check `the pocket behind the web is at most 4 times its narrowest width deep`, failed with `-o depth=520mm`. Check `no hole is deeper than 4 times its diameter` (web 8mm against 18mm; flange 10mm against 16.8mm): passes with margin, hence the `--strict` warning.
- `machining-parts/walls`: **holds**.
  - `min_wall(0.8mm)` passes; web 8mm (`distance(...side[front], ...side[back]) = 8mm`), flange 10mm (`distance(...side[top], ...side[under]) = 10mm`).
  - Hole to nearest outside face: VESA hole to the side 11.25mm and to the foot 12.75mm; flange hole to the tip 9.9mm, to the front 17.9mm and to the side 16.4mm.
  - Hole to nearest hole: flange rows 85.8mm apart in x, 23.8mm apart along y.
  - Check `the M4 holes are 2 diameters ... from every edge`, failed with `-o drop=215mm`; the M5 check failed with `-o depth=40mm`.
- `machining-parts/holes`: **holds**. Standard sizes (4.5mm, 4.2mm and 5.5mm measured). M5 thread engagement is 10mm, 2 diameters in aluminium (check `the M5 screws ... engage 1.5 to 2 times`, failed with `-o flange=12mm`). The thread (M5 x 0.8) is named on port `shelf_screws` (hardware=M5) and in the docstring.
- `machining-parts/heads`: **not applicable**. No head must sit flush or below. The M4 heads sit on the pocket floor and the M5 heads on washers on the shelf's top.
- `machining-parts/tolerances`: **holds**. Everything is at the shop's default, about +-0.1mm. The VESA pattern needs nothing tighter: a 4.5mm hole floats 0.25mm per side round an M4 screw. There are no fits; `[fits]` in `project.toml` is set to machined values.
- `machining-parts/edges`: **holds**. Chamfers of 0.5mm on the end faces, the top face and the front-foot, foot-back and tip-under edges. Hole mouths are chamfered 0.3mm (front and pocket sides), tapped entries 0.5mm. Evidence: the `Chamfer` lines in `bracket.py` and `out/bracket-from+x+y-z.png`. The floor fillet's tangent edges stay as the cutter leaves them.
- `machining-parts/turned`: **not applicable**. This is a milled part.
- `machining-parts/standard`: **holds**. VESA FDMI MIS-D (100 x 100mm, M4) is named in the `bracket.py` docstring and in constants `VESA_PITCH` and `VESA_SCREW`. The screw lengths and thread depths are marked typical, since the skills hold no VESA table.
- `mounting-and-bracing/load-stated`: **holds**. Ports `monitor`, `shelf`, `underside` and `vesa` state loads in their own axes; no lint flags them. The hole-pattern ports state none.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. No arm carries a shelf. The flange's top is the loaded port, nothing stands on it (no `port-obstructed`) and there is no `load-on-brace`.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no brace; see Design. The bending is checked at 5 times the weight in the check `the web's corner stays under 6061-T6's fatigue limit`.
- `mounting-and-bracing/arm-length`: **not applicable**. There is no shelf bracket arm. The 60mm flange sits 70mm behind the front edge of a 250mm shelf.
- `mounting-and-bracing/wall-fixing`: **holds**. Four M5 screws, two rows of two, tapped through the 10mm flange and through 18mm plywood with large washers. There is no wall here and the shelf is plywood, so "within 15mm of the arm's top" does not apply.
- `mounting-and-bracing/shelf-fixing`: **holds**. The shelf is fixed to the flange by its four screws, and the joint aligns the holes. Measured: fix_holes[0] at (-45, -35) and screw_holes[0] at (-45, -35); fix_holes[3] at (45, -7) and screw_holes[3] at (45, -7).
- `mounting-and-bracing/hanging`: **not applicable**. This is no cabinet or rack.
- `mounting-and-bracing/print-orientation`: **not applicable**. The part is cnc, not FDM; no `load-across-layers` warning.
- `reviewing-a-design/intake`: **holds**. The docstring was re-read against the user's words: 24 inch, VESA 100 x 100, 4kg, 18mm plywood, machined aluminium and "safe every day" are all in the model. The alternative compared (T) is one the words leave open. VESA values are typical, since the skills and catalog hold no VESA table; the monitor's dimensions are marked assumed.
- `reviewing-a-design/views`: **holds**. All files are in `out/`:
  - `hanging_monitor-iso.png`: the whole thing.
  - `hanging_monitor-front.png`: the front.
  - `hanging_monitor-right-section-yz-m45mm.png`: the section through a flange screw row, showing the shelf hole, the tapped flange hole and the fillet.
  - `hanging_monitor-front-section-xz-m35mm.png`: the section through the front M5 row, a 5.5mm shelf hole over a 4.2mm tap hole.
  - `hanging_monitor-front-section-xz-m51mm.png`: the section through the web's VESA holes.
  - `bracket-from+x+y-z.png`: the bracket alone from behind, showing the pocket side, the fillet and the flange underside.
- `reviewing-a-design/sizes`: **holds**. See Measurements, including the walls measured between features.
- `reviewing-a-design/evidence`: **holds**, with these limits.
  - The M5 screw, followed end to end: head and a 1.6mm washer on the shelf top, through the 5.5mm shelf hole, 10mm of thread in the 4.2mm tapped flange hole, tip 0.4mm proud of the flange underside in open air (check `the M5 screws come through the flange by no more than 1mm`).
  - The M4 screw: head on the pocket floor, through the 4.5mm web hole, about 8mm into the monitor's 3.3mm tapped hole. The monitor's thread depth is typical, not from a datasheet.
  - A check that compares params with params is no evidence about the model; the gap checks are the measured ones.
  - Missing: a test fit, a real VESA datasheet, and a pull-through capacity for the plywood.
- `reviewing-a-design/break-checks`: **holds**.
  - `-o web=2mm`: the fatigue check fails.
  - `-o flange=12mm`: the thread engagement check fails.
  - `-o screw_len=34mm`: the tip-proud check fails.
  - `-o drop=215mm`: the M4 edge check fails.
  - `-o depth=40mm`: the M5 edge check fails.
  - `-o depth=520mm`: the pocket check fails.
  - `-o corner=2mm`: the floor-corner check fails.
  - `-o width=100mm`: the build errors (holes off the edge).
  - `-o hanging_monitor.bracket.drop=160mm`: the monitor-to-shelf gap fails.
  - Not breakable by a param: the M5 pull check (constants) and the seat gaps; their margins are justified under Result.
- `reviewing-a-design/objections`:
  - **"A bare L is weak."** At 5 times the weight the web corner is about 14MPa against 95MPa, and the most loaded screw about 250N against 820N allowed.
  - **"It is wasteful."** About 7kg of bar becomes 0.9kg; this is stated, with an angle or folded sheet named as cheaper for more than a few.
  - **"The monitor twists."** The full-width web is the reason for the L over the T.
  - **Made.** Two setups name faces, datum and clamping; in setup 1 the web lies flat so it cannot chatter, and the foot is sacrificial (the 20mm foot gap in `in_stock.py`).
  - **Installed and taken apart.** Screws go down from the shelf top through washers into the flange, then the monitor's M4s go in from the back through the open pocket. I did not model a driver path; that is argued, not shown on the model.
  - **Left open:** a monitor with recessed VESA holes (needs spacers and longer screws), and plywood pull-through capacity.

## Measurements

All commands use `parts/vesa_bracket.py` with `H=hanging_monitor`.
- **VESA 100 x 100.** `aicad measure parts/vesa_bracket.py "$H.bracket.vesa_holes[0].center"` and the other three give (-50, -51, -245), (-50, -51, -145), (50, -51, -245), (50, -51, -145)mm: a 100 x 100mm square. `"$H.bracket.vesa_holes.wall.diameter"` = 4.5mm. `"distance($H.bracket.vesa_holes[0], $H.bracket.vesa_holes[1])"` = 95.5mm, which is 100mm less one 4.5mm hole. The monitor's tapped holes line up: `"$H.monitor.threads[0].center"` = (-50, -60.38, -245).
- **4kg.** `"mass($H.monitor)"` = 4009.33g.
- **18mm shelf.** `"distance($H.shelf.body.top, $H.shelf.body.bottom)"` = 18mm.
- **Seated.** `"distance($H.bracket.shelf, $H.shelf.underside)"` = 0mm. `"distance($H.monitor.top, $H.shelf.underside)"` = 30mm. `"bbox($H.bracket)"` size is 127 x 60 x 260.033mm (the 0.033mm in z is rounding from the pattern frame).
- **Fixings.** `"$H.bracket.fix_holes.wall.diameter"` = 4.2mm; `"$H.shelf.screw_holes.wall.diameter"` = 5.5mm. The flange holes line up with the shelf's holes (see shelf-fixing above).
- **Walls and bracket mass.** See `machining-parts/walls`. `"mass($H.bracket)"` = 890.6g; option T is 715.0g.

## Friction

- Wanted: a check that reads the model (bbox against stock, a hole's centre) inside `checks()`. Had to write: `gap()` checks in an assembly with a stock block part, plus param-only `check()`s for the rest. Fix: a documented way for a check to read bbox, mass and hole centres.
- Wanted: `fits(bracket, inside=bar)` to check a part within solid stock. Had to write: six `gap()` calls. Fix: say in the docs that `fits` means "fits in a cavity", and offer an envelope check against stock.
- Wanted: a hole-pattern port with `face=` on a hole whose mouth is chamfered (machining-parts demands the chamfer). Had to write: no `face=`. Fix: the `bad-port` ("hole 0 of 4 does not pass through ...[top]") should tolerate the chamfer, or its message should name it.
- Wanted: to joint two symmetric hole patterns. Had to write: `turn=0deg` after an `ambiguous-joint` error each time. Fix: document that symmetric patterns need an explicit `turn=` and which way the part then faces.
- Wanted: a VESA table. Had to write: constants marked typical. Fix: `working-to-a-standard`'s `numbers.md` has no VESA FDMI/MIS-D table (pitch, M4, screw length, hole depth).
- Wanted: guidance for an object hanging from a shelf's underside. Had to write: `load="down"` on the flange's top as the shelf's contact. Fix: `mounting-and-bracing` only covers a wall leg and an arm; a hanging flange loads its screws in tension, which the lint would read as `load-on-brace`. A note on how to state it would help.
- Wanted: measurement-only ports not to raise `unused-port` info. Had to write: a subclass in `in_stock.py` that adds them. Fix: a way to declare a measurement-only port.
- Wanted: `aicad measure` of one hole's diameter by `[0].wall`. Had to write: `.wall.diameter` on the whole feature, or `vesa_holes[0].diameter`. Fix: the `unknown-path` error said only "no part, feature, face or port"; the README's `side[arc]` form does not apply to `Holes`.
- Wanted: `aicad test --strict` in minutes. The first run took about 10 minutes (5 files, 11 or more length params, each rebuilt both ways). Fix: perturb only the params a check reads.
- Wanted: a mass or safety-factor param. Had to write: module constants (`WEIGHT_N`, `SAFETY`) that `--strict` does not perturb. Fix: typed params for masses and factors.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/vesa_bracket-1/project/out/hanging_monitor-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/vesa_bracket-1/project/out/hanging_monitor-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/vesa_bracket-1/project/out/hanging_monitor-right.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/vesa_bracket-1/project/out/hanging_monitor-right-section-yz-m45mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/vesa_bracket-1/project/out/hanging_monitor-right-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/vesa_bracket-1/project/out/hanging_monitor-front-section-xz-m35mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/vesa_bracket-1/project/out/hanging_monitor-front-section-xz-m51mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/vesa_bracket-1/project/out/bracket-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/vesa_bracket-1/project/out/bracket-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/vesa_bracket-1/project/out/bracket-from+x+y-z.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/vesa_bracket-1/project/out/bracket_in_stock-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/vesa_bracket-1/project/out/compare/compare.png`