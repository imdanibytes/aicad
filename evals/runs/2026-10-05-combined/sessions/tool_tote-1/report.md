# Tool tote (session tool_tote-1): woodwork (process none), pine

## Result

- **Builds:** yes. `aicad build parts/tool_tote.py --root <project>` gives `ok — 25 checks passed`, with no error, no warning and no `deprecated` diagnostic. `aicad test <project>` passes. `aicad test <project> --strict` reports `0 of 10 checks never fail`.
- **Checks passing:** 25/25. They are:
  - `no_interference` for every pair of the six pieces (15);
  - a gap check that the length between the ends' outside faces is 499.5 to 500.5mm;
  - a gap check that the handle's free length is at least 110mm;
  - the handle's slip fit (2, one per end);
  - the wood above the handle's hole (2);
  - air under the handle (a param check);
  - dowel bending stress (7.1MPa against a limit of 8MPa);
  - thread bite of the corner screws (a param check);
  - a gap check from the bottom's underside to a wall's foot.
- **Warnings:** none.
- **Edit->build cycles:** about 13, of which 4 failed:
  - Tool holes: rebate cut plus pilot holes in the end gave `invalid-solid`, "cuts front into 4 pieces". I found the cause by thinking: the rebate is cut from the end's body, so the end's pilot holes left wood stubs in the side. Fix: the screws became `Tool`s that cut both the side and the end.
  - Dowel check: `TypeError` from `Quantity ** int`. Fix: divide by `mm` first.
  - Finger option: `wood.finger_joint` gave `bad-joinery` because the end is taller than the side. I wrote the joint out with `meeting` and `slabs`.
  - Finger option: `along="edge"` gave `bad-feature-args`. The error text named the fix: `along="+z"`.
  - The rest were refinements: two `check-never-fails` warnings from `--strict` (tightened one check, replaced the other with a measured `gap()`), `screw_len` as a param, and 3.5mm screws instead of 4mm.
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing, reviewing-a-design.
- **Matches the conventional design:** yes, with limits.
  - It is the usual hand-built tote: long sides, tall ends carrying a round dowel handle along the middle, rebated and screwed corners, a plywood bottom in grooves in all four walls.
  - Grain direction and wood movement are not modelled (the docstring states them). A finger joint between a side and an end that rises above it is not a kit call (language: `wood.finger_joint` wants level boards), so that option was written out by hand.

## Design

Pieces (6 parts, plus 12 corner-screw `Tool`s that only cut holes):
- **front, back** (`Side`): pine 18 x 140 x 500mm. Each is rebated at both ends. A lip covers the end's edge.
- **left, right** (`End`): pine 18 x 232 x 290mm, grain vertical. Each sits in the sides' rebates, glued and screwed. Each has a 32.2mm hole, `fit(32mm, "clearance")`, with its axis 250mm up.
- **bottom**: plywood 9mm, 476 x 226mm. It floats in a groove in all four walls (`wood.groove`, 0.2mm clearance), unglued, raised 10mm.
- **handle**: pine dowel 32 x 500mm, along x, flush with the ends' outside faces, glued in its holes.

The 12 bought-in screws are 3.5 x 40mm wood screws, 3 per corner. They are not in the catalog, so they come from a custom `Bolt` with the usual #6 numbers. Each is its holes: a 3.8mm clearance hole through the 9mm lip, then a 2.45mm pilot 31mm deep in the end's edge. The glue, finish and screws are named in the docstring.

Options:
- **Rebated corners (chosen):** the user has a saw, a drill and clamps, and this is the conventional hand-built corner.
- **Finger joints (`options/tote_finger.py`, modelled):** written out with `meeting` and `slabs`, seven fingers per corner.
  - `aicad compare parts/tool_tote.py --option "finger options/tote_finger.py"` gives rebated 3408.3g and finger 3463.4g, so the rebated tote is 1.6% lighter.
  - Both are 500 x 250 x 290mm, 6 parts, 25/25 checks, no lints. Ends are 232mm against 250mm long. The differences are the screws and rebates against the finger cuts. Compare sheet: `out/compare/compare.png`.
- **Plain butt corner:** rejected, as making-joints says.
- **Handle as a flat rail housed in a dado:** rejected in the docstring, reasoned only (not modelled): harder to hold, and it weakens the end.
- **Solid-pine bottom screwed on from below:** rejected in the docstring, reasoned only (not modelled): it moves, and the screws go into end grain.

