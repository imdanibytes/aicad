# VESA bracket under a shelf (session vesa_bracket-1): CNC, aluminium 6061

## Result

- **Builds:** yes. `aicad build parts/vesa_bracket.py` is ok, with no error and no `deprecated` diagnostic. `aicad test` on the project reports "ok — 1 part passed".
- **Checks passing:** 18/18.
  - Bracket, 11:
    - `min_wall(0.8mm)`
    - the bar holds the part
    - step depth under 4x width
    - holes under 4x diameter deep
    - fillet at the ball-end mill's radius
    - front screws at 5x their share (5.9x measured)
    - corner stress under 1/5 of yield (2.7 MPa)
    - VESA holes keep 1.5 diameters of metal to every edge
    - screw holes keep 1.5 diameters to every flange edge
    - screw heads clear the fillet
    - M4 engagement of 8 to 10mm
  - Assembly, 7:
    - `gap(shelf.underside, bracket.shelf, at_most=0.01mm)` (flange on the shelf)
    - `gap(shelf.front, bracket.monitor)` = 20mm setback
    - `gap(monitor.top, shelf.underside)` at least 19.5mm
    - `no_interference(bracket, shelf)`
    - `no_interference(monitor, bracket)`
    - screw tip at least 4mm short of the shelf's top
    - screw takes at least 10mm of plywood
- **Warnings:** one, `load-on-brace` on `bracket.shelf`, allowed narrowly with `self.allow("load-on-brace", on=self.shelf, reason=...)`.
  - Why: this bracket hangs from its screws. The shelf is above the flange, so the shelf's force on the flange points out of its top face. aicad reads that as a bracket upside down, and there is no way to say "hung by its fixings" (see Friction).
  - The suppression reason is in the `--json` output.
  - There are no other warnings or infos.
- **Edit->build cycles:** 10.
  - 1: first build failed with `ambiguous-joint`, because two square hole patterns join at 0/90/180/270deg. I added `turn=0*deg`.
  - 2: a check failed with "cannot add 130mm and 2". I changed it to `2*mm`.
  - 3: `bad-feature-args`, because a list of Chamfer features records nothing. I gave each chamfer its own attribute.
  - 4 to 10 built clean:
    - 4: chamfers in place
    - 5: 11 bracket checks
    - 6: `allow()` and the assembly checks
    - 7: a `bracket_part()` hook so the option file can swap the bracket
    - 8: hole-mouth chamfers
    - 9: M4 x 14 screws and the monitor's thread depth
    - 10: final docstring
  - Every fix came from the build's own message. The braced option file (kept in `options/`) also failed its fixings check as intended.
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts, mounting-and-bracing, reviewing-a-design. I also read working-to-a-standard (no build lists it) and answer it at the end of the Check items.
- **Matches the conventional design:** partially.
  - What matches: a one-piece machined L with a flange screwed up into the plywood and a stem with the VESA 100 pattern, M4 holes at 4.5mm, a 20mm monitor-top clearance, and a load and strength story in `checks()`.
  - Author: I left out gussets on purpose. The corner stress is 2.7 MPa (a check), and option 2 shows the web costs +57% metal. Skills say a bare L is not enough for a loaded shelf bracket, but this flange is not a cantilever.
  - Author: the shelf's pilot holes are not modelled (named in the docstring only), and the screws are holes only.
  - Guidance: no skill covers an object hung from a shelf. A real maker might bend plate or use angle stock, and aicad has only `cnc`, so I cut the L from a bar.
  - The monitor's dimensions, VESA centring, 50mm centre of gravity, 10mm thread depth and 250N screw withdrawal are assumed and marked so.

## Design

Pieces:
- `VesaBracket`: cnc, aluminium_6061, one machined L.
  - Stem 6mm, flange 8mm, 130mm wide, 80mm deep, 255mm tall.
  - 6mm inside fillet and 0.5mm chamfers on every outside edge and hole mouth.
  - Four 4.5mm VESA holes on 100 x 100 through the stem. Four 5.5mm holes through the flange, rows at 20 and 60mm from the stem.
  - Ports: `shelf` (load up), `fixings` (wood screws), `monitor` (load down), `vesa` (M4).
