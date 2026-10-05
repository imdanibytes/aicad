# Tool tote (session tool_tote-1): none (woodwork), pine

## Result

- **Builds:** yes. `aicad build parts/tool_tote.py` is ok, with no error, no warning and no `deprecated` diagnostic. `aicad test` passes both part files: `tool_tote.py` 27 checks, `tool_tote_finger.py` 14.
- **Checks passing:** 27/27. They are 15 `no_interference` pairs (the five boards plus the handle) and 12 `check()`s. The `check()`s cover:
  - the length being 500mm;
  - the bottom's groove lower edge being 4mm or more above the walls' bottom edge;
  - 1mm of end play for the bottom;
  - the wall left behind the grooves;
  - screw hole inside the end's 18mm thickness;
  - the lowest screw clearing the groove;
  - the top screw 15mm or more below the rim;
  - handle 30 to 38mm;
  - handle bending stress at most half of pine's 16MPa;
  - grip room of 50mm or more;
  - 20mm or more of wood above the handle hole;
  - dowel in its hole a close fit.
- **Warnings:** none in the final build. One appeared along the way: a `seat` port (load "up") on the plywood bottom's underside gave `load-unsupported`, because the bottom floats 0.2mm in its grooves and touches nothing. I removed the port instead of allowing it. See friction.
- **Edit->build cycles:** 12. Four builds did not come out clean:
  - The finger option imported `tool_tote` with a plain import and got `import-error`. I found the fix in `examples/enclosure/parts/enclosure.py`, which writes `from parts.pcb import ...`.
  - `wood.finger_joint(side, end)` gave `bad-joinery` ("make them the same height and line up their ends") because the tote's end is taller than its side. I made option B a plain box with ends cut to the sides' height.
  - The flat end for B gave `bad-joinery` ("overlaps only 70mm of front's 140mm"), because `Sketch.rect(...).at(0, h/2).on(plane)` silently drops the `.at()`. I measured the bbox, then used `.on(plane, offset=...)`.
  - The `seat` port warning above.
  - Three more fixes were found by measuring, not by a failed build: the side's screw offsets were wrong (found with `aicad measure ...screws[0].center`), and two more were a pilot-hole refactor and the docstring.
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing. `mounting-and-bracing` is listed only because the handle ports carry a load across a curved face.
- **Matches the conventional design:** partially.
  - What matches: an open-top box with an 18mm pine carcass, tall tapered end boards, a 35mm dowel handle along the middle between them, rebated corners (glued and screwed), and a bottom floating in grooves in all four walls.
  - Short of yes, the guidance: the finger-joint comparison (option B) cannot be modelled with the tall end boards, and the kit says nothing about a taller end.
  - Short of yes, the language: aicad cannot state the bottom-in-groove load path.
  - Short of yes, the author: I used a 9mm plywood bottom, not pine (see Design).

## Design

