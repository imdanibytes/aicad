# Tool tote (session tool_tote-1): woodwork, pine

## Result

- **Builds:** yes. `aicad build parts/tool_tote.py` gives no errors and an empty diagnostics list in `--json`, so no `deprecated` diagnostic.
- **Checks passing:** 23/23.
  - 15 `no_interference` checks, one per pair of the 6 parts.
  - 2 `gap` checks on the inside faces (464mm between the ends, 204mm between the sides).
  - 1 groove-height check.
  - 5 handle checks: rail bending stress under 3 x 10kg, grip diameter, finger room under the rail, rail depth in the end boards, and the hole's share of the upright.
  - `aicad test` passes.
- **Warnings:** none in the normal build. `aicad test --strict` raises one `check-never-fails`, on "the bottom's groove starts 4mm or more above the walls' bottom edge (typical)".
  - I kept it. The 4mm limit is the lip-thickness rule; `raised` is 10mm on purpose, so the tote's walls have a stout lip under the groove and survive being knocked about. Perturbing it by ±10% (and the other params) cannot reach the limit.
  - The other checks do respond. Building with `-o tool_tote.handle_d=31.5mm` fails the bending check. `handle_d=38.5mm` and `upright=68.4mm` fail the hole-share check. `wall=16.2mm` fails the rail-depth check.