- `Monitor`: process none, material `monitor` (0.456 g/cm3, so 4.0kg). A 540 x 50 x 325mm block with four 10mm M4 threads. It is jointed to the stem by the VESA pattern, flat against the stem.
- `Shelf`: process none, plywood, 18mm x 250mm x 800mm context piece. The flange is jointed to its underside.
- Bought in, named in the docstring and modelled as holes:
  - four 5 x 20mm wood screws (custom `WOOD_5X20`, since the catalog has none)
  - four M4 x 14mm cap screws
- `UnderShelf` is the main part: a plain Assembly that places the three parts.

Options:
1. One machined L with a filleted corner and an 80mm flange (chosen).
2. The same L with a solid 45deg web, built as `options/vesa_bracket_braced.py` and kept out of `parts/` because its fixings check fails.
   - `aicad compare parts/vesa_bracket.py --option "braced options/vesa_bracket_braced.py"` gives the bracket 743.8g against 1168.6g (+425g, +57%).
   - The flange is 100mm deep in a 130 x 100mm bar, against 80mm.
   - Each front screw holds 3.6x its share instead of 5.9x, because the web pushes the screws back toward the rear pivot.
   - The compare sheet is `out/compare/compare.md`, with `compare.png`.
3. Two flat plates bolted at 90deg. Not modelled: the joint would be two screws in an 8mm edge, which cannot carry the moment.

Load path: the monitor's 39N hangs on the stem and goes up into the flange. The flange passes it into the plywood through its screws, in withdrawal. The monitor's centre of gravity is 50mm in front of the stem, so the flange pivots on its rear edge and the two front screws each carry 42.5N. The screws are assumed to hold 250N each, which is 5.9x.

Departures from skill convention:
- No brace or gusset, as above.
- A hung-by-fixings load on the flange's top face is a `load-on-brace` misfire, allowed narrowly.
- The arm-length rule (2/3 to 3/4 of the shelf depth) is not applied. This is not a shelf bracket, and the flange is 80 of 250mm.
- No counterbores. Nothing must sit flush.
- The setups were my own invention for an L cut from a bar, with end tabs and bridges. The skill's worked paragraph is for a plate.

Not covered, still due:
- Real wood-screw withdrawal in the user's plywood (250N is assumed).
- The user's real monitor: VESA pattern height, thread depth and centre of gravity.
- Whether the shelf's own fixing can take 4.7kg hanging from it. That is outside the model.

## Check items

designing-an-object
- `designing-an-object/intake`: **holds**. The `vesa_bracket.py` docstring has an Intake block marking each line given or assumed: purpose, load, shelf, strength, process, material, fixings and the bill of materials.
- `designing-an-object/options`: **holds**. The docstring lists three options with the choice and why, and cites the `aicad compare` numbers (743.8g against 1168.6g, depth 80 against 100mm, fixings 5.9x against 3.6x). Both structures are modelled.
- `designing-an-object/pieces`: **holds**. Three Parts, each with process and material (cnc/aluminium_6061, none/monitor, none/plywood), placed by the Assembly `UnderShelf` with `joint()`.
- `designing-an-object/loads`: **holds, with one allowed warning**.
  - Ports and loads from `aicad inspect`: `bracket.shelf` load +z (up), `bracket.monitor` load -z (down), and the hole patterns `fixings` and `vesa` take no load.
  - The hole patterns' loads sit on the face ports at the same interface.
  - There is no `load-unsupported` or `load-unstated`. The one `load-on-brace` is the allow described under Warnings.
- `designing-an-object/skills-answered`: **holds**. Every item of the five listed skills is answered below.
- `designing-an-object/checks-pass`: **holds**. 18/18 checks pass, and the single warning is allowed on its port with a reason.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Departures are listed under Design and in the docstring.

fitting-parts
- `fitting-parts/from-mating-part`: **holds**.
  - VESA holes use `clearance(M4)`. `measure under_shelf.bracket.vesa_holes.wall.diameter` gives 4.5mm.
  - Screw holes use `clearance(WOOD_5X20)`. `measure ...screw_holes.wall.diameter` gives 5.5mm.
  - The monitor's threads use `M4.d - 0.7mm`.
  - No bare round numbers.
- `fitting-parts/plug-envelope`: **not applicable**. No connector or opening.
- `fitting-parts/reach`: **holds**. No `opening-too-small` in the build.
- `fitting-parts/bearing-seat`: **not applicable**. No bearing.
- `fitting-parts/insert-boss`: **not applicable**. No insert or boss.
- `fitting-parts/press-stated`: **not applicable**. No press fit. `[fits]` is set to the machined values and none is used.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in. The monitor sits flat on the stem: `measure distance(under_shelf.monitor.body.back, under_shelf.bracket.monitor)` = 0mm, and the `no_interference(monitor, bracket)` check passes.

