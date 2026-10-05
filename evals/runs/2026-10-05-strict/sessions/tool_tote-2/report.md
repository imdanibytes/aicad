# Tool tote (session tool_tote-2): none (hand-built furniture), pine

## Result

- **Builds:** yes. Everything is in `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/tool_tote-2/project`, and `aicad test` passes.
- **Checks passing:** 28/28 on the main part: 15 `no_interference` pairs, 4 `gap()` checks on the bottom's grooves, 2 on the handle's holes, and 7 `check()`s (length, hand room, grip length, handle stress, bottom stress, wood round the hole, groove height). `aicad test --strict` reports 0 of 13 never-fail checks.
- **Warnings:** none. The final build has no `deprecated` diagnostic and no lint. `options/tool_tote_finger.py` (outside `parts/`) also builds clean, 28/28.
- **Edit->build cycles:** about 9 on the main part, plus 3 on the option file.
  - `no-effect` on the handle's hole: `Extrude(cut=True)` runs against the plane's n. The error message said so, and I put the sketch on a datum at the far face.
  - Two `gap()` checks failed with "declare a port on the child for this face". The message said so, and I added a `socket` port on the end.
  - `check-never-fails` in `--strict`, on the groove-edge check. I tightened it to a limit that matters (the wood under the groove is as tall as the groove is deep).
  - The finger-joint option was refused twice: `bad-joinery` (the end rises past the corner), then `bad-feature-args` for `slabs(along="edge")` ("give an axis"). I wrote the joint out with `along="+z"`.
- **Skills the final build lists:** designing-an-object, fitting-parts, making-joints, mounting-and-bracing.
- **Matches the conventional design:** yes. It has two plain sides and two shaped ends that rise to a round dowel handle along the middle, a floating bottom, rebated corners, and glue plus screws. Two things are not expressible:
  - `wood.finger_joint` refuses an end that rises past the corner (the language), so the option is a hand-written joint.
  - A chisel and mallet are assumed on top of the user's saw, drill and clamps (the author).

## Design

**Pieces** (each `process = "none"`, `material = "pine"`):
- **2 x Side** (500 x 150 x 18mm): rebated at each end, with 4 countersunk screw holes (4.5mm, from a custom 4x40 `Bolt` and `clearance()`), grooved for the bottom.
- **2 x End** (182mm wide at the base, 260mm tall, 18mm thick): shoulders rise to a 90mm neck with a round crown. It has a 32.2mm handle hole (`fit(32mm, "clearance")`), 3mm screw pilots in both vertical edges, and a groove for the bottom. It sits in the side's rebate, glued and screwed.
- **1 x Handle** (32mm dowel, 500mm): glued through both ends' holes, flush with their outside faces (0.1mm clearance per side for glue).
- **1 x Bottom** (475.6 x 174 x 9mm): floats unglued in a groove in all four walls.

**Options.** I compared them with `aicad compare parts/tool_tote.py options/tool_tote_finger.py`:
1. **Rebated corners, glued and screwed (chosen).** 2756g, 500 x 200 x 260mm, 28/28 checks.
2. **Finger-jointed corners.** 2764.6g, the same size, 28/28 checks. It needs a table saw and jig, which the user lacks. The ends run the full 200mm, and there are no screws.
3. **Centre divider with a hand hole, and a nailed bottom.** Both rejected in the docstring without being modelled. The divider splits the 500mm length, and nails would pull out under 10kg.

**Departures from a skill's convention:**
- **Bottom floats with 1mm of room (making-joints, bottom-groove).** I gave it 1mm on every face of the side grooves, the only way to get floor play. The bottom's grain runs along x, so it swells across 174mm. The end grooves have 0.2mm.
- **Most of mounting-and-bracing does not apply.** It was listed because two ports state a load, but the tote is a hand-carried, free-standing object with no wall and no shelf.
- **A wood screw is a custom `Bolt`.** The catalog has no wood screws, so I used 4 x 40 with `SCREW_L = 40mm` as a constant.

## Check items