- **Edit->build cycles:** about 17.
  - `NameError: Cut` (missing import).
  - Inline `Datum` refused (`unassigned-feature`).
  - `wood.groove(clearance=)` refused on the end board as "not a box" (twice). Found by probing the end as a plain `Box`, then rebuilding it as a Box plus two cuts.
  - Cut `no-effect`: the plane's normal pointed away from the body. The message named the cause.
  - Added ports, which made the build list `mounting-and-bracing`.
  - Two refactors (params, hooks).
  - A shoulder bug: the notch was offset 10mm in z, so the end sat 1mm under the rim at the corner. Found by measuring `bbox(c_fl_meeting)` = 159mm tall, then fixed.
  - A `check-never-fails` strict warning on the upright check, fixed by making the upright 76mm.
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing (listed because of the `grip` port's load).
- **Matches the conventional design:** yes.
  - It is the open-top tote: two long pine sides, two tall end boards shaped as an upright with 45deg shoulders, a round rail between the uprights, and a bottom floating in grooves.
  - Corners are hand-sawn rebates, glued and pinned.
  - The bottom is pine plywood, not solid pine. I chose that because the kit's groove cannot model swelling room for a solid panel (see Friction). The user said "in pine", so this is an assumed departure, marked in the docstring.

## Design

Pieces, all `process = "none"`; each part states its own material (the project default is pine).
- **front, back** (`Side`, pine, 500 x 160 x 18): each is rebated at both ends. The end boards sit in the rebates, glued and pinned.
- **left, right** (`End`, pine, 18mm thick, 222mm wide, 292.5mm tall): each sits in a `wood.rebate` in both sides, with a blind 35mm hole 12mm deep for the rail (`Cut(end, by=handle)`).
- **bottom** (`Bottom`, plywood, 476 x 216 x 9): floats unglued in a `wood.groove` in all four walls, with 0.2mm clearance. The groove is 10mm above the walls' bottom edge.
- **handle** (`Handle`, pine, 35mm diameter x 488mm): glued 12mm into each end board. Its axis is 90mm above the rim.
- **tool_tote** (`Assembly`) places them.

Loads (ports).
- `bottom.tools`: load down.
- `handle.grip`: load up.
- `foot` on the bottom edge of each side and end: load up.

Options (in `options/`, outside `parts/`, so `aicad test` does not build them). `aicad compare parts/tool_tote.py options/tool_tote_divider.py options/tool_tote_divider_finger.py` wrote `out/compare/compare.md`.

| option | size | mass | note |
|---|---|---|---|
| chosen: rail between tall ends, rebated | 500 x 240 x 292.5mm | 3271g | 23/23 checks |
| divider board with a hand hole (dado in each end), rebated | 500 x 240 x 230mm | 3680g (+410g, 12%) | splits the box into two 93mm compartments |
| divider box with finger joints | 500 x 240 x 230mm | 3680g | same mass; ends run the full 240mm |

- **Handle choice:** I chose the rail because the divider is heavier, splits the box, and needs a hand hole sawn out. The rail needs only a drill and a saw.
- **Corner choice:** I chose rebates because the user has a hand saw, and a finger joint needs a table saw and a jig.
- **Finger joint on the chosen layout:** `wood.finger_joint(front, left)` is refused (`bad-joinery`: "a finger joint needs both boards to end level") because the end boards stand 132mm above the sides. The finger option is therefore modelled on the divider box, where the ends stop at the rim.

Departures from a skill's convention:
- The bottom is plywood rather than solid pine (see above).
- The brads that pin the corners are named in the bill of materials, with no holes modelled (they are driven, not drilled).
- `aicad` has no hand or grip-by-hand concept, so the grip load is stated on the rail's curved side, which no lint reads.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake block marks purpose, load, length, width and height, handle, plain or fancy, material, tools and finish as given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists 3 options with the compare numbers. The two structures (rail vs divider, rebate vs finger) are modelled in `options/tool_tote_divider.py` and `options/tool_tote_divider_finger.py`, and compared as shown in Design.
- `designing-an-object/pieces`: **holds**. One Part per piece (Side x2, End x2, Bottom, Handle), each with its material, placed by the `ToolTote` Assembly. `aicad inspect` shows every part's process and material.
- `designing-an-object/loads`: **holds**.
  - `aicad inspect` lists the ports: `bottom.tools` load -z (down), `handle.grip` load +z (up), and `foot` +z (up) on the sides and ends.
  - The build has no `load-unsupported`, `load-on-brace` or `port-obstructed` diagnostic.
  - There is no hole-pattern port.
- `designing-an-object/skills-answered`: **holds**. Every item of the three skills is answered on this list.
- `designing-an-object/checks-pass`: **holds**. `aicad test` reports ok, 23 checks passed, with no warnings. The one strict note is explained under Warnings.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See Design and Friction.
- `making-joints/corner-joint`: **holds**. All four corners are `wood.rebate(...)` (`c_fl`, `c_fr`, `c_bl`, `c_br`, lines 195-198 of `parts/tool_tote.py`), each with a reason. `aicad measure ... "bbox(tool_tote.c_fl_meeting)"` = 18 x 9 x 160mm, so the rebate is t/2 = 9mm.
- `making-joints/plywood-corner`: **not applicable**. The corners are pine. The only plywood is the bottom panel, which meets no corner.
- `making-joints/bottom-groove`: **holds**. `g_front`, `g_back`, `g_left` and `g_right` are `wood.groove` in all four walls, with 0.2mm clearance and the reason "floats in a groove, unglued". `bbox(tool_tote.g_front_meeting)` = 476 x 6 x 9mm, so the groove is t/3 = 6mm deep, 10mm up from the walls' bottom edge. The section render `out/tool_tote-iso-section-yz.png` shows it.
- `making-joints/shelf-housed`: **not applicable**. There is no carcass shelf. The bottom is a box bottom in four grooves, with the walls running 10mm (`raised`) below it.
- `making-joints/back-rebated`: **not applicable**. It is not a carcass with a back.
- `making-joints/depth-limit`: **holds**. There is no `bad-joinery` error. The rebate is 9mm (t/2, allowed up to 2/3) and the groove is 6mm (t/3, allowed up to 1/2).
- `making-joints/sliding-lid`: **not applicable**. There is no lid.
- `making-joints/hinged-lid`: **not applicable**. There is no lid.
- `making-joints/front-rail`: **not applicable**. There is no rail across a shelf. The round handle is not that rail.
- `mounting-and-bracing/load-stated`: **holds**. The hand's lift is `handle.grip` load="up". The tools' weight is `bottom.tools` load="down" on the bottom's top face. The floor is `foot` load="up" on the walls' bottom edges. There is no load-unsupported warning.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. There is no bracket, hook or shelf.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no bracket.
- `mounting-and-bracing/arm-length`: **not applicable**. There is no shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. Nothing is wall-mounted.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. There is no shelf.
- `mounting-and-bracing/hanging`: **not applicable**. It is not wall-hung.
- `mounting-and-bracing/print-orientation`: **not applicable**. It is not printed.

## Measurements

- Length 500mm (given): `aicad measure parts/tool_tote.py "bbox(tool_tote)"` = size (500, 240, 292.5)mm, min (-250, -120, 0), max (250, 120, 292.5). The sides are also `bbox(tool_tote.front)` = 500 x 18 x 160mm.
- Inside gap between the ends: `distance(tool_tote.left.inside, tool_tote.right.inside)` = 464mm (500 less 2 x 18).
- Inside width: `distance(tool_tote.front.inside, tool_tote.back.inside)` = 204mm.
- Handle: `bbox(tool_tote.handle)` = 488 x 35 x 35mm, z 232.5 to 267.5, axis at z=250. The rim is z=160, so the rail's underside is 72.5mm above the rim, enough for fingers (the check wants 50mm or more).
- Rail enters each end by 12mm: `bbox(tool_tote.hole_left)` = 12 x 35 x 35mm, removed 11545mm3 (= pi x 17.5^2 x 12).
- Bottom: `bbox(tool_tote.bottom)` = 476 x 216 x 9mm, z 10 to 19.
- Mass: `mass(tool_tote)` = 3270.93g.
- Rated load: 10kg (given), with a 3x factor on the rail; the bending check passes.

## Friction

- Wanted: a tall end board shaped by one profile extrusion, with `wood.groove(..., clearance=0.2mm)` into it. Had to write: a plain `Box` with two corner-cut `Extrude`s. The groove refused the profile end: `clearance grows a box-shaped region; ...left_meeting is not a box`, although the overlap region is a box. Fix: test the overlap region's boxiness, not the part's, or say in the message which of the two is not a box.
- Wanted: finger-jointed corners on a tote whose ends stand above the sides. Had to write: a separate divider-box option to show the finger joint. `wood.finger_joint` refuses boards that do not end level. Fix: the making-joints skill could name tall ends as the case (rebate, or a finger joint with a separate upright piece). It says nothing about totes or caddies.
- Wanted: a solid-pine bottom with 2 to 3mm of swelling room per side at the groove floor and only 0.2mm at the faces. Had to write: a plywood bottom. `wood.groove`'s `clearance` grows the cut on every face, so floor play and flank play cannot differ. Fix: a separate `floor_clearance=` on `wood.groove`, or guidance for a solid-wood bottom (the skill's numbers say "less 1mm each side" but the kit cannot cut it).
- Wanted: a hand grip load. Had to write: `load="up"` on the rail's curved side. The lints do not read curved faces, so nothing checks it, and the port made the build list `mounting-and-bracing`, whose 8 items are all inapplicable but one. Fix: say in `mounting-and-bracing` how a hand-carried object states its carrying load, or do not list the skill for a rail grip.
- Wanted: to cut a pocket from the face I placed the sketch on. Had to write: a plane on the inner face (`Datum.frame(at=(0, wall/2, 0), normal="+y")`) because `Extrude(cut=True)` runs against the plane's n. The `no-effect` message explained it, but the `Datum.frame` normal convention (n out of the face) cost one cycle. Fix: an example of a cut through a board's thickness from a datum.
- Wanted: to turn a Length into a plain number for a stress formula. Had to write: `value / mm`. The README does not say this works. Fix: one line in the README's "Lengths" paragraph.
- Wanted: `aicad test --strict` to say which perturbations failed which checks. Its "not perturbed" list included params that do drive checks (handle_d, wall, upright), which read as if they were never tried. Fix: list only params that could not be rebuilt, or say they are skipped because a kit guard refused the rebuild.
- Wanted: a compare option that is a structure change in a second file. Had to write: `options/*.py` importing `from parts.tool_tote import ToolTote`, with hook methods (`end_width`, `corners`, `make_handle`, `end_top`) in the main class so a subclass changes only what differs. It worked, but `compare` requires a subclass that overrides hooks, and nothing in the skill said to design hooks into the main class. Fix: one sentence in `designing-an-object` step 2.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/tool_tote-1/project/out/tool_tote-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/tool_tote-1/project/out/tool_tote-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/tool_tote-1/project/out/tool_tote-front-section-xz.png` (the rail in both end boards' blind holes, and the bottom in the grooves)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/tool_tote-1/project/out/tool_tote-iso-section-xy-80mm.png` (the four rebated corners)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/tool_tote-1/project/out/tool_tote-left-section-yz.png` (the rail through the upright, the bottom in the side grooves)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/tool_tote-1/project/out/tool_tote-iso-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/tool_tote-1/project/out/compare/compare.png` (and `compare.md`)