Pieces (x along the length, y across, z up):
- `front`, `back`: 500 x 140 x 18mm pine sides (`Side`). Each is stepped 9mm on its inside face at both ends by `wood.rebate`. Each carries 6 screw clearance holes (3 per end, through the 9mm outer skin, 4.5mm from `WOOD_4`).
- `left`, `right`: 222 x 260 x 18mm pine end boards (`End`).
  - Each sits in the sides' steps, outside face flush with the side's end, glued and screwed.
  - The outline is full width to 150mm, then tapers to a 104mm top with 10mm rounded corners.
  - A 35.2mm hole is bored through each at z=217.5, from `fit(35mm, "close")`.
  - Each has pilot holes of 2.4mm (60% of the screw's 4mm thread), 26mm deep, in each long edge.
- `bottom`: 474 x 214 x 9mm plywood. It floats in a groove in all four walls (`wood.groove`, 6mm deep, 0.2mm clearance, 10mm up, 1mm of end play), unglued.
- `handle`: a 500mm pine dowel, 35mm across, glued through both end holes and flush with their outside faces.
- Not modelled: 12 x 4 x 35mm wood screws (hole-only, in the bill of materials) and PVA glue.
- All parts declare `process = "none"` and their own material.

Options:
- A, rebated corners, glued and screwed. Chosen: it suits a saw, a drill and clamps.
- B, finger joints (`parts/tool_tote_finger.py`). Not chosen: it needs a table saw and a jig, which the user has not.
- C, a plain glued butt. Rejected per `making-joints`.
- Compare run: `aicad compare --option "rebated parts/tool_tote.py -o end_top=140mm" --option "finger parts/tool_tote_finger.py"` (sheet at `out/compare/compare.md`, `compare.png`).
  - rebated: ok, 500 x 240 x 140mm, 2461.05g, 5 parts, 17/17 checks, no lints.
  - finger: ok, 500 x 240 x 140mm, 2462.77g, 5 parts, 14/14 checks, no lints.
  - The only differences are the corner, the ends' width (222 against 240) and the screw and pilot holes.
  - Both are compared as a plain box without a handle, because of the tall-end refusal.
- Other options considered: a spine board with a hand slot instead of a dowel (not modelled), and a hardwood dowel (named as an upgrade in the docstring).

Departures from a convention, all stated in the docstring:
- The bottom is plywood, not pine, though the user said pine. A solid pine bottom is either weak in bending across 214mm or swells several mm along 464mm.
- The handle is pine, not the usual hardwood dowel. The stress check keeps it under half of pine's strength.
- The grooves are cut by hand, since the user has no router. This is slow, and the docstring says so.
- The bottom's load into the grooves is stated only in the docstring, not as a port (see friction).
- The user's "about 500mm" is the sides' outside length: the sides run full length, and the ends are flush with their ends.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake block marks each line given or assumed: purpose, load, plain or fancy, length, material, tools, handle, finish.
- `designing-an-object/options`: **holds**. The docstring lists A, B and C with the choice and why. A and B are both modelled, and the numbers come from `aicad compare` (`out/compare/compare.md`).
- `designing-an-object/pieces`: **holds**. One Part per physical piece (`Side` x2, `End` x2, `Bottom`, `Handle`), each with its own process and material (`inspect`: process none (own); pine or plywood (own)). `Tote(Assembly)` places them with `.at()`.
- `designing-an-object/loads`: **holds**, except the groove interface (see friction). `aicad inspect` shows:
  - `tote.left.handle_hole` and `tote.right.handle_hole` (curved wall, +z up);
  - `tote.handle.grip` (+z up);
  - `tote.bottom.tools` (payload, -z down);
  - `tote.front.foot`, `tote.back.foot`, `tote.left.foot` and `tote.right.foot` (+z up, the floor).
  - There is no `load-unsupported` or `load-unstated` warning. `aicad review` agrees: no load-unsupported, no load-unstated, every placed part states a load on a port.
- `designing-an-object/skills-answered`: **holds**. This section answers every item of all three skills.
- `designing-an-object/checks-pass`: **holds**. `aicad review` says 27 of 27 checks pass and no unallowed warning. `aicad test` passes both files.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The departures are in the docstring and in Design above. For the review's screw item: the screw is 35mm, the skin it clamps is 9mm, and the pilot is 26mm deep, so 35 is at most 9 + 26. There are no webs under 2mm. The only wood step is the 9mm skin. Wood has no fillet roots to name.
- `making-joints/corner-joint`: **holds**. Four `wood.rebate` calls (`rebate_fl`, `rebate_fr`, `rebate_bl`, `rebate_br`), each with a reason, and no butt. `aicad inspect` lists the four. Section `out/tote-top-section-xy-70mm.png` shows the end sitting in the step and the screw through the skin.
- `making-joints/plywood-corner`: **not applicable**. No plywood corner: the corners are pine, and the plywood bottom only sits in grooves.
- `making-joints/bottom-groove`: **holds**. `wood.groove` on all four walls (`groove_front`, `groove_back`, `groove_left`, `groove_right`). The bottom is unglued; the reason string and docstring say so. `out/tote-left-section-yz.png` shows it in both side grooves, and `out/tote-front-section-xz.png` in both end grooves.
- `making-joints/shelf-housed`: **not applicable**. There is no fixed shelf. The bottom is a floating panel carried in grooves in four walls (the bottom-groove item), not a shelf in sides.
- `making-joints/back-rebated`: **not applicable**. It is not a carcass: there is no back panel.
- `making-joints/depth-limit`: **holds**. There is no `bad-joinery` error. `aicad review` says holds. The check `the bottom's grooves leave 12mm of wall behind them` shows the 6mm groove is a third of an 18mm board.
- `making-joints/sliding-lid`: **not applicable**. The tote is open-top, with no lid.
- `making-joints/hinged-lid`: **not applicable**. There is no lid or hinge.
- `making-joints/front-rail`: **not applicable**. There is no rail or shelf item.
- `mounting-and-bracing/load-stated`: **holds**. Every carrying or carried interface states `load=` in its part's own axes, pointing into the face:
  - the handle's `grip` is "up" and the end boards' `handle_hole` is "up";
  - the bottom's `tools` is "down";
  - the sides' and ends' `foot` ports are "up".
  - No `load-unsupported` warning (`aicad review`). The groove interface, where the bottom bears on the groove lips, has no port, because stating one raised `load-unsupported`. It is described in the docstring.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. There is no arm or shelf. `aicad review` shows no `port-obstructed` and no `load-on-brace`.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no bracket or brace. The end boards are the structure.
- `mounting-and-bracing/arm-length`: **not applicable**. It is not a shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. Nothing is wall-mounted.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. There is no shelf bracket.
- `mounting-and-bracing/hanging`: **not applicable**. It is a hand-carried box, with no cabinet or cleat.
- `mounting-and-bracing/print-orientation`: **not applicable**. It is made from wood (process none), not printed. `aicad review` shows no `load-across-layers`.

## Measurements

- The outside length is about 500mm:
  - `aicad measure parts/tool_tote.py "bbox(tote)"`: size (500mm, 240mm, 260mm).
  - `aicad measure parts/tool_tote.py "bbox(tote.front)"`: size (500mm, 18mm, 140mm).
- The handle runs along the middle, 500mm long, 35mm round:
  - `"bbox(tote.handle)"`: size (500, 35, 35)mm, at (0, 0, 217.5), so it is centred across y.
  - `"tote.left.hole.side.diameter"`: 35.2mm, a close fit.
- The tote carries about 10kg:
  - `"mass(tote)"`: 3105.09g empty.
  - The handle check passes: `check("the handle's bending stress, 20kg lifted at its middle ...")` gives 5.4MPa against the 8MPa limit.
  - `"mass(tote.handle)"`: 264.58g.
- Grip room: `"bbox(tote.handle)"` has min z 200, and `"bbox(tote.front)"` has max z 140, so there are 60mm of finger room.
- The bottom sits in the grooves: `"bbox(tote.bottom)"` is min (-237, -107, 10), max (237, 107, 19)mm. The walls' inside faces are at x=±232 and y=±102, so it reaches 5mm into each 6mm groove.
- Corner screw holes sit on the pilots:
  - `"tote.front.screws[0].center"` is (-241, -115.5, 30)mm, and `[1]` and `[2]` are at z=70 and z=110.
  - `"bbox(tote.left.pilots[0])"` is min (-242.2, 85, 28.8), max (-239.8, 111, 111.2)mm, so the pilot is 26mm deep from y=111 and lines up with the hole at x=-241.

## Friction

- Wanted: `wood.finger_joint(side, end)` where the end board is taller than the side, as in any tote or toolbox. Had to write: option B as a plain box with ends cut to the sides' height and no handle. Fix: let `finger_joint` take a taller board and cut only the overlap, or say in `making-joints` that it needs equal heights and show a taller-end workaround.
- Wanted: to state the bottom's load into its grooves as a loaded face. Had to write: a docstring sentence, with no port. A `seat` port on the bottom's underside gave `load-unsupported` (the 0.2mm groove clearance means nothing touches within 0.01mm), and aicad cannot port the groove's lower lip on an assembly cut. Fix: a way to port a cut's face (`groove_front_front.faces`) as a bearing face, or have `load-unsupported` treat a groove's lip as bearing.
- Wanted: `Sketch.rect(...).at(u, v).on(plane)` to place a rectangle off a plane's origin. Had to write: `.on(plane, offset=(u, v))`, because `.on()` silently drops a prior `.at()`. It cost a failed build and a bbox hunt. Fix: refuse `.at()` before `.on()`, or document it in `aicad help features` under Placement.
- Wanted: to import another part file in the project (option B subclassing the tote). Had to write: `from parts.tool_tote import Tote`, which I found only by reading the enclosure example. The README says "plain imports between files" without the form. Fix: show `from parts.x import Y` in the README's Project section.
- Wanted: a wood-screw entry in the catalog (`aicad catalog "wood screw"` finds nothing), and a clear statement of how `[fits] clearance` interacts with a custom `Bolt(clearances=...)`. Had to write: a custom `WOOD_4 = Bolt(...)` and `clearance = "0mm"` in `project.toml`, then measured `screws[0]` (4.5mm) to confirm. Fix: say in `fitting-parts` whether `clearance(custom)` adds the project allowance, and add a wood-screw sizes table.
- Wanted: to place a hole pattern by absolute height on a face whose centroid I did not know. Had to write: offsets from the face centroid (`shoulder/2`) plus a measurement to verify. My first version put the side screws at z=40/70/100, not 30/70/110, because I mixed up an offset and an absolute height. Fix: `Holes(at=...)` could accept an absolute `Datum.frame` point, as `Extrude(cut=True)` does.
- `aicad review` prints "no machine form" for most items, so it adds little for wood designs. Its "explained" hint (screw length against clamp plus blind depth) assumes bolts, and its wording did not obviously apply to wood screws.
- The kit's finger joint, rebate and groove all read a board's thickness as its smallest extent. This worked for the 18mm boards but would be surprising for a thin tall end. The docs do say this in `making-joints` step 4.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/tool_tote-1/project/out/tote-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/tool_tote-1/project/out/tote-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/tool_tote-1/project/out/tote-left.png`
- Corner joint, through the screws and pilot holes: `.../out/tote-top-section-xy-70mm.png` and `.../out/tote-top-section-xy-30mm.png`
- Bottom in the side grooves, and the handle through the end boards: `.../out/tote-left-section-yz.png`, `.../out/tote-front-section-yz.png`
- Bottom in the end grooves, and the dowel through both end holes: `.../out/tote-front-section-xz.png`, `.../out/tote-iso-section-xz.png`
- Through the corner screws seen from the end: `.../out/tote-left-section-yz-240mm.png`
- The compare sheet (rebated against finger): `.../out/compare/compare.png` and `.../out/compare/compare.md`

The project files are `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/tool_tote-1/project/parts/tool_tote.py`, `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/tool_tote-1/project/parts/tool_tote_finger.py` and `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/tool_tote-1/project/project.toml`.