Departures from a skill's convention:
- The bottom is plywood, not pine. This is assumed and flagged: it is the skill's own box-bottom convention, it does not move, and it spans 214mm without splitting across the grain.
- The skills have no dowel handle, so I took fitting-parts' slip-fit rule for it.
- `wood.finger_joint` could not be used for the option because the ends are taller than the sides.

## Check items

designing-an-object
- `designing-an-object/intake`: **holds**. The docstring of `parts/tool_tote.py` lists purpose, load (10kg, knocked about), form, size, material, tools, fixings and BOM, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists finger joints, the plain butt corner, the rail handle and the solid-pine bottom against the chosen rebate. The finger option is modelled in `options/tote_finger.py` and compared (3408.3g vs 3463.4g, 25/25 each).
- `designing-an-object/pieces`: **holds**. One Part per physical piece (Side x2, End x2, Bottom, Handle), each with a material. `ToolTote` is an Assembly with no body of its own. The screws are bought-in `Tool`s that only cut holes.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows:
  - the four wall feet `load +z (up)`;
  - `bottom.tools` `load -z (down)`;
  - `handle.grip` `load +z (up)`.

  There is no `load-unsupported`, `load-unstated` or `port-obstructed` diagnostic. No hole-pattern ports are used.
- `designing-an-object/skills-answered`: **holds**. Every item of the four skills is answered below.
- `designing-an-object/checks-pass`: **holds**. `build` gives `ok — 25 checks passed`, no warnings; `test` and `test --strict` pass.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See Design: the departures are named.

making-joints
- `making-joints/corner-joint`: **holds**. Four `wood.rebate(side, end, reason=...)` calls (`cl_front`, `cr_front`, `cl_back`, `cr_back`, in `corner()`). Render `out/tool_tote-iso-section-xy-45mm.png` shows the rebates and screw holes at the corners. None is a butt.
- `making-joints/plywood-corner`: **not applicable**. The corners are pine. The only plywood piece is the bottom, which has no corner joint, only grooves.
- `making-joints/bottom-groove`: **holds**. Four `wood.groove(front|back|left|right, bottom, clearance=0.2mm, reason="the bottom floats in a groove, unglued")`. `out/tool_tote-iso-section-xy-15mm.png` shows the groove outline on all four walls; `out/tool_tote-iso-section-yz.png` shows the bottom in the sides' grooves.
- `making-joints/shelf-housed`: **holds**.
  - The loaded bottom is a grooved panel in all four walls, not in an end rebate.
  - The walls run 10mm past it below. `aicad measure parts/tool_tote.py "distance(tool_tote.bottom.underside, tool_tote.front.foot)"` gives 10mm.
  - There is no other fixed shelf.
- `making-joints/back-rebated`: **not applicable**. It is a tote, with no carcass back.
- `making-joints/depth-limit`: **holds**. Review reports no `bad-joinery`. The rebate is 9mm of 18mm (t/2) and the groove is 6mm of 18mm (t/3).
- `making-joints/sliding-lid`: **not applicable**. There is no lid.
- `making-joints/hinged-lid`: **not applicable**. There is no lid.
- `making-joints/front-rail`: **not applicable**. There is no rail.

mounting-and-bracing
- `mounting-and-bracing/load-stated`: **holds**. Every carrying or carried face states `load=` (the same ports as `loads` above) and the build has no `load-unsupported`.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. There is no bracket or hook arm. For the loaded faces, there is no `port-obstructed` and no `load-on-brace`.
- `mounting-and-bracing/brace-below`: **not applicable**. No bracket.
- `mounting-and-bracing/arm-length`: **not applicable**. No shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. It is carried, not wall-mounted.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. No shelf bracket.
- `mounting-and-bracing/hanging`: **not applicable**. No wall-hung cabinet.
- `mounting-and-bracing/print-orientation`: **not applicable**. It is woodwork, process none, with no `load-across-layers`.

