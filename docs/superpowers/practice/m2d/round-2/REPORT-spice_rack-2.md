# Wall spice rack (spice_rack, attempt 2, round 2): none (saw, drill, router), pine

## Result

- **Builds:** yes
- **Checks passing:** 96/96 (no_interference between every pair of boards, the cleat strips and the back, and each jar against its rail, the back and its neighbours; `gap()` from each of the 12 jars to its rail (at least 2mm) and to the shelf above (at least the rail's height); six jars fit the span; the rail's height against the jar's headroom; the top wall screw within 15mm of the strip's top; the cabinet strip's screws land in the top board's back edge). `uv run aicad test docs/superpowers/practice/m2d/round-2/spice_rack-2`: 1 part passed.
- **Warnings:** none. Two `info` lines, `unused-port` on `cab_cleat.fixings` and `wall_cleat.fixings` (the hole-pattern ports that record the M4 hardware; they take no `load=` and no joint), allowed narrowly with `self.allow("unused-port", on=fixings, reason=...)`.
- **Edit->build cycles:** 5 after the first build (1: `unassigned-feature`, the cleat's `Datum.frame` was a local variable, read the message, assigned it to `self.plane`; 2: removed the unused ports, a Shelf `underside` I had dropped broke a `gap()` check, which named the missing port; 3: `UpperShelf` with the underside port; 4: docstring wording, dropped a check that was arithmetic on its own constants and measured the bevel instead; 5: jars placed with `joint(shelf.seat, jar.foot, offset=)` instead of `.on()`, which cleared 21 `unused-port` infos)
- **Skills the final build lists:** designing-an-object, fitting-parts, making-joints, mounting-and-bracing
- **Matches the conventional design:** partially. Carcass, dados, rebates, plywood back, flush rails in front-edge rebates, and a 45deg French cleat are all as the skills give. Short of conventional: (a) the kit's dados and rebates are through cuts, so a dado shows on each side's front edge where a maker would stop it (the language: the kit has no stopped dado); (b) the cabinet cleat is screwed through the plywood back into the top board's edge, one board, rather than also into the lower shelf (the author: a second row of screws would be conventional for a 12-jar rack); (c) no stud position was given, so the cleat is on plasterboard anchors named in the BOM, not modelled.

## Design

Intake (given or assumed) is in the part file's docstring.

Pieces (all `process = "none"`, set on `Wood` and `Jar`; the project default is the same):
- 2 sides, pine, 15 x 65 x 300mm, a 15mm skirt below the lowest shelf; carry the shelves in dados, the top, the back and the rails in rebates.
- 2 shelves, pine, 15 x 59mm deep, housed in a dado in each side (`wood.dado`); the `seat` port (`load="down"`) is where the jars stand.
- 1 top, pine, in a rebate across each side's top end (`wood.rebate`).
- 2 front rails, pine, 10 x 25mm, flush with the sides' front edges, in a rebate in each side's front edge (`wood.rebate`), glued face to face on the shelf's top (`wood.butt`, with a reason).
- 1 back, 6mm plywood, in a rebate on each side's back edge (`wood.rebate`).
- cabinet cleat strip and wall cleat strip, pine, 12mm thick, 40mm high, 280mm long, bevels 45deg; the wall strip's wall face is `load="up"`, the cabinet strip's flat face `load="down"`; no bevel is ported.
- 12 jars (bought in, material `spice_jar` at 1.05g/cm3 so each is 150g), jointed to the shelf seats, to prove the fit.

Options (in the docstring): (1) an open frame with butt-screwed joints and a dowel rail, (2) a carcass with dados and rebates, hung on a French cleat (chosen), (3) the same hung by two screws through the back. Chosen 2 because the joints are the carcass convention and a cleat spreads the 1.8kg of jars along the strip; screws through a thin back pull out of plasterboard.

Departures from a skill's convention: mounting-and-bracing's arm-length, brace, shelf-fixing and print-orientation items are for a shelf bracket or a printed part, not a pine rack hung on a cleat (marked not applicable below). The skirt below the lowest shelf is for looks (assumed).

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake list marks every line given or assumed (purpose, load, wall, material, tools, looks, sizes).
- `designing-an-object/options`: **holds**. Three options and the choice, with the reason, in the docstring.
- `designing-an-object/pieces`: **holds**. One Part per board, per cleat strip and per jar (`Side`, `Shelf`, `UpperShelf`, `Top`, `Rail`, `Back`, `WallCleat`, `CabinetCleat`, `Jar`), each with process and material (`Wood` sets `process = "none"`, `material = "pine"`; `Back` is plywood; `Jar` is `spice_jar`); `SpiceRack` is an Assembly with no body.
- `designing-an-object/loads`: **holds**. `uv run aicad inspect parts/spice_rack.py --root P` shows `low.seat` and `high.seat` load -z (down), `wall_cleat.wall` load +z (up), `cab_cleat.hanging` load -z (down). The two hole-pattern ports (`fixings`, hardware M4) take no load; the face ports at the same interface (`wall`, `hanging`) state it.
- `designing-an-object/skills-answered`: **holds**. Every item of the four skills is answered below.
- `designing-an-object/checks-pass`: **holds**. `uv run aicad build parts/spice_rack.py --root P`: ok, 96 checks passed, no warning; the two `unused-port` infos are allowed on the ports with a reason.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The Design section and the part file's docstring give the departures and the reasons.
- `fitting-parts/from-mating-part`: **holds**. Both screw patterns are `Holes(clearance(M4), ...)` (the wall strip's three wall screws, the cabinet strip's four screws into the top board); the jar shelves are sized from the jar (`span / JARS - jar_d >= 2mm`, check; `gap(jar.side, rail.inside, at_least=2mm)` for each jar). `aicad measure parts/spice_rack.py "bbox(spice_rack.wall_cleat.screws)"`: 4.8mm tall (M4 normal clearance, 4mm + 0.8).
- `fitting-parts/plug-envelope`: **not applicable**. No connector or plug.
- `fitting-parts/reach`: **holds**. No `opening-too-small` warning in the build; there is no plug.
- `fitting-parts/bearing-seat`: **not applicable**. No bearing.
- `fitting-parts/insert-boss`: **not applicable**. No heat-set insert or self-tapping boss; the screws go into pine.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit; the boards are glued in dados and rebates.
- `fitting-parts/sliding-fit`: **holds**. The only parts that drop in are the jars: the 4mm to the rail (`distance(jar_low0.side, rail_low.inside)` = 4mm) and the 3.33mm each between jars (check `six jars fit between the sides, with 2mm or more to spare each`) are `gap()` checks and `no_interference`.
- `making-joints/corner-joint`: **holds**. Every corner is a named kit joint, none a plain butt: `dado_low{l,r}`, `dado_high{l,r}` (shelves), `top_{l,r}`, `back_{l,r}`, `rail_low_{l,r}`, `rail_high_{l,r}` (rebates). The two `wood.butt` joints (`glue_low`, `glue_high`) are the rail glued flat along its length to a shelf's top (long grain to long grain, not a corner), each with a reason.
- `making-joints/plywood-corner`: **holds**. The only plywood is the 6mm back, in rebates (`back_l`, `back_r`).
- `making-joints/bottom-groove`: **not applicable**. This is a carcass with fixed shelves, not a box or drawer with a bottom; the lowest shelf is in dados (`shelf-housed`).
- `making-joints/shelf-housed`: **holds**. Both shelves in a dado in each side: `dado_lowl`, `dado_lowr`, `dado_highl`, `dado_highr` (`wood.dado`, 5mm deep, a third of 15mm).
- `making-joints/back-rebated`: **holds**. `wood.rebate(side, back_panel)` on both sides (`back_l`, `back_r`); the section `out/sec-yz_147/spice_rack-iso.png` shows the step at the back edge.
- `making-joints/depth-limit`: **holds**. The build has no `bad-joinery` error; the depths are the kit's typical (dado 5mm = t/3, rebates 7.5mm = t/2).
- `making-joints/sliding-lid`: **not applicable**. There is no lid.
- `making-joints/hinged-lid`: **not applicable**. There is no lid or hinge.
- `mounting-and-bracing/load-stated`: **holds**. See `loads` above: all four face ports that carry or are carried state `load=` in the rack's own axes (z up as mounted).
- `mounting-and-bracing/arm-under-shelf`: **holds**. The loaded ports are the shelf tops (`low.seat`, `high.seat`), flat, level, nothing but the jars (jointed to them) and the front rail's footprint stand on them; the build has no `port-obstructed` and no `load-on-brace`.
- `mounting-and-bracing/brace-below`: **not applicable**. This is a cleat-hung rack, not a braced bracket; the shelves are housed in the sides.
- `mounting-and-bracing/arm-length`: **not applicable**. No shelf bracket; the shelves are 59mm deep housed in the sides, and the 2/3 to 3/4 rule is for a bracket's arm under a shelf.
- `mounting-and-bracing/wall-fixing`: **holds**. Three 4mm screws through the wall strip (`wall_cleat.screws`, 3 holes, `bbox` z 249.6 to 254.4mm), the wall strip's top at the wall 260mm, so the top screw is within 15mm of the strip's top (check `the top wall screw is within 15mm...`, 5.6mm). Plasterboard anchors named in the docstring's BOM (3 self-drilling, 10kg or more each); no stud position was given.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. No bracket; the shelves are glued in dados.
- `mounting-and-bracing/hanging`: **holds**. A French cleat (`WallCleat`, `CabinetCleat`): the wall strip is low at the wall (28mm) and high at the front (40mm), its bevel rises 12mm over its 12mm thickness; `aicad measure parts/spice_rack.py "spice_rack.wall_cleat.strip.side[bevel].area"` = 4751.76mm2 = 12 x sqrt(2) x 280, the same for `cab_cleat` (45deg, both at (0, 38.5, 266), so the bevels coincide); `no_interference(cab_cleat, wall_cleat)` passes. The wall face is `load="up"`, the cabinet strip's flat face `load="down"`; no bevel is ported. The cabinet strip is not carried on the plywood alone: four screws pass through it and the 6mm back into the top board's back edge (check `the cabinet strip's screws land in the top board's back edge`; `bbox(spice_rack.cab_cleat.screws)` z 290.1 to 294.9, the top board z 285 to 300).
- `mounting-and-bracing/print-orientation`: **not applicable**. Nothing is printed; it is pine.

## Measurements

- 12 jars, two shelves of six: `uv run aicad inspect parts/spice_rack.py --root P` lists `jar_low0` to `jar_low5` and `jar_high0` to `jar_high5`.
- jar 45mm across, 90mm tall: `aicad measure parts/spice_rack.py "bbox(spice_rack.jar_low0)" --root P` = size (45, 45, 90)mm. `mass(spice_rack.jar_low0)` = 150.296g (about 150g, given).
- the rail along the front so jars cannot fall off: `bbox(spice_rack.rail_low)` = (305, 10, 25)mm, y from -32.5 to -22.5 (flush with the sides' front edge); `distance(spice_rack.jar_low0.side, spice_rack.rail_low.inside)` = 4mm.
- jars lift over the rail: `distance(spice_rack.jar_low0.top, spice_rack.high.underside)` = 30mm and `distance(spice_rack.jar_high0.top, spice_rack.top.underside)` = 30mm, both at least the rail's 25mm.
- the span between the sides: `distance(spice_rack.left.panel.right, spice_rack.right.panel.right)` = 290mm, six jars of 45mm at a pitch of 48.33mm.
- overall: `bbox(spice_rack)` = size (320, 77, 300)mm, 77 including the 12mm cleat behind the back. `mass(spice_rack)` = 3052g with the jars (1.8kg of them).

## Friction

- Wanted: a stopped dado, so the dado does not show at each side's front edge. Had to write: the kit's through dado. Fix: a `wood.dado(..., stopped=)` option, or say in the making-joints skill that the kit cuts through.
- Wanted: to check a 45deg bevel as a measured angle (the rise equal to the thickness). Had to write: measure the bevel face's area against 12 x sqrt(2) x 280, by hand in the report. Fix: an `angle(face_a, face_b)` measure function, or a `meeting().area` on the two bevels in `aicad measure` (the README lists `meeting` as a build-time function, but `aicad measure` says `unknown function meeting()`).
- Wanted: the cabinet strip's screws as a hole-pattern port jointed to the top board, so their position is checked by the kit rather than by arithmetic. Had to write: a `check()` that compares the screw height to the top board's height (arithmetic on parameters). Fix: a `joint` between two hole-pattern ports, or a `gap`/`fits` between a hole pattern's bbox and a board's face.
- Wanted: hole-pattern `fixings` ports that are not flagged `unused-port`. Had to write: `self.allow("unused-port", on=fixings, reason=...)`. Fix: the lint could skip a port that has `hardware=` (the skill tells you to give the port its hardware, then the info fires on exactly that port).
- Wanted: to know whether a wall cleat strip's hole belongs on `side["front"]` (so the screw head sits on the front face) or `side["wall"]`. Had to write: `Holes(...).through(self.strip.side["front"])`, reasoned from the face frames. Fix: the mounting-and-bracing example is a plate, not a cleat; a French cleat example or a worked snippet with the screws (the skill gives the profile but not the holes) would help.
- Wanted: `Jar().on(shelf.seat, offset=...)` to leave the jar's `foot` port counted as used. Had to write: `joint(shelf.seat, jar.foot, offset=...)` after 21 `unused-port` infos. Fix: the `unused-port` hint could say "use joint(a, b) instead of .on(), which doesn't use the child's port".

## Renders

- `docs/superpowers/practice/m2d/round-2/spice_rack-2/out/spice_rack-iso.png`
- `docs/superpowers/practice/m2d/round-2/spice_rack-2/out/spice_rack-front.png`
- `docs/superpowers/practice/m2d/round-2/spice_rack-2/out/sec-yz_0/spice_rack-right.png` (through the middle: rails, jars, cleat strips, back)
- `docs/superpowers/practice/m2d/round-2/spice_rack-2/out/sec-yz_147/spice_rack-iso.png` (through the right-hand side's dados and rebates)
- `docs/superpowers/practice/m2d/round-2/spice_rack-2/out/sec-xz_-27/spice_rack-iso.png` (through the front rails)
- `docs/superpowers/practice/m2d/round-2/spice_rack-2/out/sec-xz_38/spice_rack-iso.png` (through the cleat strips and the screw holes)
