# Tool tote (session tool_tote-2): none (hand-sawn joinery), pine

## Result

- **Builds:** yes
- **Checks passing:** 22/22 (10 no_interference pairs among the five boards, plus handle vs front and vs bottom; groove 10mm clear of the bottom edge; hand room 50mm; 35mm of wood above the dowel hole in each end (gap); dowel bending stress 7.6MPa against 9.8MPa; dowel bearing in its hole 0.33MPa against 2.2MPa; screw thread 31mm >= 24mm; screw shear 23N against 300N; screw tip stays in the end; screw 2 diameters from the end faces). `aicad test` passes both files in parts/ (22/22 and 18/18).
- **Warnings:** none, and no info lines on the final build.
- **Edit->build cycles:** about 16, 6 of them failures:
  - a bad import (`distance` is not exported by aicad), found from the error text;
  - an inline datum (`unassigned-feature`), fixed from the error's own advice;
  - `unknown-param`, because `screw_zs` was a plain attribute passed to a constructor; fixed with subclasses;
  - a Quantity ** int TypeError in a check, fixed by dividing by `mm` to get floats;
  - `ModuleNotFoundError: tool_tote`, fixed by reading the enclosure example (`from parts.x import`);
  - `bad-joinery` on the finger option, because the ends stand taller than the sides.
  Also a `gap()` refusal of a datum, a check that could not fail (3D nearest distance to the sides' top was always >89mm), and docstring edits.
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing, reviewing-a-design
- **Matches the conventional design:** partially. It is the conventional open-top tote: two long sides, two end boards that stand above the sides, a round dowel handle along the middle, a bottom floating in grooves in all four walls, glued and screwed rebated corners.
  - It departs in three places. The bottom is 9mm plywood, not pine (the author's reasoned choice, stated in the docstring). The ends are plain rectangles, not shaped or tapered (author, "plain" assumed). The handle is a dowel in blind holes, glued with no screw or wedge.
  - The finger-joint option could not be modelled. That is the language: `wood.finger_joint` refuses boards of different heights, and a tote's ends are taller than its sides.

## Design

- **Front and back sides**, 18mm pine, 500 x 150mm, grain along x. Each end of each side is rebated 9mm (`wood.rebate`), leaving a 9mm outer lip. Three 4.5mm clearance holes through each lip, from `clearance(SCREW)` of a custom 4x40 wood-screw `Bolt`.
- **Left and right ends**, 18mm pine, 232 x 280mm, grain vertical. They sit in the sides' rebates, glued, with three 2.6mm pilot holes 31mm deep into each vertical edge (the 12 screws).
- **Bottom**, 9mm plywood, 476 x 226mm, floating unglued in a groove in all four walls (`wood.groove`, 0.2mm clearance, 10mm above the walls' bottom edge).
- **Handle**, a 35mm pine dowel, 488mm long, glued into blind 12mm holes in the ends (`Cut(end, by=handle)`).
- **Process and material:** the project is `process = "none"`, pine, with `[fits] clearance = "0mm"`. The plywood bottom sets its own material.
- **Options.**
  - A, chosen: rebated corners. The user has a saw and a drill but no jig.
  - B: finger joints, which need a jig, and the kit refuses them here (`bad-joinery`: the corner boards must end level).
  - C: butt corners, modelled in `parts/tool_tote_butt.py`. `aicad compare parts/tool_tote.py --option "butt parts/tool_tote_butt.py"` gave:

    | | rebated | butt |
    |---|---|---|
    | size | 500 x 250 x 280mm | 500 x 250 x 280mm |
    | parts | 6 | 6 |
    | mass | 3497.9g | 3546.26g |
    | checks | 22/22 | 18/18 |

    The differences are the four corners, the side and end lengths (500 vs 464mm, 232 vs 250mm) and the screw holes (12 clearance holes and 12 pilots vs none).
  - The butt corner puts end grain on a face, which holds screws and glue poorly, so the rebate is chosen at no cost in size or part count.
  - Also weighed: a dowel against a flat board handle, and a bottom screwed under against one grooved in.
- **Departures from a skill's convention:**
  - making-joints `shelf-housed` is for carcasses, but the bottom carries the tools, so I used a groove in all four walls with the walls running 10mm past it (the carcass rule's 10mm).
  - The 9mm plywood bottom leaves 4.2mm lips above the groove (wall 18mm, groove 9.4mm wide with clearance). That is on the thin side of the drawer example's 3mm of 12mm.
  - The mounting-and-bracing skill listed itself because of the `payload` port, but it is about brackets and walls, so almost all its items are not applicable.
- **Loads:** `bottom.payload` has `load="down"` on the plywood's top. `handle.grip` has `load="up"` on the dowel's side, the hand lifting it. No load lint fired. The ends' tops are ports used only by `gap()`.
- **Assembly order** (in the docstring): the dowel goes into the first end, then the sides, then the bottom slides in along x, and the second end comes on last along -x. Every rebate, groove and hole opens toward that end.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake lists each item as given or assumed, and has a bill of materials. The assumed items include width 250, side height 150, the 18mm and 35mm sizes, the shock factor 2, the plywood bottom and the screws.
- `designing-an-object/options`: **holds**. Options A, B (refused by the kit, `bad-joinery`) and C, plus handle and bottom alternatives, are in the docstring. The compare numbers are cited.
- `designing-an-object/pieces`: **holds**. There are six Parts (Side x2, End x2, Bottom, Handle), each with process (project `none`) and material (pine; plywood for the bottom). The assembly `ToolTote` places them with `.at()` and has no body.
- `designing-an-object/loads`: **holds**. `aicad inspect parts/tool_tote.py` shows `bottom.payload load -z (down)` and `handle.grip load +z (up)`. There is no load-unsupported or other load warning. No hole-pattern ports are used.
- `designing-an-object/skills-answered`: **holds**. Every Check item of the four skills is answered below.
- `designing-an-object/checks-pass`: **holds**. `aicad build parts/tool_tote.py` gives "ok — 22 checks passed" with no warnings, and `aicad test` gives "ok — 2 parts passed".
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See Design (the departures) and this report.
- `making-joints/corner-joint`: **holds**. All four corners are `wood.rebate(side, end, reason=...)`, `cfl` to `cbr` (`fl`, `fr`, `bl`, `br` in the file's loop), registered in `aicad inspect`. No butt in the chosen design.
- `making-joints/plywood-corner`: **not applicable**. The only plywood is the bottom, which has no corner joint. The walls are pine.
- `making-joints/bottom-groove`: **holds**. `wood.groove` is on all four walls (`g_front`, `g_back`, `g_left`, `g_right`), unglued (FLOATS reason, 0.2mm clearance). `aicad measure parts/tool_tote.py "bbox(tool_tote.front.cut_by[g_front_meeting])"` gives a groove 464 x 6.2 x 9.4mm at z 9.8 to 19.2.
- `making-joints/shelf-housed`: **not applicable** as a carcass shelf. It is a box with its bottom in grooves (`bottom-groove`), and the bottom is not in an end rebate. The walls run 10mm past it: `bbox(tool_tote.bottom)` has z 10 to 19, and check "the groove's lower edge is 10mm or more above the walls' bottom edge" passes. Broken with `-o raised=6mm`, it fails.
- `making-joints/back-rebated`: **not applicable**. There is no carcass back.
- `making-joints/depth-limit`: **holds**. The build has no bad-joinery error. The rebates are 9mm in 18mm (half) and the grooves 6.2mm in 18mm (a third). Measured: `bbox(tool_tote.front.cut_by[fl_meeting])` is 18 x 9 x 150mm. A 500mm bottom gave `bad-joinery`, which shows the kit enforcing the limit.
- `making-joints/sliding-lid`: **not applicable**. It is an open-top tote with no lid.
- `making-joints/hinged-lid`: **not applicable**. There is no lid.
- `making-joints/front-rail`: **not applicable**. There is no shelf or rail.
- `mounting-and-bracing/load-stated`: **holds**. `payload` is `"down"` on the plywood's top, where the tools rest, and `grip` is `"up"` on the dowel, where the hand lifts. There is no load-unsupported warning. Both are in the parts' own axes, and the tote is modelled upright.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. There is no bracket, hook or shelf. No port-obstructed or load-on-brace fired.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no brace.
- `mounting-and-bracing/arm-length`: **not applicable**. There is no shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. The tote is not wall-mounted.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. There is no shelf.
- `mounting-and-bracing/hanging`: **not applicable**. Nothing hangs on a wall.
- `mounting-and-bracing/print-orientation`: **not applicable**. Nothing is printed.
- `reviewing-a-design/intake`: **holds**. I re-read the user's words against the docstring. About 500mm long is measured at 500mm. Pine, open top, handle along the middle, 10kg carried, knocked about, and saw, drill and clamps (so no jig) are all in the model. The alternative compared is the butt corner, which the user's words leave open. The bought parts (wood screw, dowel, glue) come from no catalog: the catalog has no wood screw, so the bolt is custom, sized from ISO 273 normal 4.5mm for a 4mm screw. The 35mm dowel is an assumed stock size (see objections).
- `reviewing-a-design/views`: **holds**. Rendered and looked at:
  - `out/tool_tote-iso.png` and `out/tool_tote-front.png` show the whole tote and the handle height.
  - `out/tool_tote-top-section-xy-75mm.png` is a section through the corners and screws, showing the rebates.
  - `out/tool_tote-front-section-xz.png` is a section along the length, showing the dowel in its blind holes and the bottom in the end grooves.
  - `out/tool_tote-right-section-yz.png` is a section across at mid-length, showing the bottom in the side grooves and the dowel's circle.
  - `out/tool_tote-left-section-yz-m241mm.png` is a section through the left end board's mid-thickness, showing each screw's clearance hole in the lip, then the pilot along the end, ending at 85mm.
- `reviewing-a-design/sizes`: **holds**. See Measurements. Walls are measured between features:
  - **Lip holes** (`bbox(tool_tote.front.screws)`: x +-243.25, z 27.75 to 122.25): 6.75mm of wood to the end face and 6.75mm to the rebate shoulder, 27.75mm to the side's top and bottom, and nothing else cut within 9mm (the groove top is at z 19.2).
  - **Pilots** (`bbox(tool_tote.left.pilot_left)`: x -242.3 to -239.7, y 85 to 116, z 28.7 to 121.3): 7.7mm to each face of the end, 9.5mm above the groove's top, and the tip 85mm from the end's centre line, well inside the 232mm board.
  - **Dowel hole** (`bbox(tool_tote.hole_l)`: x -244 to -232, z 210 to 245): 6mm of end wood outside it, and 35mm above it to the end's top (`distance(handle.grip, left.top)` = 35mm).
- `reviewing-a-design/evidence`: **holds**.
  - The evidence for each item is above. The fastener is followed end to end:
    - head: a round head sits proud on the lip's outside face (the clearance hole is 4.5mm);
    - clearance: 4.5mm through the 9mm lip;
    - thread: a 2.6mm pilot 31mm deep along the end's vertical edge;
    - length: 40mm = 9 + 31 (check "each screw's thread reaches 31mm into the end", >= 24mm);
    - far end: the pilot stops at y 85, short of the board's far side, and hits no other cut (the groove is in z 9.8 to 19.2, the screws are at z 30 to 120).
  - The params-only checks are the screw-length and shear ones; the rest read the model (`gap()` to the end tops, `no_interference`).
- `reviewing-a-design/break-checks`: **holds**. Each check was broken with `-o` and failed, except two that are justified.
  - `raised=6mm`: the groove check fails.
  - `handle_clear=30mm`: the hand check fails.
  - `end_height=260mm`: both gap checks fail (15mm).
  - `handle_d=20mm`: bending fails (40.6MPa).
  - `handle_sink=1mm`: bearing fails (3.92MPa). At 2mm it still passes, honestly, so the 12mm sink has a large margin.
  - `screw_len=30mm`: the thread-length check fails (21mm).
  - `screw_len=300mm`: `no-effect` error from the kit.
  - `handle_d=60mm`: the gap checks fail.
  - Justified: the "screw 2 diameters from the end faces" check compares constants (T/2 = 9mm against 2d = 8mm), so it cannot fail by `-o`. Its margin is 1mm and it is a rule check, not model evidence. The shear check (23N against 300N) has more than a 10x margin, as its name says.
  - Overriding the bottom's size (480mm) passes, because the kit cuts the groove to the bottom. Only past the kit's depth limit (500mm) does it refuse.
- `reviewing-a-design/objections`: **holds**, each answered or left open.
  - **Ends' cross-grain movement.** Open. The vertical-grain ends are 232mm wide and glued between two lips, so seasonal swelling of a few mm could stress the corners. Dry boards used indoors are fine, but this is not modelled. Horizontal-grain ends would split at the dowel, so I did not change it.
  - **Dowel installation.** Answered by the assembly order in the docstring: the dowel goes into the first end, and the second end slides on along -x over its tip. All the cuts open toward that end, shown by sections xz:0 and xy:75.
  - **Bottom lips are thin.** The 9mm plywood leaves 4.2mm lips above the groove, and the lower lip is 9.8mm. The plywood is also not pine; this is stated as an assumed departure.
  - **Dowel strength.** The 35mm pine dowel is under 7.6MPa for 14kg at a shock factor 2, against 9.8MPa from EN 338 C16 (16 x 0.8 / 1.3). It passes with a thin margin (shock factor 3 would fail), and the factor 2 is assumed. A 35mm dowel is assumed available in 1m lengths (34mm or 38mm are the likely stock sizes) and is not from a catalog.
  - **Dowel glued only**, with no screw, wedge or cross pin. Pull-out load is 127N per end and bearing 0.33MPa. Left as a glued dowel, which is conventional.
  - **Screw heads proud, and lip end grain visible** on the corners. Accepted as plain, with no finish modelled.
  - **No lid, no tool-holding features** (as asked: open top).
  - **Comes apart only by breaking the glue**, which is fine for a tote.
  - **Dowel hole drilled in the end boards' face**, so the 12mm sink leaves 6mm of wood outside it.

## Measurements

- Length about 500mm: `aicad measure parts/tool_tote.py "bbox(tool_tote)"` gives min (-250, -125, 0) max (250, 125, 280), size 500 x 250 x 280mm.
- Handle (assumed, along the middle): `"bbox(tool_tote.handle)"` gives size 488 x 35 x 35mm at (0, 0, 227.5), centred in y.
- Hand room under the handle: `"distance(tool_tote.handle.grip, tool_tote.rim)"` = 60mm (a Datum at the sides' top).
- Wood above the dowel hole: `"distance(tool_tote.handle.grip, tool_tote.left.top)"` = 35mm.
- Bottom: `"bbox(tool_tote.bottom)"` gives z 10 to 19, 476 x 226 x 9mm.
- Mass: `"mass(tool_tote)"` = 3497.9g, so the bending check's 14kg (10kg tools plus 4kg) is a margin on the 3.5kg tote.

## Friction

- Wanted: a finger-jointed (or any) corner between a tall end board and a lower side board, for the option comparison. Had to write: a butt option instead, and say the finger option was refused. Fix: a kit finger joint that cuts only the overlapping height, or a clearer guide that the corner boards must end level and an example of a tote or crate with taller ends.
- Wanted: `gap()` against a plane (the sides' top edge) to measure the hand room. Had to write: a `Datum` for `aicad measure` and a params-only check for the pass/fail. Fix: let `gap()` and ports accept a datum, or document that `gap` needs a face.
- Wanted: to pass a plain value (a tuple of screw heights) to a part's constructor. Had to write: subclasses (`GluedSide`, `GluedEnd`) with `screw_zs = ()`. Fix: the guidance mentions `unknown-param` for plain attributes, but nothing says a tuple or list param is not possible, and a `Length` list type would help.
- Wanted: stress, bearing and screw-shear checks using the model's own size. Had to write: Python arithmetic after dividing every Quantity by `mm` (a `Quantity ** int` TypeError killed the check with no hint). Fix: support `Quantity ** int`, or document "divide by mm for floats in checks".
- Wanted: to write the checks' rule figures from a source. Had to write: EN 338 C16 numbers and a 300N screw shear value from memory. Fix: a woodworking `numbers.md` entry for pine strength, dowel sizes and screw capacity, plus a catalog wood screw (the skills say it is "later, M7a").
- Wanted: to know how projects import between files. Had to write: `from parts.tool_tote import ToolTote`, found only by reading an example. Fix: say so in the README's project section (`from parts.x import`).
- The `mounting-and-bracing` skill listed itself because of the `payload` face load (a load on a box floor), although it is about brackets and walls. Eight of its Check items are not applicable here. Fix: do not list it for a payload that presses square into a face.
- The `Holes` feature's bbox reports only the cut after the assembly's later cuts (the screw clearance holes show 9mm, the lip, not 18mm). Not documented. Fix: say in `aicad help features` or the measure docs that bbox of a feature is after the assembly's cuts.
- `aicad` offers no cross-grain movement check, so the ends' glue-up is open in the objections.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/tool_tote-2/project/out/tool_tote-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/tool_tote-2/project/out/tool_tote-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/tool_tote-2/project/out/tool_tote-top-section-xy-75mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/tool_tote-2/project/out/tool_tote-front-section-xz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/tool_tote-2/project/out/tool_tote-right-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/tool_tote-2/project/out/tool_tote-left-section-yz-m241mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/tool_tote-2/project/out/compare/compare.png`, with `compare.md`