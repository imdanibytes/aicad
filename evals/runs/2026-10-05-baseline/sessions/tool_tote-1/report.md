# Tool tote (session tool_tote-1): hand-made woodwork (process "none"), pine

## Result

- **Builds:** yes. `aicad build parts/tool_tote.py` is ok with no diagnostics, so no `deprecated` one either.
- **Checks passing:** 27/27, and `aicad test` on the project passes (1 part). The checks are:
  - `no_interference` over all 15 pairs of the six parts;
  - 2 `gap()` checks, the dowel's glue line in each end's hole (0.05 to 0.15mm, measured 0.1mm);
  - the handle's bending stress under 10kg doubled for shock, 7.1MPa against a 10MPa limit;
  - the bottom's bending stress across its grain;
  - the hand clearance under the handle (99mm against 90mm or more);
  - the wood over the hole (29mm against 24mm or more);
  - the dowel's diameter range;
  - the groove's height above the walls' bottom edge, the bottom's shyness across the grain, and three screw rules (penetration, edge distance, skin thickness).
  I overrode `handle_z` and `handle_d` once to confirm the checks fail when they should (3 failed).
- **Warnings:** none.
- **Edit->build cycles:** 7.
  - Cycle 1: one real failure, `unassigned-feature` (an inline `Datum` under the dowel's circle). The error text gave the fix, so I assigned the datum to `self`.
  - Cycle 2: refactored the Parts for an option file (`SCREWED`, `SIDE`/`END`, `corners()`).
  - Cycle 3: added the 25 `checks()`.
  - Cycles 4 to 7: docstring and tidy edits.
  - The option file had 2 failures of its own:
    - `wood.finger_joint` refused unlevel boards (`bad-joinery`). I wrote the fingers out with `meeting` and `m.slabs`.
    - `slabs(along="edge")` was refused with "no corner edge". The message suggested `along="+z"`.
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing.
- **Matches the conventional design:** yes, with one reservation. It has:
  - rebated, glued and screwed corners, which a hand saw makes;
  - a bottom floating in grooves in all four walls;
  - tall ends carrying a round dowel handle along the middle;
  - the handle's load path stated.
  The reservation is that real totes often shape the ends (tapered top, cut-away corners) and break the edges. Mine are plain rectangles, since the user said nothing fancy. That is my choice, not a language limit. Nothing is missing from aicad for this object, apart from the friction below.

## Design

Pieces (one Part each, process "none", material pine; the project default is "none" and "pine" and each part also names its own material):
- **`front` and `back` (Side):** 500 x 140 x 18mm, grain horizontal. Each is rebated at both ends (`wood.rebate`, 9mm = t/2) to take an end. It is glued and screwed to the end through its outer 9mm skin: 2 x 4mm wood screws per corner, 8 in all, modelled as clearance holes in the side and 3mm pilots in the end's edge.
- **`left` and `right` (End):** 182 x 300 x 18mm, grain vertical. Each sits in the sides' rebates. It carries a 32.2mm hole (`fit(32mm, "clearance")`) for the handle, 255mm up.
- **`bottom`:** 476 x 174 x 12mm, grain along its length. It floats unglued in a groove in all four walls (`wood.groove` on each), its lower edge 10mm above the walls' bottom edge. It is cut 1mm shy each side across the grain.
- **`handle`:** a 500mm x 32mm pine dowel, glued in the two end holes and flush with the outside faces.

Options:
1. **Rebated corners (chosen).** They need only the user's tools (saw, drill, clamps).
2. **Finger-jointed corners.** Modelled in `options/tote_finger.py`, outside `parts/`.
   - `aicad compare parts/tool_tote.py options/tote_finger.py` gives:
     - Both are 500 x 200 x 300mm with 6 parts, and every check and lint passes.
     - The mass is 3119.56g for the rebate against 3178.23g for the fingers (59g more).
     - The differences are the 4 corner joints (the finger corners show "none" because they are written out), the ends 182 against 200mm wide, and the screw holes.
   - The choice therefore rests on tools, not weight, since the user has no table saw or jig.
3. **Plain glued butt corners.** Rejected: end grain does not glue.
4. **Handle: dowel against a flat housed bar.** I chose the dowel (conventional, a drill makes the holes). I did not model the bar, so that option has no `compare`.

Load path:
- The hand lifts the dowel (`handle.grip`, load "up").
- The dowel pulls up on the top of each end's hole (`seat`, "up").
- Each end carries its half through screws and glue into the sides.
- The sides carry the bottom through the grooves.
- At rest the tote stands on the sides' and ends' bottom edges (`foot`, "up"), with the contents on `bottom.top` ("down").

Departures from a skill's convention:
- None from making-joints.
- The wood screws are not in the catalog, so I used a custom `Bolt` WOOD4 with the maker's numbers.
- mounting-and-bracing is listed but is about wall brackets and hooks, so only `load-stated` applies.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake block has purpose, load, plain or fancy, length, size, process and material, tools, fixings and stock, each marked given or assumed, and a bill of materials.
- `designing-an-object/options`: **holds**. The docstring lists four options (rebate chosen, finger, butt, dowel against bar) with the reasons. The rebate and finger structures are both modelled and the why cites the `aicad compare` numbers above.
- `designing-an-object/pieces`: **holds**. `aicad inspect` shows six Parts, each with process "none" and material pine, and the `Tote` Assembly places them with `.at()`.
- `designing-an-object/loads`: **holds**. `aicad inspect` lists `front.foot`, `back.foot`, `left.foot`, `right.foot` and `left.seat`/`right.seat` (all +z, up), `bottom.top` (-z, down) and `handle.grip` (+z, up). The build has no `load-unsupported`, `port-obstructed` or `load-on-brace` warning.
- `designing-an-object/skills-answered`: **holds**. Every item of the three skills is answered below.
- `designing-an-object/checks-pass`: **holds**. The build is ok, 27/27 checks pass, there are no warnings, and `aicad test` passes.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See Design: no departure from the skills; only the custom screw `Bolt`.
- `making-joints/corner-joint`: **holds**. All four corners are `wood.rebate(side, end, reason=...)`, in `Tote.corners()` (`rl`, `rr`, `bl`, `br`). `aicad measure parts/tool_tote.py "bbox(tote.rl_front)"` gives a 18 x 9 x 140mm rebate.
- `making-joints/plywood-corner`: **not applicable**. There is no plywood; every part is pine.
- `making-joints/bottom-groove`: **holds**. `wood.groove(wall, bottom, clearance=0.2mm)` is on all four walls (`gf`, `gb`, `gl`, `gr`). The reason string says it floats unglued. `aicad measure ... "bbox(tote.gf_front)"` gives a 5.2mm deep, 12.4mm wide groove from z=9.8mm. Section: `out/tote-front-section-xz.png`.
- `making-joints/shelf-housed`: **not applicable**. There is no shelf and it is a box, not a carcass. The bottom is the box bottom, in grooves, per `bottom-groove`. The walls also run 10mm below it.
- `making-joints/back-rebated`: **not applicable**. There is no carcass back.
- `making-joints/depth-limit`: **holds**. The build has no `bad-joinery`. The rebate is 9mm (t/2, limit two thirds). The grooves are 5.2mm in the sides and 6.2mm in the ends, against a 9mm limit (`bbox(tote.gl_left)` is 6.2mm).
- `making-joints/sliding-lid`: **not applicable**. There is no lid; the top is open.
- `making-joints/hinged-lid`: **not applicable**. There is no lid.
- `making-joints/front-rail`: **not applicable**. There is no rail.
- `mounting-and-bracing/load-stated`: **holds**. Every carrying or carried port states `load=` in its own axes: the `foot` ports "up", `seat` "up", `grip` "up", `bottom.top` "down". None of them gets a `load-unsupported` warning.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. There is no bracket, hook or shelf.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no bracket.
- `mounting-and-bracing/arm-length`: **not applicable**. There is no shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. It is not wall-mounted.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. There is no shelf bracket.
- `mounting-and-bracing/hanging`: **not applicable**. It is not hung on a wall, so there is no cleat.
- `mounting-and-bracing/print-orientation`: **not applicable**. It is woodwork, not printed.

## Measurements

The user gave "about 500mm long", "carry maybe 10kg", pine, and basic tools (saw, drill, clamps).
- Length 500mm: `aicad measure parts/tool_tote.py "bbox(tote)"` gives size (500mm, 200mm, 300mm). The ends are 300mm tall and the sides 140mm: `bbox(tote.left)` gives 18 x 182 x 300mm, `bbox(tote.front)` gives 500 x 18 x 140mm.
- Handle: `"bbox(tote.handle)"` gives 500 x 32 x 32mm, axis at z=255. `"tote.left.hole.wall.diameter"` gives 32.2mm. `"distance(tote.handle.grip, tote.right.seat)"` gives 0.1mm.
- Bottom: `"bbox(tote.bottom)"` gives 476 x 174 x 12mm at z=10 to 22.
- Mass: `"mass(tote)"` gives 3119.56g empty (handle 221g).
- The 10kg load (a check, not a measure): the handle's stress is 7.1MPa under 10kg doubled, against the 10MPa check, and the bottom's is well under 2MPa.
- Tools: the saw and drill make everything, since there are no fingers or machined housings.

## Friction

- Wanted: a finger-jointed corner where the end is taller than the side (the compare's second option). Had to write: the fingers out with `meeting` and `m.slabs(pitch=T, along="+z", odd=True)` plus a `Cut` per board. `wood.finger_joint` refuses unlevel boards, and `slabs(along="edge")` refused this overlap. Fix: let `finger_joint` take an end that stands proud, or say in the making-joints skill that a taller end needs writing out, with the `slabs` recipe.
- Wanted: a horizontal dowel (a cylinder along x). Had to write: an `Extrude` of a `Sketch.circle` on an assigned `Datum.frame(normal="+x")`. `Cylinder` is only vertical, and the inline-datum refusal cost a cycle. Fix: an axis argument on `Cylinder`, or a worked example of a horizontal rod in the README or the making-joints skill.
- Wanted: a wood screw and a dowel in the catalog. Had to write: a custom `Bolt` "WOOD4" with clearances, and a 0.75d pilot as a number I derived. `aicad catalog dowel` and `aicad catalog screw` give nothing. Fix: add wood screws and dowels to the catalog (the skills already say M7a), or give the pilot rule in `fitting-parts/resources/numbers.md`.
- Wanted: the real headroom between the handle and the sides' top as a `gap()`. Had to write: a `check()` from params. `gap()` reads the nearest points, 125mm to the side's inner edge, not the 99mm vertical clearance. Fix: a note in making-joints or fitting-parts that `gap()` between a round part and a flat face is nearest-point, with a pointer to using a `check()`.
- Wanted: `aicad measure "bbox(tote.front.cut_by[gf_front])"`, as the making-joints skill shows for the hinge mortises. Got `unknown-path`: the keys are named by the meeting (`gf_meeting`). Had to write: `bbox(tote.gf_front)`. Fix: make the skill's example path match the registered keys, or accept the Cut's own name.
- Wanted: `aicad compare` to list a written-out finger joint as a joint. It shows `wood.rebate` against "none" for the finger option, because the joint is a Cut, not a kit call. Fix: list the `Cut` or `meeting` pairs in the differences.
- Wanted: `check()` arithmetic on lengths without guessing. Had to write: `value / mm` to get a float for the stress formulas, found by trying. Fix: the README could say a Length divided by `mm` is a float.
- Wanted: mounting-and-bracing not to be listed for a free-standing box. It is listed because the build states `load=` on a carried object, and 7 of its 8 items are wall-bracket items to mark not applicable. Fix: list it only for a load across a wall face or one of its lints, as the skill's own `matches` line says.
- Wanted: a strength check (a dowel's bending, a bottom's span), because the user gave 10kg and "knocked about". Had to write: my own stress formulas as `check()`s with typical limits labelled. aicad has none, and the skills only give shelf-span numbers. Fix: a strength note in making-joints or `resources/numbers.md` (allowable stresses for pine, a dowel's span rule).

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/tool_tote-1/project/out/tote-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/tool_tote-1/project/out/tote-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/tool_tote-1/project/out/tote-iso-section-xz.png` (the handle in its end holes, and the bottom in its grooves)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/tool_tote-1/project/out/tote-front-section-xz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/tool_tote-1/project/out/tote-iso-section-yz-m241mm.png` (a section through the end: the rebate skin, screws and pilots, and the hole)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/tool_tote-1/project/out/tote-iso-section-yz-m240mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/tool_tote-1/project/out/tote-iso-section-yz.png` (through the bottom's side grooves)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/tool_tote-1/project/out/tote-iso-section-xy-35mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/tool_tote-1/project/out/tote-top-section-xy-35mm.png` (a plan section through the four rebated corners at screw height)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/tool_tote-1/project/out/tote-right-section-xy-35mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/tool_tote-1/project/out/compare/compare.png` (the rebate against finger comparison sheet; its text is `out/compare/compare.md`)