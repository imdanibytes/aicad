# Tool tote (session tool_tote-2): none (hand-made furniture joinery), pine

## Result

- **Builds:** yes. `aicad build parts/tool_tote.py` reports `ok — 25 checks passed`, with no diagnostics and no `deprecated`. `aicad test` on the project reports `ok — 1 part passed`.
- **Checks passing:** 25/25. There are 15 `no_interference` checks (every pair of the six parts). The other ten are:
  - the handle is 30 to 45 mm across;
  - the handle's bending stress is 10.6 MPa, under 16 MPa;
  - the wood over the handle hole is at least a board thick;
  - the bored hole is 0 to 0.3 mm over the dowel;
  - the handle's underside clears the rim by 100 mm or more;
  - the end's shoulder is level with the sides' rim;
  - the corner screws and the foot screws each have at least half their length in the holding piece;
  - the pilot holes are about two thirds of the thread;
  - the clearance hole passes the thread.
- **Warnings:** none. No `allow()` is used. Grepping the build for "warning" or "deprecated" finds only the Check item text.
- **Edit->build cycles:** 11 (8 on `parts/tool_tote.py`, 3 on `options/tote_grooved.py`). The three failures:
  - `no-effect`: my hole cut ran away from the body. The error text said the cut runs against the plane's n, so I added a second datum on the far face.
  - `NameError: deg`, a missing import, from the traceback.
  - `bad-joinery` from `wood.finger_joint` on the option file. The message said both boards must end level at the corner, but the gable end is taller than the side. I switched the option to rebated corners.
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing. The last is listed only because the handle port states `load="up"`.
- **Matches the conventional design:** partially.
  - It matches the six-board tote that three plans I read share: gable ends, a base with the walls standing on it, a dowel handle through the ends, glue and screws.
  - It departs from `making-joints/bottom-groove` and its glued-bottom advice. The author's reason: the user has only a saw, a drill and clamps, and a groove needs a router or table saw (option B shows it models fine).
  - The guidance (making-joints) is silent on a base the walls stand on; it only covers a groove or a dado.
  - Not expressible: a finger joint between a full-width gable end and a side (the kit refuses it).

## Design

The pieces (all pine, process none, each declaring both). The `ToolTote` Assembly places them with `.at()`.
- **Base**, 500x200x18. The walls stand on it. Sides are glued (long grain on long grain) and screwed up from below, 5 per side. Ends are screws only (2 per end, into end grain).
- **Front and back sides**, 500x18x110. Each has a hand-sawn rebate (`wood.rebate`, 9 mm = half the board) on both ends' inner face. Three no. 8 x 40 countersunk screws per corner go through the 9 mm lip into the end's edge.
- **Left and right ends**, gable-shaped, 182 wide, 268 high, from the base top. They are vertical to the rim, then slope to a 70 mm top. Each is bored for the handle with `fit(32 mm, "close")` (hole 32.15 mm).
- **Handle**, a 32 mm pine round, 500 mm, glued through both holes, flush with the ends' outer faces.

The screw holes are modelled: 4.4 mm countersunk clearance holes (11/64 in) and 2.8 mm pilots (7/64 in). The screw is a custom `Bolt` (no. 8 wood screw), because the catalog has none. Sources are in the code comments:
- 18 mm stock and a 120 mm handle rise: Art of Manliness, Woodcraft.
- Overall layout: Construct101 and This Old House.
- 32 mm grip: CCOHS.
- Pilot size: whatdrillbit.com.
- The 2/3 screw-penetration rule: woodworkingadvisor.com.
- 16 MPa bending strength: EN 338 C16, via the EngineeringToolbox search hit.

Options, from `aicad compare parts/tool_tote.py --option "grooved options/tote_grooved.py"`:
- **A, chosen.** Rebated corners, walls on a screwed pine base: 3029 g, 6 parts, 25/25 checks, no lints. Every cut is a straight hand-saw cut and every hole is a drill.
- **B, modelled and not chosen** (`options/tote_grooved.py`, kept outside `parts/`). Same rebated corners, with a 6 mm plywood bottom in grooves in all four walls: 2556 g (473 g, 16%, lighter), 6 parts, 16/16 checks, no lints. It follows the skill, but needs a router or table saw.
- A finger-joint corner was tried and refused by the kit. A nailed butt corner was rejected as end grain.

