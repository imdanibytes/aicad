# Tool tote (session tool_tote-2): woodwork (`process = "none"`), pine with a plywood bottom

## Result

- **Builds:** yes. `aicad build parts/tool_tote.py` ends `ok — 36 checks passed`, with no warnings and no `deprecated` diagnostic.
- **Checks passing:** 36/36. They are:
  - 15 `no_interference` pairs;
  - the two sides' length, 500 ±0.5mm, and the outside width, 250 ±0.5mm;
  - the bottom's 10mm rise above the walls' bottom edge, at least 4mm;
  - 8 `gap()` checks of the bottom's play in each groove, 0.1 to 0.25mm a face;
  - 6 `gap()` checks of the 32.5mm of wood round the handle's hole;
  - 2 checks that the dowel ends flush with the posts' outside faces;
  - the handle's bending stress under a 400N lift, at most 20MPa (this one is computed from params).
- **Tests:** `aicad test .` and `aicad test . --strict` both pass. Strict reports `0 of 21 checks never fail`.
- **Warnings:** none. Two `unused-port` infos showed up during the work; I removed the unused ports and used the others in checks.
- **Edit->build cycles:** about 16. The failures and how I found each fix:
  - A `NameError`: I had left `Cut` out of the import.
  - `no_interference(right, handle)` failed: the second `Cut` was missing.
  - `duplicate-name`: a port and a feature were both called `screws`.
  - `unused-port`, three times: the end panels' `inside` port and the walls' `end_l` and `end_r` ports. I removed the first and used the others in checks.
  - The finger-joint option was refused with `bad-joinery`, so I replaced it with a dado option.
  - The dado option failed my length check, which read the end panels. I moved it to the walls' end faces.
  - My headroom check passed at `hole_z=220mm`, which exposed that `gap()` is a 3D nearest distance. I replaced it with the post-wood checks.
  - I added the `play` param and the groove gap checks.
  - Blind dowel holes could not be assembled (see Design), so I changed to through holes.
  - A zero-length-segment sketch error appeared only in `-o` break tests.
- **Skills the final build lists:** designing-an-object, fitting-parts, making-joints, mounting-and-bracing, reviewing-a-design.
- **Matches the conventional design:** yes.
  - It is a pine open-top tote. Two sides run the full 500mm. Two 18mm end panels rise into 100mm handle posts. A 35mm dowel handle runs along the middle. The corners are rebated, glued and screwed. A plywood bottom floats in grooves in all four walls.
  - One departure comes from the guidance: the making-joints skill's example is a finger joint, but the kit refuses one against a raised post. This is the language plus the user's tools, not the author.
  - Grooves cut with only a saw and a drill are laborious. This is listed under objections.

## Design

Pieces, all `process = "none"`:

- **Front and back sides:** pine, 500 x 160 x 18. Each end is rebated 9mm to take the end panel. Each end has 3 countersunk screw clearance holes through the 9mm lip, 4.5mm, from `clearance(SCREW)`. Each has a groove for the bottom.
- **Left and right ends:** pine, 232 x 18, 160 high, rising in a 100mm neck to 330mm.
  - Each sits in the sides' rebates, glued and screwed through the lip into 3 pilot holes (2.8mm, 31mm deep) in its edges.
  - Each has a through hole for the dowel, cut from the handle itself with `Cut`, and a groove for the bottom.
- **Bottom:** 9mm plywood, 476 x 226. It sits in a groove in all four walls (6.2 deep, 9.4 wide, 10mm up), unglued, with 0.2mm of play a face.
- **Handle:** pine dowel, 35mm across and 500mm long, glued through the end panels and trimmed flush with their outside faces.
- **Bought in:** 12 x 4 x 40mm countersunk wood screws, PVA glue, a 500mm length of 35mm pine dowel, 9mm plywood, 18mm pine boards. These are listed in the docstring's bill of materials.

Options:

