# Tool tote (session tool_tote-2): woodwork (process none), pine

## Result

- **Builds:** yes. `aicad build parts/tool_tote.py` prints "ok — 23 checks passed". There is no error and no `deprecated` diagnostic (grep count 0).
- **Checks passing:** 23/23. Fifteen are `no_interference` between every pair of the 6 parts. The other 8 are in the list below, and each is computed from the model's numbers.
  - The grip is 30 to 38mm across.
  - The fingers have 50mm or more under the handle.
  - The handle's bending stress under 10kg x 3 stays within pine's allowable.
  - The end keeps 25mm of wood each side of the handle hole.
  - The end keeps 20mm of wood above the handle hole.
  - The handle is glued in 12mm or more, leaving 5mm or more of the end face.
  - The grooves' lower edge is 4mm or more above the walls' bottom edge.
  - The bottom's sag stays within 1.7mm per metre of span.
  - `aicad test` on the project: "ok — 1 part passed".
- **Warnings:** none. No `allow()` was needed.
- **Edit->build cycles:** 7 on the main part, plus 3 on the option file.
  - Cycle 1: 6 `no_interference` failures, the expected ones, since the grooves and handle holes were not cut yet. I found the fix from the build's own overlap volumes.
  - Cycle 2: grooves and handle `Cut`s added. Passed.
  - Cycle 3: ports and loads added. This listed `mounting-and-bracing`.
  - Cycle 4: `TypeError: Quantity ** int`. I switched the stress and sag arithmetic to plain mm floats via `d / mm`.
  - Cycle 5: "cannot multiply 78mm by 80mm". I rewrote `width_at` as `a * (b / c)`, as the error message suggested.
  - Cycle 6: passed.
  - Cycle 7: docstring edit with the compare numbers. Passed.
  - Option file:
    - `wood.finger_joint` was refused with `bad-joinery`, because the ends are taller than the sides.
    - `slabs(along="edge")` was refused (`bad-feature-args`: no corner edge), so I used `along="+z"`.
    - The third build passed.
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing.
- **Matches the conventional design:** yes. The conventional tote has two low sides, two tall shaped ends and a round dowel handle between the ends, with glued and pinned corners and a bottom floating in grooves. Two points differ.
  - The corners are rebates, not fingers. This is because the user has only a saw, a drill and clamps. The author chose it.
  - The handle is a pine dowel. A hardwood dowel is more usual, but the user said pine. I went to 35mm so pine passes the stress check.

## Design

Pieces: 6 `Part`s, each `process = "none"`, `material = "pine"`, placed by the `Tote` assembly.
- **2 sides** (12 x 140 x 500mm). Each is `a` in `wood.rebate(side, end)`, stepped 6mm deep over 18mm of its length. Glued and pinned to the ends.
- **2 ends** (18 x 188 x 260mm). A path-sketch profile: 188 wide to a 140 shoulder, then tapering to 110 wide at the top with 15mm rounded corners. Each sits in the sides' steps. Each has a blind 35mm hole, 12mm deep, made by `Cut(end, by=handle)`.
- **1 bottom** (12 x 182 x 474mm). It floats in `wood.groove` in all four walls, 10mm up from the bottom edges, unglued. It reaches 3mm into each side groove and 5mm into each end groove. That is 1mm short of the groove depth, because pine moves. Clearance is 0.2mm.
- **1 handle**: a 35mm dowel, 488mm long, 220mm above the floor, glued 12mm into each end. Its axis is along x, centred.

Bill of materials (in the docstring):
- PVA glue.
- 16 x 1.6 x 30mm brads (4 a corner).
- A 35mm spade or Forstner bit for the dowel holes.
- A chisel is assumed.

Loads: `foot` ports with `load="up"` on the sides' and ends' bottom edges. A `grip` port with `load="up"` on the handle. There are no lints.

Options:
1. Rebated corners, grooved bottom, dowel handle. **Chosen.**
2. Finger-jointed corners, modelled in `options/finger_tote.py` (kept out of `parts/`).
   - `aicad compare parts/tool_tote.py --option "finger options/finger_tote.py"`: both options build with 23/23 checks, no lints, 6 parts, 500 x 200 x 260mm.
   - Mass is 2546.73g for the rebated tote and 2561.09g for the finger one.
   - The differences are the four corners and the ends' width (188 vs 200mm).
   - The kit's `wood.finger_joint` refuses boards that do not end level, and the ends stand taller than the sides. The option writes the fingers out with `meeting()` slabs and `Cut`.
   - I chose rebates for four cuts against about 48 fingers by hand saw, and because both carry the load the same way.