machining-parts
- `machining-parts/stock`: **holds**. The docstring names a 6061 flat bar of 130 x 80mm section, cut 280mm (255mm plus 12.5mm tabs each end). The check "the bar holds the part..." keeps width, depth and drop within it.
- `machining-parts/setups`: **holds**.
  - Setup 1: the front face (y=0) is down on parallels and is the datum. Toe clamps on the end tabs. Cutter from +y for the step, the VESA holes, the flange's end and underside, and the chamfers on those faces.
  - Setup 2: the part stands on its stem's bottom end, gripped on the x end faces, datum the flange top. Cutter from +z for the four screw holes.
  - Nothing is cut through a clamped face, and nothing needs an undercut: every face is seen from +y or +z.
  - The tabs and the two bridges are my own workholding, in the docstring.
- `machining-parts/inside-corners`: **holds, vacuously**.
  - The step is open at both x ends and the bottom, so there is no vertical inside corner.
  - The only inside corner is the floor fillet (6mm). The check "inside corner's fillet is the 12mm ball-end mill's radius" covers it. It fails with `-o under_shelf.bracket.fillet=3mm`.
- `machining-parts/pocket-depth`: **holds**. The checks "step under 4x width" (74mm in 130mm) and "every hole under 4x diameter" (6/4.5 = 1.3x and 8/5.5 = 1.5x) pass.
- `machining-parts/walls`: **holds**.
  - `min_wall(0.8mm)` passes and fails at 0.7mm.
  - Measured between features:
    - `distance(...profile.side[front], ...profile.side[stem_back])` = 6mm
    - `distance(...profile.side[shelf], ...profile.side[flange_under])` = 8mm
    - VESA hole 1 to the x end face = 12.75mm
    - VESA hole 0 to the stem bottom = 20.25mm
    - screw hole 0 to the x end face = 17.25mm
    - screw hole 1 to the flange end = 17.25mm
    - screw hole 0 to the front face = 17.25mm
    - screw hole 0 to the stem back and fillet = 12.99mm