- **Rebated corners, chosen.**
  - `aicad compare parts/tool_tote.py --option "dado options/tote_dado.py"` gives both at 500 x 250 x 330mm. The rebate is 3409.4g and the dado 3346.1g.
  - The rebate's inside is 464mm long and the dado's is 428mm. The rebate takes a 450mm saw or level and the dado does not.
  - The dado also leaves 18mm of side sticking out past each end.
- **Dado-housed ends, modelled** in `options/tote_dado.py`, a `Tote` subclass kept out of `parts/`.
- **Finger joints, tried and refused.**
  - The kit says `bad-joinery`: a finger joint needs both boards to end level, and the end panel rises into the handle post.
  - Finger joints also need a table saw and a jig, which the user lacks.
- **Plain glued butt:** rejected, end grain does not glue.
- **Flat rail handle:** rejected. A round grip is the convention and needs no screws.

Departures from a skill's convention:

- **making-joints:** rebates in solid pine instead of the example's finger joints (reason above).
- **Handle through holes:**
  - I first made the dowel holes blind and 12mm deep. They cannot be assembled, because the posts are 464mm apart and the dowel would have to go 24mm into one hole before it could enter the other.
  - I changed to through holes with the dowel pushed in along x after glue-up.
  - Sections show the grooves in the sides open into the rebate pockets at z=14. So the build order works: glue end A and both sides into a U, slide the bottom in along x, push end B in along -x, then push the dowel through both posts.
- **fitting-parts:** the dowel's hole is the dowel's own size, a glue line rather than a sliding fit. The pilot holes are 0.7 of the screw's diameter (a woodworker's rule), not `clearance()` or `fit()`.
- **mounting-and-bracing:** nothing hangs on a wall. Its loads are the tools on the bottom, the hand on the grip and the floor under the walls.

## Check items

**designing-an-object**

- `designing-an-object/intake`: **holds**. The docstring of `parts/tool_tote.py` records purpose, load, finish, constraints, tools, process, material and fixings, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists four options. The rebate and dado were both modelled, and the choice cites `aicad compare` (3409.4g against 3346.1g, 464mm against 428mm inside).
- `designing-an-object/pieces`: **holds**. There are 6 parts (2 sides, 2 ends, bottom, handle), each with its own process and material, placed by the `Tote` assembly.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows these loads:
  - `bottom.tools` `-z` (tools press down);
  - `handle.grip` `+z` (the hand lifts);
  - `front.foot`, `back.foot`, `left.foot` and `right.foot`, each `+z` (the floor holds the tote up).
  - No `load-unsupported` or `load-unstated` warning. The screw hole patterns state no load, as the rules say.
- `designing-an-object/skills-answered`: **holds**. Every item of the five skills is answered in this report.
- `designing-an-object/checks-pass`: **holds**. `aicad review` marks it `holds`: build ok, 36 of 36 checks pass, no unallowed warning.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See Design. The screw length is the 9mm lip plus the 31mm pilot, 40mm, so a screw is at most what it clamps plus the blind hole's depth.

**fitting-parts**

- `fitting-parts/from-mating-part`: **holds**, with one caveat.
  - Clearance holes come from `clearance(SCREW)`: bbox of `tote.front.screws` is x ±243.25mm, which is 241 ±2.25, so 4.5mm.
  - The handle hole is the handle's own volume, cut with `Cut`: `tote.hole_l.removed = 17318mm³`, which is π·17.5²·18.
  - The pilot holes (`PILOT_D = 0.7 * SCREW.d`) are a rule of thumb, not from `clearance()` or `fit()`; the catalog has no wood-screw pilot.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector or plug.
- `fitting-parts/reach`: **holds**. There is no `opening-too-small` warning (`aicad review`: holds).
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no insert or boss.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit. The glued dowel has a glue line, stated in the docstring.
- `fitting-parts/sliding-fit`: **holds**. The bottom drops into the grooves with `Tote.play = 0.2mm` as a param. Eight `gap()` checks run from `bottom.underside` and `bottom.tools` to each groove's `.faces`, each limited to 0.1 to 0.25mm. `no_interference` runs between all the boards. `aicad measure "distance(tote.bottom.underside, tote.gl_left.faces)"` gives 0.2mm. Breaking it with `-o play=0.5mm` fails 8 checks.