3. A butt corner: rejected, because end grain does not glue.
4. A sawn handle board or a centre divider with a hand slot: rejected, because a drilled dowel suits the user's tools.

Departures:
- `making-joints` treats a bottom that carries the load as a fixed shelf in a dado. Here the bottom is a box bottom in four grooves, per the box rule, with 10mm of side below it, which matches the skill's 10mm skirt.
- The corners are glued and pinned, not screwed through the 6mm rebate tongue. Brads are named in the bill of materials and have no holes to model.
- `mounting-and-bracing` is listed only because the handle's `grip` is loaded across its face. The bracket items do not apply.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake block marks each line given or assumed: purpose, load, plain or fancy, sizes, process and material, tools, fixings.
- `designing-an-object/options`: **holds**. The docstring lists 4 options, the one chosen, and why, citing the `aicad compare` numbers above. Both plausible corner structures are modelled (`parts/tool_tote.py` and `options/finger_tote.py`).
- `designing-an-object/pieces`: **holds**. 6 `Part`s, each with `process = "none"` and `material = "pine"`, placed by the `Tote` assembly (`aicad build` tree).
- `designing-an-object/loads`: **holds**. `aicad inspect` shows `tote.front.foot`, `tote.back.foot`, `tote.left.foot` and `tote.right.foot` with load +z (up), and `tote.handle.grip` with load +z (up). The build has no `load-unsupported` warning. The bottom is raised and has no port.
- `designing-an-object/skills-answered`: **holds**. All three skills' items are answered in this section.
- `designing-an-object/checks-pass`: **holds**. `aicad build` gives "ok — 23 checks passed" with 0 warnings. `aicad test` passes.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The docstring's "Departures" paragraph and the Design section above.
- `making-joints/corner-joint`: **holds**. Four `wood.rebate(side, end)` joints (`r_fl`, `r_fr`, `r_bl`, `r_br`), each with a reason. There is no butt.
- `making-joints/plywood-corner`: **not applicable**. All parts are solid pine, with no plywood.
- `making-joints/bottom-groove`: **holds**. `g_front`, `g_back`, `g_left` and `g_right` are `wood.groove(wall, bottom, clearance=0.2mm, reason="...unglued")`. `aicad render parts/tool_tote.py --views iso --section yz:0` shows the bottom in the side grooves (`out/tote-iso-section-yz.png`). `out/tote-iso-section-xz.png` shows the end grooves.
- `making-joints/shelf-housed`: **not applicable**. There is no fixed shelf or carcass. The loaded bottom is a box bottom in four grooves, per `bottom-groove`, with the sides 10mm past it below. This departure is stated above.
- `making-joints/back-rebated`: **not applicable**. There is no carcass back.
- `making-joints/depth-limit`: **holds**. There is no `bad-joinery` error. Measured: `bbox(tote.front.cut_by[g_front_meeting])` is 3.2mm deep (side 12mm, limit 6). `bbox(tote.left.cut_by[g_left_meeting])` is 5.2mm deep (end 18mm, limit 9). `bbox(tote.front.cut_by[r_fl_meeting])` is a 6mm-deep rebate (limit two thirds of 12, which is 8).
- `making-joints/sliding-lid`: **not applicable**. There is no lid.
- `making-joints/hinged-lid`: **not applicable**. There is no lid.
- `making-joints/front-rail`: **not applicable**. There is no rail or shelf.
- `mounting-and-bracing/load-stated`: **holds**. Every carrying port states `load=`: `foot` "up" on the bottom edges, `grip` "up" on the handle (the hand lifts from underneath). There is no `load-unsupported` warning. The tote is free-standing, so it has no wall face.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. There is no bracket, hook or arm. The handle's `grip` is a round bar, and nothing stands on it.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no brace.
- `mounting-and-bracing/arm-length`: **not applicable**. There is no shelf or arm.
- `mounting-and-bracing/wall-fixing`: **not applicable**. The tote is carried, not wall-mounted.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. There is no shelf.
- `mounting-and-bracing/hanging`: **not applicable**. There is no wall-hung cabinet or cleat.
- `mounting-and-bracing/print-orientation`: **not applicable**. The process is none, not FDM.