Departures from a skill's convention:
- `making-joints/bottom-groove`, for the tools reason above.
- The base is glued to the sides' long grain, where the skill says a bottom is unglued. The base is the tote's foot, and grain and movement agree there. This is argued in the docstring.

## Check items

- `designing-an-object/intake`: **holds**. The "Intake:" block in `parts/tool_tote.py`'s docstring records purpose, load, plain or fancy, material, process, sizes, tools and fixings, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists A (chosen), B and the rejected finger and nailed corners, citing the compare numbers above. Both A and B are modelled; the compare sheet is `out/compare/compare.md`.
- `designing-an-object/pieces`: **holds**. Six Parts (base, front, back, left, right, handle), each `process = "none"`, `material = "pine"` (`aicad inspect` shows "own"). The Assembly places them with `.at()`.
- `designing-an-object/loads`: **holds**. The ports are `base.foot` (floor, `up`), `base.tools` (payload, `down`) and `handle.grip` (hand, `up`); `aicad inspect` shows each load. The build has no `load-unsupported`, `port-obstructed` or `load-on-brace` warning. The handle hole is curved and unported. There is no hole-pattern port.
- `designing-an-object/skills-answered`: **holds**. This section answers every item.
- `designing-an-object/checks-pass`: **holds**. `ok — 25 checks passed`, no warnings, no `allow()`, and `aicad test` passes.
- `designing-an-object/measured`: **holds**. See Measurements: 500 mm long.
- `designing-an-object/explained`: **holds**. See the Design section's departures.
- `making-joints/corner-joint`: **holds**. All four corners are `wood.rebate(side, end)` (`c_front_left`, `c_front_right`, `c_back_left`, `c_back_right`, with reasons). The base-to-wall `wood.butt`s are not corners and carry reasons. No `bad-joinery` error.
- `making-joints/plywood-corner`: **not applicable**. Everything in the chosen design is solid pine. Plywood appears only in option B, which also uses rebated corners.
- `making-joints/bottom-groove`: **does not hold**. The bottom is an 18 mm base under the walls, glued to the sides' long grain and screwed up from below. Grooving needs a router or table saw, which the user does not have, and the saw-and-drill plans I read do the same. Option B models the groove (`wood.groove` x4, 0.2 mm clearance, bottom raised 10 mm, unglued).
- `making-joints/shelf-housed`: **not applicable**. There is no carcass and no fixed shelf. The base is the foot the walls stand on and is in no rebate or dado (see bottom-groove).
- `making-joints/back-rebated`: **not applicable**. There is no back.
- `making-joints/depth-limit`: **holds**. There is no `bad-joinery` error. `aicad measure parts/tool_tote.py "tool_tote.c_front_left_meeting.volume"` gives 17409.5 mm³, which is 18 x 9 x 110 less the three clearance holes. So the rebate is 9 mm, half of the 18 mm board and under the kit limit.
- `making-joints/sliding-lid`: **not applicable**. It is open-top, with no lid.
- `making-joints/hinged-lid`: **not applicable**. It is open-top, with no lid.
- `making-joints/front-rail`: **not applicable**. There is no rail.
- `mounting-and-bracing/load-stated`: **holds**. The three ports above state `load=` in their own axes, pointing into the face, with no load-unsupported warning. `aicad inspect parts/tool_tote.py` shows `load +z (up)` on `base.foot` and `handle.grip`, and `load -z (down)` on `base.tools`.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. No bracket, hook or shelf; the handle is a dowel.
- `mounting-and-bracing/brace-below`: **not applicable**. No bracket or brace.
- `mounting-and-bracing/arm-length`: **not applicable**. No shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. It is not wall-mounted.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. No shelf bracket.
- `mounting-and-bracing/hanging`: **not applicable**. It is not a wall-hung cabinet or rack.
- `mounting-and-bracing/print-orientation`: **not applicable**. It is wood, process none, not printed.

## Measurements