reviewing-a-design
- `reviewing-a-design/intake`: **holds**.
  - Re-read against the user's words: "pine" is in, "about 500mm long" is in (500mm), "open-top" is in, "handle along the middle" is in (a dowel along x, mid-width), "10kg, knocked about" is in (bending check with a x2 knock factor), and the basic tools drove the corner.
  - Departures stated: the plywood bottom, and the sides 140mm and ends 290mm (assumed).
  - The compared alternative (finger joints) is one the user's words leave open.
  - The screws have no catalog entry or datasheet, so the docstring says they are the usual #6 numbers.
- `reviewing-a-design/views`: **holds**. Rendered and looked at:
  - `out/tool_tote-iso.png` and `out/tool_tote-front.png`: the whole tote;
  - `out/tool_tote-iso-section-xz.png`: a section through the dowel and both holes;
  - `out/tool_tote-iso-section-yz.png`: the bottom in the sides' grooves;
  - `out/tool_tote-iso-section-xy-45mm.png`: the screws and pilots at the four corners;
  - `out/tool_tote-right-section-yz-241mm.png`: through the screws' axes, clearance hole in the lip aligned with the pilot in the end, 3 at each corner;
  - `out/tool_tote-iso-section-xy-15mm.png`: the groove outline;
  - `out/compare/compare.png` and `out/tool_tote_fingered-iso.png`: the option.
- `reviewing-a-design/sizes`: **holds**. See Measurements. Walls between features:
  - screw hole to the side's end, `bbox(tool_tote.screws_cl_front[0])` x -242.9 to -239.1 against the side end at -250, so 7.1mm;
  - pilot to the end's two faces, 7.9mm each side;
  - hole centre to the side's top, 21mm;
  - handle hole to the end's top, 24mm (`distance(tool_tote.handle.grip, tool_tote.left.top)`);
  - the sides' foot strip under the groove, 10mm;
  - the outer wall beside the groove, 12mm.
- `reviewing-a-design/evidence`: **holds**. Every item above cites a check by name, a measure or a render. Fastener followed end to end:
  - head: pan head 7mm across (assumed, no datasheet), flat on the side's outer face, centre 9mm from the side's end;
  - clearance: 3.8mm hole through the lip;
  - thread: 2.45mm pilot, 31mm into the end's edge, 8.9 diameters;
  - length: 40mm = 9mm lip + 31mm pilot (`bbox(screws...)` y spans 40mm);
  - far end: y = -85, inside the 232mm-wide end;
  - clear of the groove (screws at z 45, 80, 115, groove top at about 19mm).

  Removed volumes: the side's cut is 306.2mm³, the end's cut is 438.4mm³, which is 3 screws.
- `reviewing-a-design/break-checks`: **holds**. Each check was broken with `aicad build -o` and failed:
  - `-o screw_len=30mm` fails the thread check;
  - `-o handle_d=24mm` fails bending (16.8MPa);
  - `-o handle_z=200mm` and `-o side_h=170mm` fail the air-under-the-handle check;
  - `-o length=450mm` fails the 500mm length check;
  - `-o raised=2mm` fails the bottom-height gap;
  - `-o end_h=260mm` fails both wood-above-the-hole checks;
  - `-o tool_tote.handle.diameter=34mm` fails `no_interference` and the slip fit;
  - `-o tool_tote.handle.diameter=30mm` fails the slip fit;
  - `-o length=140mm` fails the 110mm hand room (and the 500mm length).

  `--strict` shows none never fails.