## Measurements

- Length about 500mm (given):
  - `aicad measure parts/tool_tote.py "bbox(tote)"` gives size (500mm, 200mm, 260mm), min (-250, -100, 0), max (250, 100, 260).
  - `bbox(tote.front)` gives 500 x 12 x 140.
- Load about 10kg: `mass(tote)` gives 2546.73g, so the empty tote is about 2.5kg.
- Handle: `bbox(tote.handle)` is 488 x 35 x 35, at z 202.5 to 237.5. The sides are 140mm high, so the fingers have 62.5mm under the handle.
- Handle hole in the end: `bbox(tote.h_left.cut_by[handle])` gives a 12 x 35 x 35 blind hole, from x -244 to -232 in the 18mm end.
- Bottom: `bbox(tote.bottom)` gives 474 x 182 x 12, at z 10 to 22.

## Friction

- Wanted: a finger-jointed corner between a side and a taller end panel (`wood.finger_joint(side, end)`), to model option 2 in one call. Had to write: the fingers out by hand with `meeting(...).slabs(along="+z")` and two `Cut`s. Fix: let `finger_joint` accept boards that differ in height (cut along the shared overlap), or say in the skill that tall ends need a hand-written joint.
- Wanted: `meeting(...).slabs(along="edge")` to work on the finger corner. It was refused ("front and left do not meet at a corner"), because the ends are taller. Had to write: `along="+z"`. Fix: make `along="edge"` use the overlap's edge, or have the error say that corner means equal heights.
- Wanted: `**` on lengths for stress and sag arithmetic in `checks()`. Had to write: `d / mm` to get plain floats first. `Quantity ** int` and length x length are both refused, with only a hint in the second error. Fix: the README or the `making-joints` skill could show one worked `check()` that does beam arithmetic.
- Wanted: to measure a groove or rebate depth by path. `tote.g_front.cut_by[bottom]` and `tote.g_front.removed` are unknown-path. Had to write: `tote.front.cut_by[g_front_meeting]` and `tote.g_front_front.removed`, found through the error's "did you mean" list. Fix: the `making-joints` skill's "Measure a mortise" tip covers only hinges. A sentence on measuring a groove or rebate would have helped.
- Wanted: a wood screw and brad in the catalog. Had to write: the corners are glued and pinned, and the brads are only named in the bill of materials. Fix: a catalog entry or a skill example for a pinned rebate, as `fitting-parts` and `mounting-and-bracing` already note it is missing (M7a).
- Wanted: a made-up dowel pivot or round-bar-in-end-hole idiom in `making-joints`. Had to write: `Cut(end, by=handle)`, taken from the README's `Cut(target, by=tool)`. Fix: add a dowel-in-blind-hole line to `making-joints/decisions.md`.
- Wanted: a hand-feel standard for a grip, a handle stress allowable for pine, and dynamic-load factors. Had to write: values labelled assumed or typical in the docstring (30 to 38mm grip, 50mm finger room, 10N/mm2 allowable, a factor of 3). Fix: put them in the `making-joints` numbers table, with sources.
- Wanted: the skill lists to say whether a handle's `grip` load triggers `mounting-and-bracing`. The build listed it for the handle port, but every bracket item is not applicable. Fix: say so in that skill's description, or make the lint skip free-standing, carried-by-hand objects.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/tool_tote-2/project/out/tote-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/tool_tote-2/project/out/tote-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/tool_tote-2/project/out/tote-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/tool_tote-2/project/out/tote-iso-section-xz.png` (the handle in both ends, and the grooves in the ends)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/tool_tote-2/project/out/tote-iso-section-yz.png` (the bottom in the side grooves)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/tool_tote-2/project/out/tote-iso-section-yz-m241mm.png` (the blind handle hole in the end)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/tool_tote-2/project/out/tote-iso-section-xy-70mm.png` and `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/tool_tote-2/project/out/tote-top-section-xy-70mm.png` (the four rebated corners)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/tool_tote-2/project/out/tote-iso-section-xy-220mm.png` (through the handle's height)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/tool_tote-2/project/out/compare/compare.png` and `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/tool_tote-2/project/out/compare/compare.md` (the rebated and finger options side by side)