- Length, 500 mm given: `aicad measure parts/tool_tote.py "bbox(tool_tote)"` gives size (500mm, 200mm, 286mm), min x -250 and max x 250.
- Handle runs the full length: `bbox(tool_tote.handle)` gives size (500mm, 32mm, 32mm).
- Handle and hole diameters: `tool_tote.handle.rod.side.diameter` is 32 mm. `tool_tote.left.hole.side.diameter` is 32.15 mm (a 0.075 mm radial glue gap).
- Assumed sizes, measured: width 200 mm and height 286 mm come from the same `bbox(tool_tote)`. The sides are 110 mm tall (`bbox(tool_tote.front)` gives z 18 to 128, size 500 x 18 x 110). The handle centre is at z = 248 (`bbox(tool_tote.handle)` gives z 232 to 264), so its underside is 104 mm above the rim.
- Mass: `mass(tool_tote)` is 3029.22 g.
- Base-to-wall contact: `tool_tote.b_front_meeting.area` is 8923.97 mm². `tool_tote.b_left_meeting.area` is 3245.59 mm².

## Friction

- Wanted: a gable end standing in the yz plane, with a round hole through it. Had to write: a `Datum.frame(normal="+x")` for the board, plus a second datum on the far face for the hole. `Extrude(cut=True)` runs against n, and the `no-effect` error was what taught me. Fix: a worked example of a standing board with a through hole in the README or `aicad help frames`.
- Wanted: a finger joint at the corners of the full-width gable end. Had to write: rebated corners, because `wood.finger_joint` refuses `bad-joinery` (heights differ at the corner). Fix: let the kit cut the joint within the common-height zone, or document the limit in making-joints.
- Wanted: wood screws from the catalog (the docs say they arrive in M7a). Had to write: a custom `Bolt` with meaningless `nut_af` and `nut_h`, and `[fits] clearance = "0mm"` in `project.toml` so `clearance()` returns the drilled size. Fix: a catalog of wood screws, and a woodwork preset for `[fits]`.
- Wanted: pilot holes and a countersink as one operation. Had to write: `Holes(...)` with `depth=` for each pilot, `Holes` plus `Chamfer(edges_between=(face, holes.wall))` for each clearance hole, and sections to confirm the blind holes go into the material. Fix: say in the `Holes` docs that `.through(face)` with `depth=` drills inward.
- Wanted: the skills to cover a bottom that is a base under the walls (every plan I found does this). Had to write: a departure from `bottom-groove`, with the reason in the docstring. making-joints covers only a groove (box) or a dado (carcass). Fix: add the "base under the walls, screwed" case to `decisions.md`, with its glue and wood-movement rules.
- Wanted: only the Check items that apply to the handle. mounting-and-bracing was listed for a carry handle's `load="up"`, which added 8 bracket, wall and print items to answer, 7 of them not applicable. Fix: list it only for wall-mounted or bracket-like loads.
- Wanted: an option file that reuses the main part's classes. It worked as `from parts.tool_tote import ...` from `options/`, but the docs do not say so. Fix: mention that imports from `parts/` resolve from the project root.
- Web: I searched for and found five tote plans (Art of Manliness, Construct101, This Old House, Woodcraft, Woodworkers Institute). Common Woodworking returned 403. I did not find an authoritative standard for tote dimensions or handle height, so those two are assumed from the plans. The EN 338 C16 value, the 7/64 in pilot size and the 2/3 screw rule come from search-result snippets and secondary pages (EngineeringToolbox, whatdrillbit, woodworkingadvisor). I did not fetch the EN 338 standard itself.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/tool_tote-2/project/out/tool_tote-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/tool_tote-2/project/out/tool_tote-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/tool_tote-2/project/out/tool_tote-from+x-y-z.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/tool_tote-2/project/out/tool_tote-iso-section-yz-241mm.png` (through the end, the rebate corner screws and the foot pilots)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/tool_tote-2/project/out/tool_tote-iso-section-xz.png` (through the handle and its holes)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/tool_tote-2/project/out/tool_tote-iso-section-xz-91mm.png` (through a side and its five foot screws)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/tool_tote-2/project/out/tool_tote-top-section-xy-73mm.png` (a plan section through the four rebated corners)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/tool_tote-2/project/out/compare/compare.png` and `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/tool_tote-2/project/out/compare/compare.md` (option A against option B)