- `designing-an-object/intake`: **holds.** The docstring has an `Intake:` block with purpose, load, plain or fancy, and constraints, each marked given or assumed.
- `designing-an-object/options`: **holds.** The docstring lists four options. The two plausible structures (rebate, finger) are both modelled, and the why cites `aicad compare`: 2756g vs 2764.6g, both 500 x 200 x 260mm and 28/28, differing only in the corner joint and the screws.
- `designing-an-object/pieces`: **holds.** There are 6 Parts and one Assembly (`ToolTote`), each with its process and material; `aicad build` lists them.
- `designing-an-object/loads`: **holds.** `aicad inspect` shows `handle.grip` with load +z (up) and `bottom.tools` with load -z (down). The build has no `load-unsupported`, `load-on-brace` or `port-obstructed`. The screw hole patterns carry `hardware=` and no load. The tote is free-standing, so no floor load is stated.
- `designing-an-object/skills-answered`: **holds.** All four skills' items are answered in this section.
- `designing-an-object/checks-pass`: **holds.** `aicad build` reports "ok — 28 checks passed" with no warnings, and `aicad test` reports 1 part passed.
- `designing-an-object/measured`: **holds.** The tote is 500mm long, measured below.
- `designing-an-object/explained`: **holds.** See the departures under Design and in the docstring.
- `fitting-parts/from-mating-part`: **holds.**
  - The screw clearance holes are `clearance(SCREW)`, measured `front.screw_holes.wall.diameter` = 4.5mm.
  - The screw pilots are 0.75 x the screw's `d`, measured `end_l.pilot_r.wall.diameter` = 3mm.
  - The handle hole is `fit(handle_d, "clearance")`, measured `end_l.hole.side.diameter` = 32.2mm against a 32mm dowel.
- `fitting-parts/plug-envelope`: **not applicable.** There is no connector or plug.
- `fitting-parts/reach`: **holds.** There is no `opening-too-small` in the build.
- `fitting-parts/bearing-seat`: **not applicable.** There is no bearing.
- `fitting-parts/insert-boss`: **not applicable.** There is no heat-set insert or boss. The screws go into pilot holes in solid pine.
- `fitting-parts/press-stated`: **not applicable.** There is no press fit. The dowel is a glued clearance fit, 0.1mm per side, measured by `gap(handle.grip, end_l.socket)`.
- `fitting-parts/sliding-fit`: **holds.**
  - The bottom drops into its grooves with `play` (1mm) as a param. The four `gap()` checks cover the side grooves at 0.5 to 1.5mm and the end grooves at 0.1 to 0.3mm.
  - Measured: `distance(tool_tote.bottom.edge_f, tool_tote.g_f_front.faces)` = 1mm, and `edge_l` to `g_l_end_l` = 0.2mm.
  - `no_interference` runs between all 15 part pairs.