**making-joints**

- `making-joints/corner-joint`: **holds**. Four `wood.rebate(...)` calls (`cfl`, `cfr`, `cbl`, `cbr`), each with a reason. `aicad measure "bbox(tote.cfl_front)"` gives an 18 x 9 x 160mm rebate. There is no plain butt.
- `making-joints/plywood-corner`: **not applicable**. The only plywood is the bottom, and it has no corner joint. All corners are in pine.
- `making-joints/bottom-groove`: **holds**. `wood.groove` is called on all four walls (`gf`, `gb`, `gl`, `gr`), unglued, with the reason "floats". `bbox(tote.gl_left)` is z 9.8 to 19.2mm and 6.2mm deep.
- `making-joints/shelf-housed`: **holds**. The skill meant a carcass. The tote's bottom carries the load and is housed in grooves (the same housing as a dado). It is not in an end rebate. The walls run 10mm below it: `distance(tote.bottom.underside, tote.front.foot) = 10mm`.
- `making-joints/back-rebated`: **not applicable**. There is no back panel.
- `making-joints/depth-limit`: **holds**. There is no `bad-joinery` error. The rebate is 9mm, half of 18mm, within the kit's two-thirds limit. The groove is 6mm, a third.
- `making-joints/sliding-lid`: **not applicable**. There is no lid; the top is open.
- `making-joints/hinged-lid`: **not applicable**. There is no lid.
- `making-joints/front-rail`: **not applicable**. There is no rail.

**mounting-and-bracing**

- `mounting-and-bracing/load-stated`: **holds**. Ports with loads, none misfiring: `bottom.tools` down; `handle.grip` up; the four `foot` ports up. There is no `load-unsupported` warning.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. There is no bracket, hook or shelf. There is also no `port-obstructed` or `load-on-brace` warning.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no bracket.
- `mounting-and-bracing/arm-length`: **not applicable**. There is no shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. Nothing is wall-mounted.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. There is no shelf.
- `mounting-and-bracing/hanging`: **not applicable**. There is no cabinet or rack on a wall.
- `mounting-and-bracing/print-orientation`: **not applicable**. It is not printed, and there is no `load-across-layers` warning.

**reviewing-a-design**

- `reviewing-a-design/intake`: **holds**.
  - I re-read the user's words against the docstring. The 500mm length, open top, handle along the middle, pine, a roughly 10kg load, knocked about, and a saw, drill and clamps are all in the model.
  - The assumed width, height and handle height are stated.
  - The compared alternative (a dado) is one the words leave open.
  - The only bought parts are the screws and dowel, and they are not catalog parts, so no datasheet applies.
- `reviewing-a-design/views`: **holds**. These renders were looked at, and are listed under Renders with what each shows:
  - `tote-iso.png`: the whole tote.
  - `tote-front.png`: the front view.
  - `tote-top-section-xy-80mm.png`: the corner rebates, lips and pilot holes at mid-height.
  - `tote-top-section-xy-14mm.png`: the grooves, open into the rebate pockets.
  - `tote-front-section-xz.png`: the dowel through both posts and the bottom in its grooves.
  - `tote-left-section-yz.png`: the post, hole and grooves.
  - `tote-left-section-yz-m241mm.png`: the screws and pilots through the end.
  - `tote-front-section-xz-m120mm.png`: the countersunk lip holes.
- `reviewing-a-design/sizes`: **holds**. See Measurements. Walls were measured between features:
  - The lip is `bbox(tote.cfl_front)`, 9mm.
  - Clearance holes are 6.75mm from the side's end face (250 − 243.25) and about 27mm from the rim.
  - The lowest pilot hole's top edge is 9.4mm above the groove's top (28.6 − 19.2).
  - The pilot sits 7.6mm from each of the end panel's faces.
  - The post keeps 32.5mm of wood round the dowel: `distance(tote.handle.grip, tote.left.neck_p) = 32.5mm`, and likewise `neck_m` and `crown`.