- `reviewing-a-design/objections`: **holds**. Objections and answers:
  - Screws 9mm (2.6 diameters) from the side's end could split the lip: pre-drilled, glued, and 3.5mm not 4mm to keep the distance. Left, not modelled further.
  - Putting the bottom in four grooves seems to trap it. Answer (argued, not shown on a model): it goes in during the glue-up. It slides into the grooves of one side and both ends, and the last side closes onto it as the ends enter the rebates, all along y.
  - The 500mm dowel looks too long to insert after assembly. Answer: it goes in last along x through the left hole into the right one. This is argued; I only measured the clearance (0.1mm a side) and that both holes are coaxial.
  - The ends stand 150mm above the sides: the pull runs along their vertical grain, with 24mm of wood above the hole and 99.9mm either side.
  - The empty tote is 3.4kg (mass 3408.3g), heavy but robust for "knocked about".
  - Pine dowel bending is 7.1MPa against the 8MPa limit (about 1/5 of pine's roughly 40MPa strength; that figure is typical, not from a datasheet).
  - Sharp end tops: plain, as assumed.
  - Grain and wood movement are not modelled.

## Measurements

The user's one size is the length: 500mm.
- `aicad measure parts/tool_tote.py "bbox(tool_tote)" "distance(tool_tote.left.outside, tool_tote.right.outside)"`
  - `bbox(tool_tote)` size is (500mm, 250mm, 290mm).
  - The ends' outside faces are 500mm apart.
- Other measured sizes:
  - `distance(tool_tote.left.inside, tool_tote.right.inside)` = 464mm (free handle length).
  - `bbox(tool_tote.handle)` = 500 x 32 x 32mm at z 250.
  - `distance(tool_tote.handle.grip, tool_tote.left.handle_seat)` = 0.1mm.
  - `tool_tote.left.hole.wall.diameter` = 32.2mm.
  - `mass(tool_tote)` = 3408.3g.

## Friction

- Wanted: a finger joint between the side and an end that rises above it (the `wood.finger_joint` call). Had to write: `meeting` + `m.slabs(count=7, along="+z")` + two `Cut`s, written out. Fix: let `finger_joint` accept boards of unequal height (cut the overlap only), or show the written-out version in the skill; `along="edge"` is refused for a non-corner, and only the error text said `along="+z"`.
- Wanted: pilot holes in an end's edge (`Holes` through its edge face) next to a rebate. Had to write: a `Tool` per screw cut into both side and end. Fix: the `invalid-solid` message ("cuts front into 4 pieces") does not say the cause. The rebate's meeting is computed from the end's body with its holes, so a hole in the overlap leaves wood stubs in the side. A line in the skill or the message, or ignoring holes when building the meeting, would have saved two cycles.
- Wanted: a wood screw and a dowel in the catalog. Had to write: a custom `Bolt(...)` with dummy nut dimensions, and a plain 32mm param for the dowel. Fix: add wood screws and dowels (metric sizes) to `aicad catalog`.
- Wanted: to gap-check a screw's reach against the end (head seat, tip). Had to write: `aicad measure bbox(tool_tote.screws_cl_front[0])` and `.removed` volumes, plus a param check on the bite. Fix: let `gap`/`distance` read a `Tool`'s faces, or give a `Tool` ports.
- Wanted: `stress ** 3`, or arithmetic on lengths in a check. Had to write: divide by `mm` to get floats (`Quantity ** int` raises `TypeError`). Fix: document `Quantity` arithmetic (and that `/ mm` gives a number).
- Wanted: a dowel along x as a plain cylinder. Had to write: `Datum.frame(normal="+x")` plus an `Extrude`, since `Cylinder` is z-only and `.at(turn=)` turns only about z. Fix: an `axis=` on `Cylinder`, or a placement turn about y.
- Wanted: to see which params `--strict` does not perturb. Had to read: a long "not perturbed" list. Module constants (`T`, `LIP`) are never perturbed, so a check against them can pass forever. Fix: say it in the strict output or the skill.
- Wanted: a tote or carry-handle recipe. Had to write: a dowel handle sized from the project's `[fits]` clearance, with bending and air-under-handle checks, from my own rules (typical, labelled). Fix: a decisions section for boxes with handles. mounting-and-bracing is listed for a handle's `load="up"`, but every item is about brackets, hooks and cleats, so it is mostly not applicable.
- Wanted: the build order for a bottom in four grooves with rebated corners. Had to write: it in the objections. Fix: a decisions note on assembly order, and a way to show a reach or removal on the model rather than argue it.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/tool_tote-1/project/out/tool_tote-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/tool_tote-1/project/out/tool_tote-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/tool_tote-1/project/out/tool_tote-iso-section-xz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/tool_tote-1/project/out/tool_tote-iso-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/tool_tote-1/project/out/tool_tote-iso-section-xy-45mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/tool_tote-1/project/out/tool_tote-iso-section-xy-15mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/tool_tote-1/project/out/tool_tote-right-section-yz-241mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/tool_tote-1/project/out/tool_tote_fingered-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/tool_tote-1/project/out/compare/compare.png`

Project files: `project.toml`, `.gitignore`, `parts/tool_tote.py` (main part), `options/tote_finger.py` (finger option, kept out of `parts/`) under `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/tool_tote-1/project/`.