- `machining-parts/holes`: **holds**. 4.5mm (ISO 273 for M4) and 5.5mm (M5's, for the 5mm wood screw) are standard drills. There is no tapped hole in the bracket. The threads are named on `vesa` (hardware M4) and `fixings` (hardware `WOOD_5X20`) and in the docstring.
- `machining-parts/heads`: **not applicable**. No head must sit flush. The M4 heads (4mm) stand proud in the open behind the stem and the wood-screw heads (3.5mm) under the flange. The docstring says so.
- `machining-parts/tolerances`: **holds**. No fit is tighter than the shop default of about +-0.1mm. The 100mm pattern is taken up by the 0.5mm the holes have over M4. The project's `[fits]` press and close are set to the machined values and not used.
- `machining-parts/edges`: **holds**. Eleven Chamfer features at 0.5mm cover every outside edge, both x-end outlines and four hole mouths. The mass dropped 0.09g when the mouths were added, so they cut. Renders: `under_shelf.bracket-iso.png`, `under_shelf.bracket-from+x+y-z.png`.
- `machining-parts/turned`: **not applicable**. A milled part.
- `machining-parts/standard`: **holds**, as far as the skill allows. The part takes VESA MIS-D 100 x 100 from the user, with M4 assumed. The skill has no VESA table. `measure` of the four VESA hole centres gives x = +-50mm and z = -132.5 and -232.5mm, which is 100 x 100.

mounting-and-bracing
- `mounting-and-bracing/load-stated`: **holds, with the allow**. `bracket.shelf` is load="up" on the flange's flat top. `bracket.monitor` is load="down" on the stem's front face. No `load-unsupported` fires. The assembly does not restate a forwarding port; the bracket is placed upright.
- `mounting-and-bracing/arm-under-shelf`: **does not hold as written**. The flange's flat top is the loaded port and nothing stands on it (no `port-obstructed`), but `load-on-brace` fires because the bracket hangs from its screws. It is allowed narrowly, with the reason above.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no brace, as a deliberate departure. Option 2 is the braced version and its numbers are above. The corner bending is 2.7 MPa (check "corner's bending stress is under a fifth of 6061-T6's 240MPa yield").
- `mounting-and-bracing/arm-length`: **not applicable**. This is not a shelf bracket. The flange is 80mm of a 250mm shelf (assumed).
- `mounting-and-bracing/wall-fixing`: **holds in form, partly not applicable**. Four screws in the flange, two per row. The "top within 15mm" and "studs" rule does not apply: the carrier is an 18mm plywood shelf and the fixings are wood screws, named in the docstring. Stud positions are not modelled.
- `mounting-and-bracing/shelf-fixing`: **holds**. The 5.5mm holes go up through the flange for 5 x 20mm wood screws. Their tips stop 6mm short of the shelf's top, and the check "screws stop 4mm or more short" passes.
- `mounting-and-bracing/hanging`: **not applicable**. No cabinet or cleat.
- `mounting-and-bracing/print-orientation`: **not applicable**. CNC, not FDM.

reviewing-a-design (applied to my own design, by me, not a sub-agent)
- `reviewing-a-design/intake`: **holds**. The user's words against the docstring:
  - 24-inch monitor, about 4kg: `measure mass(under_shelf.monitor)` = 4001.24g.
  - VESA 100 x 100: the hole centres above.
  - Shelf of 18mm plywood: `bbox(under_shelf.shelf)` size z = 18mm.
  - Machined aluminium: process cnc, material aluminium_6061.
  - Safe every day: 5x margin checks.
  - The option left open by the user's words is the brace question. Bought-part facts are marked assumed: the monitor's panel size, thread depth and centre of gravity, M4 on VESA MIS-D 100 (the skill's VESA gap is noted), and the wood-screw withdrawal figure. `aicad catalog M4` gives the M4 head values.
- `reviewing-a-design/views`: **holds**.
  - `out/under_shelf-iso.png`: the whole assembly from a corner.
  - `out/under_shelf-front.png`: shelf, a 20mm gap, the monitor and the flange peeking above it.
  - `out/under_shelf-from+x-y-z.png`: from below.
  - `out/under_shelf.bracket-iso.png` and `out/under_shelf.bracket-from+x+y-z.png`: the bracket alone, from above and below.
  - `out/under_shelf-right-section-yz-45mm.png`: through the flange's screw holes, both rows, with the shelf above.
  - `out/under_shelf-right-section-yz-50mm.png`: through the VESA holes, with the monitor's threads aligned behind them.
  - `out/under_shelf-front-section-xz-m85mm.png` and `out/under_shelf-front-section-xz-m45mm.png`: through each screw row.
- `reviewing-a-design/sizes`: **holds**. See Measurements. Walls are measured between features (the list under `machining-parts/walls`), not taken from `min_wall()`.
- `reviewing-a-design/evidence`: **holds**.
  - The evidence for every item is above. Of the checks, only the fillet and engagement ones compare params with params, and the model evidence for those is the measures (6mm and 8mm walls, hole centres, `bbox`).
  - M4 screw, end to end:
    - the head seats on the flat back face, with no fillet near the top or bottom holes
    - the 4.5mm hole clears it
    - 14mm covers 6mm of stem plus 8mm of thread in a 10mm hole, so it does not bottom out
    - the far end is the monitor's block
  - Wood screw, end to end:
    - the head seats on the flat underside; the front row is 20mm from the stem and its head edge is 3.25mm past the fillet's start (check "screw heads clear the inside corner's fillet")
    - the 5.5mm hole clears it
    - the screw is 20mm, with 8mm in the flange and 12mm in plywood
    - the tip is 6mm short of the top face
    - the pilot holes in the shelf are not modelled (the docstring says 3.5mm x 14mm)
- `reviewing-a-design/break-checks`: **holds**. Every check was broken with `aicad build -o ... ` and failed. Overrides:
  - `bracket.stock_w=120mm` and `stock_h=250mm` fail the bar check
  - `depth=40mm` fails the front-screw check and the screw-edge check
  - `com=150mm` fails the front-screw check
  - `fillet=3mm` and `cutter=20mm` fail the fillet check
  - `width=110mm` fails the VESA-edge check and the screw-edge check
  - `drop=200mm` fails the VESA-edge check
  - `screw_x=60mm` and `rear_row=75mm` fail the screw-edge check
  - `front_row=10mm` fails the head-clearance check
  - `stem_t=30mm` fails the hole-depth, head and M4-engagement checks
  - `flange_t=40mm` fails the screw-take and hole-depth checks
  - `stem_t=0.7mm` with `chamfer=0.2mm` fails `min_wall` and the stress check
  - `top_gap=40mm` (assembly) fails `gap(monitor.top, shelf.underside)`
  - `screw_len=30mm` (assembly) fails the tip check
  - Margins: the `setback` gap check cannot fail by overriding `setback`, because the joint uses the same param. It guards sign errors in the placement, and a `no_interference` and the contact gap run beside it. `min_wall(0.8mm)` fails only below 0.8mm, but the chamfer feature fails first below 1mm; with a smaller chamfer it fails as shown above.
- `reviewing-a-design/objections`: **holds**. The object's life, with the objection and the answer:
  - Made: reached in two named setups from +y and +z. The 6mm stem is thin but not a problem: the cantilever's tip moves about 0.4mm under the monitor's moment (my hand calculation, not an aicad check).
  - Installed, screws: the front row's head edge clears the fillet by 3.25mm (check). The stem's back face is 224.4mm from the shelf's back (`measure distance(under_shelf.shelf.body.back, under_shelf.bracket.profile.side[stem_back])` = 224.437mm), so a screwdriver reaches the M4 holes horizontally. From below, nothing is under the flange behind the stem.
  - Installed, order: mount the plate to the monitor on the desk with the M4 screws, lift the pair, then drive the flange screws up. Or fix the bracket first and hang the monitor, which is a two-person job.
  - Used: the monitor hangs flat against the stem with 20mm under the shelf (measured). The stem is rigid (no tilt, assumed).
  - Taken apart: the reverse order, with nothing trapped.
  - Objection: the load-on-brace allow. Answer: a genuine misfire; the bracket is meant to hang from its screws.
  - Objection: "the 250N withdrawal is invented". Answer: it is marked assumed. Use a through-bolt with a washer if the user doubts their plywood.
  - Objection: the shelf must itself carry 4.7kg hanging under it. Outside the model, so I flag it for the user.
  - Objection: the monitor's top clears the shelf only if its VESA pattern is centred. If the pattern is lower, the top is closer. Re-measure on the user's monitor and change `vesa_drop` if so.
  - Objection: "a 255mm plate is a lot of aluminium". Answer: 0.74kg from an 8kg bar, which is the cost of one machined piece.
  - Still due: a test fit on the real shelf and monitor.

working-to-a-standard (not listed by the build; applied by name to VESA MIS-D 100)
- `working-to-a-standard/named`: **holds**. VESA MIS-D, 100 x 100mm, M4 (FDMI), in the docstring.
- `working-to-a-standard/constants`: **partly**. `VESA = 100*mm` has its source on its line. M4 is marked assumed.
- `working-to-a-standard/every-dimension`: **partly**. The 100mm square and the hole size are used, but the skill has no VESA table. Only the 100mm and M4 are from the user and typical practice.
- `working-to-a-standard/type`: **not applicable**.
- `working-to-a-standard/mating-side`: **holds**. 4.5mm clearance holes in the bracket on the mating side, and the monitor's side modelled as tap-drill holes (3.3mm).
- `working-to-a-standard/pattern`: **holds**. A 100mm square about the pattern centre. `measure under_shelf.bracket.vesa_holes[0].center` = (-50, -102, -232.5)mm, and `[3].center` = (50, -102, -132.5)mm.
- `working-to-a-standard/measured`: **holds**. The 100 x 100mm hole centres above, matched on the monitor: `under_shelf.monitor.threads[0].center` = (-50, -110.381, -232.5)mm and `threads[3].center` = (50, -110.381, -132.5)mm.
- `working-to-a-standard/thin-feature`: **not applicable**.

## Measurements

All commands are `aicad measure parts/vesa_bracket.py "<expr>" --root <project>`.

- 4kg monitor: `mass(under_shelf.monitor)` = 4001.24g.
- 18mm shelf: `bbox(under_shelf.shelf)` = min (-400, -125, 0)mm, max (400, 125, 18)mm, size (800, 250, 18)mm. 18mm thick.
- VESA 100 x 100 on the bracket:
  - `under_shelf.bracket.vesa_holes[0].center` = (-50, -102, -232.5)mm
  - `under_shelf.bracket.vesa_holes[1].center` = (-50, -102, -132.5)mm
  - `under_shelf.bracket.vesa_holes[2].center` = (50, -102, -232.5)mm
  - `under_shelf.bracket.vesa_holes[3].center` = (50, -102, -132.5)mm
  - That is 100mm in x and 100mm in z.
- VESA threads on the monitor: `under_shelf.monitor.threads[0].center` = (-50, -110.381, -232.5)mm and `threads[3].center` = (50, -110.381, -132.5)mm. They line up in x and z.
- `under_shelf.bracket.vesa_holes.wall.diameter` = 4.5mm.
- `under_shelf.bracket.screw_holes.wall.diameter` = 5.5mm.
- `bbox(under_shelf.bracket)` = size (130, 80, 255)mm, min (-65, -105, -255)mm, max (65, -25, 0)mm.
- `mass(under_shelf.bracket)` = 743.692g.
- Monitor top to the shelf: `distance(under_shelf.monitor.top, under_shelf.shelf.underside)` = 20mm.
- Flange on the shelf: `distance(under_shelf.shelf.underside, under_shelf.bracket.shelf)` = 0mm.
- Setback: `distance(under_shelf.shelf.front, under_shelf.bracket.monitor)` = 20.0062mm.
- Monitor flat on the stem: `distance(under_shelf.monitor.body.back, under_shelf.bracket.monitor)` = 0mm.
- Walls and edge distances: see `machining-parts/walls`.
- Compare: `aicad compare parts/vesa_bracket.py --option "braced options/vesa_bracket_braced.py"` gives 743.8g against 1168.6g for the bracket (`mass(braced_under_shelf.bracket)` = 1168.58g), flange depth 80 against 100mm, and the braced option's fixings check failing.

## Friction

- Wanted: to say the bracket hangs from its screws, with the flange's top face loaded up. Had to write: `load="up"` and a narrow `self.allow("load-on-brace", ...)`. Fix: a documented way to state a load carried by fixings, or a skill covering hung objects (a hook or a bracket on a ceiling or under a shelf), since the lint's only fix is "carry the load on a face it presses into".
- Wanted: a catalog entry for VESA mounting patterns (`aicad catalog vesa` finds nothing) and a wood screw. Had to write: a custom `Bolt(...)` for the wood screw with dummy `nut_af` and `nut_h`, and the 100mm square typed in by hand. Fix: add VESA MIS-D to working-to-a-standard's numbers and wood screws to the catalog.
- Wanted: a wood-screw withdrawal rating in plywood and a 6061 yield, with sources. Had to write: `WOOD_SCREW_PULLOUT_N = 250` marked assumed, and 240 MPa typical. Fix: put them in mounting-and-bracing's numbers.md, which says strength is not modelled.
- Wanted: checks that read the model (a hole's wall to the nearest edge, the actual wall thickness). Had to write: checks that compute from params, plus `aicad measure` evidence. Fix: let `check()` call `distance()` and `bbox()`, or add a "hole edge distance" built-in.
- Wanted: `Chamfer` over all of a part's outside edges. Had to write: eleven Chamfer features, one per attribute (a list is refused with `bad-feature-args`). Fix: `Chamfer(edges="outer")`, or accept a list of edge selectors in one feature.
- Wanted: to place two square hole patterns against each other. Got: `ambiguous-joint` at 0/90/180/270deg. Had to write: `turn=0*deg`. Fix: when the patterns are symmetric, pick turn 0 or say so in the message.
- Wanted: machining guidance for an L bracket cut from bar. Had to write: my own tabs, bridges and two-setup story. Fix: a worked setups paragraph for a bar and an open-sided step.
- Wanted: to see only the load and the pilot holes in the shelf. Had to write: the shelf as plain context, with no pilot holes modelled. Fix: a documented example of a context part with pilot holes cut by a `Cut`.
- Wanted: an option that fails a check kept next to the part. Had to write: `options/vesa_bracket_braced.py` with `from parts.vesa_bracket import ...`, and an `UnderShelf.bracket_part()` hook so the assembly can swap the bracket. The CLI help mentions "keep one that cannot build out of `parts/`", but not how to import from it. Fix: show that import in the compare help.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-1/project/out/under_shelf-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-1/project/out/under_shelf-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-1/project/out/under_shelf-from+x-y-z.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-1/project/out/under_shelf.bracket-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-1/project/out/under_shelf.bracket-from+x+y-z.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-1/project/out/under_shelf-right-section-yz-45mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-1/project/out/under_shelf-right-section-yz-50mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-1/project/out/under_shelf-front-section-xz-m85mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-1/project/out/under_shelf-front-section-xz-m45mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-1/project/out/compare/compare.png` (and `compare.md`)