- `reviewing-a-design/evidence`: **holds**.
  - Every item above has a check by name, a measure or a render.
  - Each screw was followed end to end:
    - the countersink (head 8mm) is 1.75mm deep;
    - the 4.5mm clearance hole runs through the 9mm lip;
    - the 2.8mm pilot is 31mm deep in the end's edge, `bbox(tote.left.pilot_p)` y −116 to −85mm;
    - the 40mm screw's tip meets only wood: the lip is 9mm, the pilot is 31mm, and the groove is at z 9.8 to 19.2 while the lowest screw is at z=30.
  - One check compares params with params: the handle's stress, which uses its length and diameter. The docstring says so.
- `reviewing-a-design/break-checks`: **holds**. Broken with `-o`, and each failed as intended:
  - `play=0.5mm` fails 8 groove checks.
  - `raised=2mm` fails the rise check.
  - `length=520mm` fails the length checks.
  - `width=260mm` fails the width check.
  - `tote.handle.diameter=25mm` fails the stress check.
  - `tote.left.neck=60mm` fails 3 wood checks.
  - `tote.handle.length=496mm` and `=506mm` fail the flush checks.
  - `aicad test --strict` found no check that never fails.
  - The `no_interference` checks cannot fail by construction, because the kit cuts every overlap. They guard future edits, not today's geometry.
  - The kit's own guard fired on `-o tote.bottom.length=490mm` (`bad-joinery`, groove deeper than half).
- `reviewing-a-design/objections`: **holds**. Objections, each answered or fixed:
  - *The bottom and the dowel cannot be assembled.* I fixed the dowel by making the holes through. I showed the assembly order in the xy:14 section, as described under Design.
  - *Grooves cut with only a saw and a drill are laborious.* This is open. A groove 9mm wide and 6mm deep needs several saw cuts and a chisel in four walls. A router or plough plane is normal, and a bottom screwed up into the sides' bottom edges would be easier. I kept the groove because the making-joints skill requires it.
  - *Is a 35mm pine dowel strong enough?* The bending stress at 400N is about 11MPa, against a 20MPa allowance. The check is measured from params, and no beam analysis is in aicad.
  - *The end grain of the dowel shows on both outside faces.* This is intended: a through dowel is trimmed flush.
  - *Screws are in the end panel's edge.* They run across the grain, in the end panel's mid-plane, into the long-grain edge of a board with vertical grain.
  - *Is the tote heavy?* It is 3.4kg with a 10kg load, solid 18mm pine.
  - *Is the post's neck strong?* It keeps 32.5mm of wood each side and above the hole, and the screws plus glue carry the corner.
  - *Rebate and glue strength, pine movement and the grain direction are not modelled.* The docstring says so.

## Measurements

- **Length 500mm (given):**
  - `aicad measure parts/tool_tote.py "bbox(tote)"` gives min (-250, -125, 0) max (250, 125, 330) mm, size 500 x 250 x 330.
  - `"distance(tote.front.end_l, tote.front.end_r)"` gives 500mm.
- **Open top with a handle along the middle (given):**
  - `"bbox(tote.handle)"` gives size 500 x 35 x 35mm at (0, 0, 280), centred on y=0.
  - The handle's top is at 297.5mm and the posts reach 330mm.
- **Assumed sizes, measured:**
  - Width: `"distance(tote.front.outside, tote.back.outside)"` gives 250mm.
  - Wall height: 160mm, from `bbox(tote.left.panel)`.
  - Mass: `"mass(tote)"` gives 3409.38g.

## Friction

