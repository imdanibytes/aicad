# Tool tote (session tool_tote-2): woodwork (process none), pine

## Result

- **Builds:** yes. `aicad build parts/tool_tote.py` is ok with no diagnostics and no deprecated item. `aicad test` passes: ok, 1 part passed.
- **Checks passing:** 35/35 (all in the assembly's `checks()`):
  - 15 `no_interference` pairs.
  - Overall length: `gap(end_a.outside, end_b.outside)` is 500mm.
  - Handle centred between the side walls: 2 gaps.
  - Handle in its holes: 2 gaps to the hole walls (0.075mm).
  - Bottom in its grooves: 4 gaps (0.2mm).
  - Handle: bending stress, bearing, break-out above the hole, and hole depth.
  - Plywood bottom: bending stress.
  - Groove: lip width, and height above the walls' bottom edge.
  - Corner screws: reach, edge distance and pilot size.
  - Finger room under the handle.
- **Warnings:** none (no lint, no info line). Nothing is allowed.
- **Edit->build cycles:** 12 for the main part, plus 2 for the option file. Failures and how each was found:
  - Inline `Datum` in the handle: `unassigned-feature`. The message gave the fix.
  - Screw holes `no-effect`: a face's (u,v) offsets run from the sketch/datum origin here, not the face's centroid. I found it by measuring a scratch copy (offset (0,50) landed at z=50, which the first-pass `centroid_z` shoelace helper I had written got wrong).
  - A `NameError` from a half-removed variable.
  - Two `gap(handle.grip, side.inside)` checks failed: the nearest point is the wall's top edge (105.75mm), not a horizontal 66mm. I read the gap's measured line.
  - The remaining cycles were refinements: checks, ports, docstring, and the option hook.
  - Option file: `wood.finger_joint` was refused (`bad-joinery`, the ends are taller than the sides). I replaced it with the "ends between the sides" structure, which builds.
- **Skills the final build lists:** designing-an-object, fitting-parts, making-joints, mounting-and-bracing.
- **Matches the conventional design:** yes. The conventional design is two tapered full-width ends carrying a round handle along the middle, two low sides, a floating bottom, and saw-made rebated corners, glued and screwed. The only departures are material choices, named under Design. They are my decision as author, not a language limit.

## Design

Pieces (6 Parts, `process = "none"`, an `Assembly` places them):
- **end_a, end_b** (pine, 18 x 200 x 255mm, tapered above a 130mm shoulder to 100mm wide at the top).
  - Each has a stopped 32.15mm hole, 12mm deep, for the handle. It is sized with `fit(32mm, "close")` and is 210mm up.
  - Each has 4 screw clearance holes in the outer half.
  - Each joins the sides by a rebate in its inner half (`wood.rebate(end, side)`) plus glue and screws, and holds the bottom in a groove.
- **side_a, side_b** (pine, 18 x 120 x 482mm).
  - Each runs into the ends' rebates and has pilot holes in its end grain.
  - Each holds the bottom in a groove.
- **bottom** (plywood, 9 x 176 x 476mm). It floats, unglued, in a groove in all four walls (`wood.groove`, 0.2mm clearance), with its lower edge 10mm up.
- **handle** (beech, 32mm dowel, 488mm). It is glued in the two stopped holes. Beech is declared in `project.toml`.

Options:
- **Chosen:** rebated corners, with the ends' inner halves rebated so the ends cover the sides' end grain. This is the hand-tool corner (the user has a saw, a drill and clamps).
- **Option 2:** the ends between the sides, the sides rebated. It is in `options/tool_tote_between.py`, outside `parts/`.
  - `aicad compare parts/tool_tote.py --option "between options/tool_tote_between.py"`.
  - Result: both are 500 x 200 x 255mm, 33/33 checks, no lints. Mass is 2670.12g (chosen) against 2645.88g (option 2).
  - Option 2 leaves a 9mm sliver of each side's end grain showing outside. The chosen design covers it and keeps the sides as plain rectangles.
- **Rejected:** finger joints (the kit refuses them: ends taller than sides; also needs a jig the user lacks), butt and nail corners, a solid pine bottom, a pine dowel handle.
  - The pine dowel was worked out in the docstring: 10.6MPa at 3x10kg over a 464mm span, with no margin.
  - Beech comes to about a tenth of its rupture strength.
- **Load path:** contents on the bottom (`contents`, down), then the groove, then the walls. The walls hang from the ends by rebate, glue and screws, and the ends hold the handle, which the hand lifts (`grip`, up). Set down, the walls' bottom edges stand on the floor (`foot`, up).

Departures from a skill's convention (also in the docstring):
- The bottom is plywood and the handle beech, not pine. The user said pine for the carrier. A plywood box bottom is the skill's own convention, and a pine dowel is too weak at this span.
- The groove is 9.4mm wide in an 18mm wall, leaving 4.3mm lips. This is checked.
- The handle's hole is stopped at 2/3 of the end, not through.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake block marks every line (given) or (assumed): purpose, kind, 500mm length, pine, load of 10kg designed for 3x, size, plain, tools, fixings.
- `designing-an-object/options`: **holds**. The docstring lists 6 options and the choice. Option 2 is modelled in `options/tool_tote_between.py` and compared with `aicad compare` (mass 2670.12g against 2645.88g, same size, 33/33 checks, differences listed).
- `designing-an-object/pieces`: **holds**. 6 Parts, each with `process = "none"` and a material (pine, plywood, beech) as class attributes. `ToolTote(Assembly)` places them with `.at()`.
- `designing-an-object/loads`: **holds**, with the grip's load carried by a curved face that no lint reads. `aicad inspect` shows:
  - `end_*.foot`, `side_*.foot`: `load +z (up)`.
  - `bottom.contents`: `load down`.
  - `handle.grip`: `load up`.
  - `side_*.hang_a`, `hang_b`: `load up`, the end grain the ends' outer halves bear on.
  - `end_*.fixings`: hardware port, no load, with the face load stated on the side's `hang_*` at the same interface.
  - The build has no `load-unsupported` or `load-unstated`.
- `designing-an-object/skills-answered`: **holds**. Every item of the four skills is answered here.
- `designing-an-object/checks-pass`: **holds**. `aicad review` says "holds checks-pass: the build is ok; 35 of 35 checks pass; no unallowed warning". `aicad test` passes. There are no warnings and no allow().
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**.
  - Screws: each is 40mm = 9mm through the end's outer half + 31mm pilot depth (`SCREW_LENGTH - T / 2`), so its length is at most what it clamps plus the blind hole's depth.
  - No web is under 2mm. The thinnest are the groove lips at 4.3mm, checked in `groove: each lip...`.
  - No printed roots (not printed).
  - Departures are named in the Design section and the docstring.
- `fitting-parts/from-mating-part`: **holds**.
  - Handle hole: `fit(HANDLE_D, "close")`, measured 32.15mm against the 32mm dowel.
  - Screw holes: `clearance(SCREW)`, from the custom `Bolt` `WOOD4`, 4.5mm.
  - Pilot: `0.75 * SCREW.d`, a scaled size, not the screw's size plus a bare number.
  - Grooves: sized by `wood.groove` from the bottom plus the 0.2mm `GROOVE_CLEARANCE`.
- `fitting-parts/plug-envelope`: **not applicable**. No connector or plug.
- `fitting-parts/reach`: **holds**. `aicad review` says "holds reach: no opening-too-small".
- `fitting-parts/bearing-seat`: **not applicable**. No bearing.
- `fitting-parts/insert-boss`: **not applicable**. No insert or printed boss.
- `fitting-parts/press-stated`: **not applicable**. No press fit: the dowel is a glued close fit with 0.075mm radial room.
- `fitting-parts/sliding-fit`: **holds**.
  - The bottom drops into its grooves. The clearance is the param `GROOVE_CLEARANCE` (0.2mm). Four gaps with face ports on the bottom's edges and the grooves' floors read 0.2mm each: `distance(tool_tote.bottom.edge_b, tool_tote.floor_end_a) = 0.2mm`, likewise `edge_a`/`floor_end_b`, `edge_front`/`floor_side_a`, `edge_back`/`floor_side_b`.
  - The dowel in its holes: `distance(tool_tote.handle.grip, tool_tote.end_a.seat) = 0.075mm`, likewise `end_b.seat`.
  - `no_interference` runs on all 15 pairs.
- `making-joints/corner-joint`: **holds**. The four corners are `wood.rebate(end, side)` (`rebate_aa` ... `rebate_bb`), each with a reason. No butt.
- `making-joints/plywood-corner`: **not applicable**. The corners are pine. The plywood bottom has no corner joint, only grooves.
- `making-joints/bottom-groove`: **holds**. `wood.groove` on `end_a`, `end_b`, `side_a` and `side_b`, reason "floats in a groove, unglued". The section renders `out/tool_tote-front-section-xz.png` and `out/tool_tote-right-section-yz.png` show it.
- `making-joints/shelf-housed`: **holds**. The bottom is the only shelf-like board. It is in a groove in all four walls, and the walls run 9.8mm below it (`RAISED = 10mm`), which is the "walls past the bottom" rule.
- `making-joints/back-rebated`: **not applicable**. No carcass back.
- `making-joints/depth-limit`: **holds**. `aicad review` says "holds depth-limit: no bad-joinery". The rebate is 9mm (half), the groove 6.2mm deep (a third).
- `making-joints/sliding-lid`: **not applicable**. No lid.
- `making-joints/hinged-lid`: **not applicable**. No lid.
- `making-joints/front-rail`: **not applicable**. No rail.
- `mounting-and-bracing/load-stated`: **holds**. See `designing-an-object/loads`. The loads are stated in each part's own axes, pointing into the face, with no `load-unsupported`. The tote is free-standing, so there is no mounting to restate.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. The tote has no arm or hook. The handle is a grip bar, and no `port-obstructed` or `load-on-brace` fires.
- `mounting-and-bracing/brace-below`: **not applicable**. No bracket or brace.
- `mounting-and-bracing/arm-length`: **not applicable**. No shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. It is not wall-mounted. The screws are corner fixings.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. No shelf.
- `mounting-and-bracing/hanging`: **not applicable**. Not wall-hung.
- `mounting-and-bracing/print-orientation`: **not applicable**. Not printed. No `load-across-layers`.

## Measurements

All commands are `aicad measure parts/tool_tote.py "<expr>" --root <project>`.

- Length, about 500mm (given): `bbox(tool_tote)` gives size 500 x 200 x 255mm. `distance(tool_tote.end_a.outside, tool_tote.end_b.outside)` = 500mm.
- Width (assumed 200mm): 200mm, from `bbox(tool_tote)`.
- Side height (assumed 120mm) and thickness (assumed 18mm): `bbox(tool_tote.side_a)` = 482 x 18 x 120mm.
- Handle: `tool_tote.handle.rod.side.diameter` = 32mm. `bbox(tool_tote.handle)` = 488 x 32 x 32mm, axis at z = 210mm, on the centre line (y = 0), so "along the middle" holds.
- Handle holes: `tool_tote.end_a.hole.wall.diameter` = 32.15mm, 12mm deep.
- Bottom: `bbox(tool_tote.bottom)` = 476 x 176 x 9mm, lower face at 10mm above the floor.
- Finger room: `distance(tool_tote.handle.grip, tool_tote.side_a.rim)` = 105.754mm to the rim's edge, nearer than straight below. The straight-down clearance (210 - 16 - 120 = 74mm) is a `check()`.
- Mass: `mass(tool_tote)` = 2670.12g. `mass(tool_tote.handle)` = 282.58g.
- Corner screws line up: end_a screw `(-245.5, -91, 30)` against the side_a pilot `(-225.134, -91, 30)`, same y and z.

## Friction

- Wanted: to place a hole by its position on a tall end board's face (offset from the face's centroid, as `aicad help frames` says: "a face's frame is at the centroid of the face's area"). Had to write: absolute offsets from the datum origin, because the face of an `Extrude` drawn on `Datum.frame(normal="+x")` measured offset (0,50) at z=50, and `.start.center` reports z=115.5. I found it by measuring a scratch copy after a `no-effect` error. Fix: say which frame origin a face from a datum-drawn sketch uses, or make it match the centroid rule.
- Wanted: finger joints at the corners of a tote whose ends rise above the sides, the usual form. Had to write: a different second option (ends between the sides, rebated sides), because `wood.finger_joint` refuses boards of unequal height. Fix: let it finger the overlap only, leaving the taller board running on, as a rebate, groove and dado already can.
- Wanted: a standing board (an end in the y-z plane) with a handle dowel along x. Had to write: `Datum.frame(normal="+x")`, assigned to `self`, with the sketch drawn in (y, z). `.at()` only turns about z, and the inline-datum refusal cost a cycle. Fix: an example or a line in `help frames` for "a part that lies along x or stands in y-z".
- Wanted: `gap(handle, rim)` as the vertical finger room under the dowel. Had to write: an arithmetic `check()` (74mm), because the nearest point of a long face is its edge (105.75mm, off to the side). Fix: a `gap(..., along="z")` or a "distance straight along n" form.
- Wanted: a catalog wood screw. Had to write: a custom `Bolt(name="WOOD4", ..., nut_af=7mm, nut_h=3mm, clearances=...)`, where the nut fields mean nothing for a wood screw. Fix: `Bolt` with no nut for wood screws, or a catalog wood-screw entry.
- Wanted: the grooves' floors to measure the bottom's clearance. Had to write: guessed `self.port("floor_end_a", self.groove_end_a_end_a.faces)` in the Assembly. It works, but no skill or README says an assembly can port a cut's faces. Fix: put that sentence in `making-joints` step 5.
- Wanted: `fit(d, "close")` for a glued dowel. Had to write: guessed the kind name from `[fits] close` in the README. `fitting-parts` decisions list only "clearance" and "press" for `fit()`. Fix: list "close" in the table, with its use.
- Wanted: `mounting-and-bracing` left off a free-standing tote. It is listed because the screws' hole-pattern port and the handle's curved grip read as "load across ...", so all 8 of its items are not applicable. Fix: list it only for a load that hangs or bears on a wall, or state that a square or hand load on a free-standing object does not list it.
- Wanted: `making-joints` guidance for a handle between two ends (a dowel in stopped holes). Had to write: modelled it with `Holes` on the ends and a Part with `Datum.frame` for the dowel, with strength checks I wrote from typical beech and pine strengths. Fix: a "handles and dowels" section or example (stopped hole depth, dowel fit, a bending check).

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/tool_tote-2/project/out/tool_tote-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/tool_tote-2/project/out/tool_tote-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/tool_tote-2/project/out/tool_tote-front-section-xz.png` (handle in its holes, bottom in the end grooves)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/tool_tote-2/project/out/tool_tote-right-section-yz.png` (bottom in the side grooves, handle round in the end)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/tool_tote-2/project/out/tool_tote-top-section-xy-60mm.png` (the rebate corners)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/tool_tote-2/project/out/tool_tote-top-section-xy-30mm.png` (the screw holes through the corners)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/tool_tote-2/project/out/tool_tote-top-section-xy-15mm.png` (the bottom in its grooves)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/tool_tote-2/project/out/tool_tote-left-section-yz-m238mm.png` (the end's handle hole, the groove, the corner screws)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/tool_tote-2/project/out/compare/compare.png` (the two options side by side; `compare.md` beside it)