- `making-joints/corner-joint`: **holds.** All four corners are `wood.rebate` (`r_fl`, `r_fr`, `r_bl`, `r_br`) with a reason. There is no butt.
- `making-joints/plywood-corner`: **not applicable.** Every part is solid pine.
- `making-joints/bottom-groove`: **holds.** `wood.groove` is cut in all four walls (`g_f`, `g_b`, `g_l`, `g_r`) with the reason "floats in a groove, unglued". The bottom is unglued (the docstring notes that glue is not modelled).
- `making-joints/shelf-housed`: **not applicable.** There are no shelves. The bottom is a floating panel in a groove, not a carcass shelf.
- `making-joints/back-rebated`: **not applicable.** It is not a carcass and has no back.
- `making-joints/depth-limit`: **holds.** The build has no `bad-joinery`. Measured: `bbox(tool_tote.r_fl_front)` is 9mm deep (half of 18mm). `bbox(tool_tote.g_f_front)` is 6mm deep (a third), and the end groove is also 6mm.
- `making-joints/sliding-lid`: **not applicable.** There is no lid.
- `making-joints/hinged-lid`: **not applicable.** There is no lid.
- `making-joints/front-rail`: **not applicable.** There is no rail or shelf.
- `mounting-and-bracing/load-stated`: **holds.** `handle.grip` is load="up" (the hand's force into the dowel). `bottom.tools` is load="down" (the tools on the top face, a payload). Both are shown by `aicad inspect`, and there is no `load-unsupported`.
- `mounting-and-bracing/arm-under-shelf`: **not applicable.** It is not a bracket or hook.
- `mounting-and-bracing/brace-below`: **not applicable.** There is no brace.
- `mounting-and-bracing/arm-length`: **not applicable.** There is no shelf or bracket arm.
- `mounting-and-bracing/wall-fixing`: **not applicable.** It is not wall-mounted.
- `mounting-and-bracing/shelf-fixing`: **not applicable.** There is no shelf.
- `mounting-and-bracing/hanging`: **not applicable.** There is no cabinet or cleat.
- `mounting-and-bracing/print-orientation`: **not applicable.** It is not printed.

## Measurements

- **Length, 500mm (given).** `aicad measure parts/tool_tote.py "bbox(tool_tote)" --root <project>` gives min (-250, -100, 0), max (250, 100, 260), size 500 x 200 x 260mm. `bbox(tool_tote.handle)` is 500mm long, and `bbox(tool_tote.front)` is 500mm.
- **Check against the given length.** The check `about 500mm long: within 5% of the given 500mm` passes.
- **Other measured values**, all assumed except the length:
  - Handle: 32mm diameter, axis at z=215, underside at z=199, which is 49mm above the sides' top at 150mm.
  - Bottom: 475.6 x 174 x 9mm at z 7 to 16, with its groove's lower edge at 6mm.
  - Mass: 2756g for the whole tote, 221g for the handle.

## Friction

- Wanted: a finger-jointed corner on a side and an end that rises into a handle post. Had to write: `meeting()` plus `m.slabs(along="+z", odd=True)` with two `Cut`s, because `wood.finger_joint` refuses a board that runs past the corner. Also, `slabs(along="edge")` said "not a corner" when I first tried it. Fix: let `finger_joint` accept an end that rises above the corner (cut only the overlap), and add a finger-joint-with-a-tall-end example. `aicad compare` also lists the hand-written joint as "none".
- Wanted: the bottom to stop short of a deeper groove floor, so it has movement room across its grain. Had to write: a 1mm `clearance=` on the side grooves, which also loosens the bottom's faces by 1mm. Fix: let `wood.groove` take a separate floor allowance, or say in `making-joints` that the groove's depth is the bottom's reach plus the clearance.
- Wanted: a hole cut through an end from the sketch's start face. Had to write: a second `Datum.frame(at=(T,0,0), normal="+x")` at the far face, because `Extrude(cut=True)` runs against n. The `no-effect` message was clear, but neither the README nor `help frames` mentions the cut's direction. Fix: one line in the README's Modelling section, and a note that `Datum.frame(normal="+x")` gives u=+y, v=+z.
- Wanted: `gap(self.handle.grip, end.hole.side)` in the assembly's `checks()`. Had to write: a `socket` port on `End`. The error explained why, but a feature path of a child is refused. Fix: allow a child's feature path in `gap()`, or show the pattern in the README.
- Wanted: a plain wood screw (`Bolt` with a length). Had to write: a custom `Bolt` with made-up nut dimensions and a separate `SCREW_L`. Fix: add wood screws to the catalog, or make the nut fields optional and add `length`.
- Wanted: no loads or stress library. Had to write: bending stress by hand in `checks()` (point load at mid-span, N and mm) with a "typical" allowable stress (C24, safety factor 3). Fix: a `beam()` helper, or a strength note in `numbers.md`.
- Wanted: check names with the computed stress in them. Had to write: constant names, because the strict rebuilds change the name. Fix: say in `--strict`'s help that check names must be constant.
- Wanted: `load="up"` on the handle checked by a lint. Had to write: it on the dowel's curved side, which the lints do not read ("a curved face is not read"), so the load is stated but not verified. Fix: let a cylinder's side carry a direction the lints read, or say the lints skip it.
- Wanted: skills for a hand-carried object. Had to write: n/a for most items. `mounting-and-bracing` was listed only because two ports carry a load, and `fitting-parts` only because of screws. Fix: scope those two skills' triggers more tightly, or add a "hand-carried object" skill covering handles and grip room.
- Wanted: `aicad compare` to run an option kept outside `parts/`. It worked with `options/tool_tote_finger.py`, but nothing in the brief says an `options/` directory is allowed. Fix: say so in the `designing-an-object` skill.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/tool_tote-2/project/out/tool_tote-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/tool_tote-2/project/out/tool_tote-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/tool_tote-2/project/out/tool_tote-iso-section-xy-37.5mm.png` (through the corners and screws)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/tool_tote-2/project/out/tool_tote-iso-section-xy-12mm.png` (through the bottom's grooves)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/tool_tote-2/project/out/tool_tote-iso-section-xz.png` (the handle through the ends, and the grooves along the length)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/tool_tote-2/project/out/tool_tote-iso-section-yz.png` (the bottom in the side grooves)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/tool_tote-2/project/out/tool_tote-iso-section-yz-241mm.png` (through the end and the screw pilots)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/tool_tote-2/project/out/compare/compare.png`