- Wanted: `aicad test --strict` to perturb every param. Had to write: nothing. It lists `tote.height`, `hole_z`, `raised`, `play`, `neck`, `bottom.width`, `handle.diameter` and others as "not perturbed", with no reason. I broke each by hand with `-o`. Fix: say why a param is skipped, and perturb params set through an assembly.
- Wanted: a check that the handle stands a given height above the rim. Had to write: checks that measure the wood round the hole. `gap()` and `distance()` are 3D nearest distances, so the rim's horizontal offset hid a handle that was too low; at `hole_z=220mm` the check still passed. Datums and curved faces cannot be ported for a vertical headroom either (the assembly port name collided with the datum feature, `duplicate-name`). Fix: a vertical or axis-projected `gap`, or a measurable datum plane.
- Wanted: a model-derived overall length in `checks()`. Had to write: `gap(front.end_l, front.end_r)` between the walls' end faces. `bbox()` and `mass()` exist in `measure` but not in `checks()`, so a given size is checked only through port faces. Fix: expose `bbox` and `mass` in `checks()`.
- Wanted: a wood screw in the catalog. Had to write: a custom `Bolt(..., nut_af=0*mm, nut_h=0*mm, clearances=...)` plus `[fits] clearance = "0mm"` in `project.toml`, so `clearance()` is not a printer's 0.3mm. Fix: a wood-screw entry, a pilot-hole helper, and the woodwork `[fits]` default noted in `fitting-parts`.
- Wanted: pilot holes sized from a helper. Had to write: `PILOT_D = 0.7 * SCREW.d`. `fitting-parts` says every hole comes from `clearance()`, `fit()` or `insert_hole()`, which does not cover wood. Fix: a `pilot()` helper, or a note in the skill.
- Wanted: a finger joint against a raised end panel. Had to write: a rebate, and a dado option for the comparison. The kit refuses it unless both boards end level. Fix: let the joint cut only the overlapping height, or document the limit in `making-joints`.
- Wanted: to see the order of assembly. Had to write: a section at z=14 and the order in prose. A rebate pocket that opens to the end face, and a stopped groove, cannot be told apart in the model. Fix: a way to show a part's reach path, or an assembly-order note in `reviewing-a-design`.
- Wanted: `Holes(...).through(face)` semantics. Had to write: probes with `bbox` of the feature to learn that it drills inward from the face, and that the chamfer shortens the hole's bbox. Fix: say so in `aicad help features`.
- Wanted: to measure the number of holes in a pattern. Had to write: nothing, because `tote.front.screws.count` and `pilot_p.count` are `not-measurable`; I used `inspect` ("pattern, 6 holes"). Fix: allow `.count` on a `Holes` feature.
- Wanted: `aicad review` to do something for the 35 items it marks needs-judgement. Had to write: the answers myself. Most read the same boilerplate "no machine form: answer it from the model". Fix: give a specific `look:` line, as it does for loads and the explained item.
- Wanted: `mounting-and-bracing` not to be listed for a tote. It is listed because the handle and feet state loads, and all 8 items are not applicable. Fix: list it only for a load across a face.
- Wanted: a one-line note for `making-joints/shelf-housed` on a box bottom. Had to write: my own reading, "housed in grooves, sides at least 10mm past it". The item speaks of a carcass.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/tool_tote-2/project/out/tote-iso.png`: the whole tote, with the dowel in the posts and the screws in the side's lip.
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/tool_tote-2/project/out/tote-front.png`: the front view, side wall and handle.
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/tool_tote-2/project/out/tote-top-section-xy-80mm.png`: the corners at mid-height, with the lips, rebates and pilot holes.
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/tool_tote-2/project/out/tote-top-section-xy-14mm.png`: the grooves, open into the rebate pockets.
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/tool_tote-2/project/out/tote-front-section-xz.png`: the dowel through both posts and the bottom in its grooves.
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/tool_tote-2/project/out/tote-left-section-yz.png`: the post, its hole and the grooves.
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/tool_tote-2/project/out/tote-left-section-yz-m241mm.png`: the screws and pilots through the end panel.
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/tool_tote-2/project/out/tote-front-section-xz-m120mm.png`: the countersunk screw holes through the front lip.
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/tool_tote-2/project/out/compare/compare.png`: the rebate against the dado option, side by side.

Files: the project is in `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/tool_tote-2/project/`. The main part is `parts/tool_tote.py` and the option is `options/tote_dado.py`. `project.toml` and `.gitignore` (`out/` and `.aicad/`) are in place. I created no scratch files.