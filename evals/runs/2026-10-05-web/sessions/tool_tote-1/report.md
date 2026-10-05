# Tool tote (session tool_tote-1): none (hand woodwork), pine

## Result

- **Builds:** yes. `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/tool_tote-1/bin/aicad build parts/tool_tote.py --root .../project` gives "ok — 26 checks passed" with no error, no warning and no `deprecated` diagnostic. `aicad test .../project` passes (1 part).
- **Checks passing:** 26/26.
  - 15 `no_interference` pairs among the 6 parts.
  - A `gap()` of the two end panels' outer faces, 499 to 501mm (the given length).
  - Handle checks: grip 30 to 45mm across, 120mm or more of free grip, underside 50mm or more clear of the sides' top, 25mm or more of wood over the hole, bending stress of the dowel at 10kg x2 under 1/5 of pine's modulus of rupture.
  - Bottom checks: bending stress of the 6mm plywood across its span, groove 4mm or more above the wall's bottom edge, 12mm of pine left behind each groove.
  - Screw checks: bite of two thirds or more of the screw into the end grain, and 10mm or more from the groove and the top edge.
- **Warnings:** none. No `allow()` used.
- **Edit->build cycles:** 11.
  1. First build: `no-effect` on the handle hole. A cut `Extrude` needs its plane's n pointing out of the body; I had it pointing in. The message named the cause and I flipped the normal.
  2. Fixed, builds.
  3. `bad-feature-args`: `Holes(...).through()` takes a face, not a `Datum`. Fixed with a loop of circle `Extrude(cut=True)`.
  4. Builds.
  5. Ports added; builds.
  6. `unknown-param`: a bool is not a param, so I used `side_kind` / `end_kind` class attributes.
  7. Builds, 26 checks.
  8. `options/finger.py`: `bad-joinery` from `wood.finger_joint` (gable end taller than the side).
  9. Wrote the fingers out with `meeting` + `slabs`: error `slabs(along="edge")` "not a corner".
  10. `along="+z"` builds.
  11. Docstring and bottom port; builds.
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing. `mounting-and-bracing` is listed because of the loads I state on the handle's curved faces (the build says "load across handle.grip, left/right.handle_seat").
- **Matches the conventional design:** yes, with two departures.
  - Gable end panels, a dowel handle between them, sides and a bottom: the classic carpenter's tote.
  - Departure 1: a 6mm plywood bottom floating in grooves (the `making-joints` box convention). Many tote plans screw a pine board on instead. The user said "in pine", so this is a departure by the author, justified in the docstring.
  - Departure 2: the handle is glued through the end panels with no pin or cross-peg (construct101 pins it). That is the author's choice; the glued area of about 1800mm² per end is far above the load.
  - The language did not block the design. The only language limit is that `wood.finger_joint` cannot do a gable end.

## Design

**Pieces** (all `process = "none"` from `[project]`; materials declared per part):
- `End` x2: pine, 18 x 250 x 300mm gable. Rebated to the sides, screwed. Holds the handle in a 32.15mm through hole (`fit(32mm,"close")`, the cut `Extrude`, `left.seat`).
- `Side` x2: pine, 18 x 482 x 170mm. Its ends sit 9mm into the end panels' rebates (`wood.rebate(end, side)` x4), glued. Pilot holes are drilled in its end grain.
- `Bottom`: plywood, 6mm, 476 x 226mm. Floats in a groove in all four walls (`wood.groove` x4, 0.2mm clearance, 10mm up).
- `Handle`: pine dowel, 32mm x 500mm. Glued through both end panels, flush with their outsides.
- Screws: 12 x 4 x 40mm, 3 a corner. Modelled as 4.5mm clearance holes in the end panels' lips (custom `WOOD4` Bolt, `clearance()`) and 2.5mm pilot holes 31mm deep in the sides.

**Options:**
1. Rebated, glued and screwed corners (chosen). A saw and a chisel cut them, and the user has those.
2. Finger joints, `options/finger.py`, written out with `meeting` + `Cut` + `slabs`.
3. Plain screwed butt: rejected, not modelled.
- `aicad compare parts/tool_tote.py --option "finger options/finger.py"`: both are 500 x 250 x 300mm with 6 parts and no lints. Rebated is 3426.93g with 26/26 checks; fingered is 3428.88g with 24/24 (no screw checks). The numbers do not separate them, so the user's tools decide: 9 fingers x 4 corners need a table saw and jig.
- The bottom was considered as a groove against a screwed pine board; the groove was chosen.

**Departures from a skill's convention:**
- The plywood bottom, as above.
- The dowel handle, which no kit call covers: it is a written-out hole in each end panel.
- The finger option is written out because the kit refuses a gable end.

## Check items

- `designing-an-object/intake`: **holds**. The docstring of `parts/tool_tote.py` records purpose, load, plain or fancy, size, material, tools and fixings, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists 3 options and the choice. Both plausible structures are modelled (`parts/tool_tote.py` and `options/finger.py`). It cites `aicad compare` (3426.93g, 26/26 vs 3428.88g, 24/24).
- `designing-an-object/pieces`: **holds**. 6 Parts (End x2, Side x2, Bottom, Handle) with material each (pine, pine, plywood, pine); the process comes from `[project]`. `ToolTote` is an Assembly.
- `designing-an-object/loads`: **holds**.
  - `aicad inspect` shows `floor` load +z (up) on both sides and both ends.
  - It shows `tools` -z (down) on `bottom`, `handle_seat` +z (up) on each end, and `grip` +z (up) on the handle.
  - There is no `load-unsupported` warning.
  - There is no hole-pattern port.
- `designing-an-object/skills-answered`: **holds**. Every item of the three skills is answered below.
- `designing-an-object/checks-pass`: **holds**. Build ok, 26/26, no warnings, `aicad test` passes.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The Design section and the docstring's Departures paragraph.
- `making-joints/corner-joint`: **holds**. The four corners are `wood.rebate(end, side, reason=...)`: `corner_fl`, `corner_fr`, `corner_bl`, `corner_br`. Section `out/tool_tote-top-section-xy-35mm.png` shows the side's end sitting in the notch behind the lip.
- `making-joints/plywood-corner`: **not applicable**. The only plywood is the floating bottom, which has no corner joint (it sits in grooves). The pine corners are rebates.
- `making-joints/bottom-groove`: **holds**. `wood.groove` on all four walls (`groove_f_front`, `groove_b_back`, `groove_l_left`, `groove_r_right`), reason "floats ... unglued". Section `out/tool_tote-right-section-yz.png` shows it. `bbox(tool_tote.bottom)` = z 10 to 16mm, in the groove.
- `making-joints/shelf-housed`: **not applicable**. There is no fixed shelf and it is a box, not a carcass; the bottom floats in grooves with the walls running 10mm past its lower edge (`raised` 10mm; check "groove 4mm or more above the bottom edge").
- `making-joints/back-rebated`: **not applicable**. No carcass back.
- `making-joints/depth-limit`: **holds**. No `bad-joinery`. The rebate is 9mm (t/2, limit 2/3) and the groove 6mm (t/3, limit 1/2). The check "each wall keeps 12mm of pine" holds.
- `making-joints/sliding-lid`: **not applicable**. Open top, no lid.
- `making-joints/hinged-lid`: **not applicable**. Open top, no lid.
- `making-joints/front-rail`: **not applicable**. No shelf and no rail.
- `mounting-and-bracing/load-stated`: **holds**. See `loads` above. Loads are in each part's own axes, pointing into the face, and no `load-unsupported` or `load-on-brace` fires.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. No bracket or hook arm. The nearest thing is the dowel, whose seat port is loaded "up" with no `port-obstructed`.
- `mounting-and-bracing/brace-below`: **not applicable**. No bracket or brace.
- `mounting-and-bracing/arm-length`: **not applicable**. No shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. Nothing is mounted on a wall.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. No shelf bracket.
- `mounting-and-bracing/hanging`: **not applicable**. Not wall-hung; there is no cleat.
- `mounting-and-bracing/print-orientation`: **not applicable**. Wood, not printed.

## Measurements

- Length about 500mm (given): `aicad measure parts/tool_tote.py "bbox(tool_tote)"` gives size (500, 250, 300)mm. `"distance(tool_tote.left.outer, tool_tote.right.outer)"` gives 500mm. The `gap()` check on the same two faces passes at 499 to 501mm.
- The assumed sizes also measure as built:
  - `"bbox(tool_tote.front)"` gives 482 x 18 x 170mm; sides' top is at 170mm.
  - `"bbox(tool_tote.handle)"` gives 500 x 32 x 32mm, z 242 to 274mm, so the underside clears the sides' top by 72mm.
  - `"tool_tote.left.seat.side.diameter"` gives 32.15mm, against the dowel's 32mm.
  - `"bbox(tool_tote.bottom)"` gives 476 x 226 x 6mm, z 10 to 16.
  - `"tool_tote.left.screw_0.side.diameter"` gives 4.5mm.
  - `"bbox(tool_tote.front.pilot_right)"` gives a 31mm deep, 2.5mm hole.
  - `"mass(tool_tote)"` gives 3426.93g (handle 221g, bottom 387g).

## Friction

- Wanted: a finger-jointed corner under a gable end panel (`wood.finger_joint`). Had to write: the fingers out by hand with `meeting(end, side)`, `m.slabs(count=9, along="+z")`, `Cut(end, by=fingers[0::2])` and `Cut(side, by=fingers[1::2])`. Fix: let `finger_joint` accept a taller board (read only the overlap), or document this recipe. `slabs(along="edge")` was refused with "not a corner" for a meeting the kit also called a corner, and the docs do not say `along="+z"` is the substitute.
- Wanted: to cut the handle hole from the inner face (`Extrude(cut=True)` on a `Datum.frame`). Had to write: normal `+y` at the face, after one `no-effect` error. The README says a solid extrude goes along n and a cut against n, but not that a cut's plane needs n pointing out of the body. Fix: one sentence in `aicad help features`.
- Wanted: `Holes(d, at=[...]).through(datum)` for holes on an outline whose face centroid is not the middle (the gable). Had to write: a loop of circle `Extrude(cut=True)` on a `Datum.frame`, via `self.add`. Fix: let `Holes.through` take a `Datum`.
- Wanted: a plain bool or int as a constructor argument for an option (`screwed=False`). Had to write: class attributes plus `side_kind` / `end_kind` and a subclass per option. The `unknown-param` error explained this well, but a README example of "an option as a subclass" for a wood part would have saved a cycle.
- Wanted: a wood screw in the catalog, and a pilot-hole helper. Had to write: a custom `Bolt(name="WOOD4", ..., nut_af=7mm, nut_h=3.2mm)` with dummy nut values, and a literal `PILOT = 2.5mm` with a web source. Fix: a catalog wood screw (#8 / 4mm) with clearance and pilot sizes.
- Wanted: a round-tenon or dowel joint for the handle in the wood kit. Had to write: a cut `Extrude` sized `fit(d, "close")`, with the dowel placed by `.at()`. Fix: `wood.dowel(a, b)` or a documented recipe.
- Wanted: stress arithmetic in a `check()`. `Length * Length` raises `UnitError` ("no area quantities yet"), so I did the sums in plain floats with `x / mm`. Fix: say in the checks docs that `/ mm` gives a float.
- Wanted: to state that the object is carried, without `mounting-and-bracing` being listed. The loads I stated on the handle's curved faces list that skill (a bracket-and-wall skill), and 7 of its 8 items are not applicable. Fix: do not list it for a load on a curved face, or give a "carried by hand" case.
- Wanted: a measured hand clearance. `distance(handle.grip, side.top)` returned 122mm, the nearest point of a curved face to a side's top edge, which is not the vertical gap (72mm). I used a `check()` from the params. Fix: `gap` along an axis.
- Wanted: from `aicad compare`, strength or joint difference between rebated and fingered corners. It gave only mass, parts, checks and lints (3426.93g vs 3428.88g), so the "why" rests on tools, not numbers. Fix: a joint-glue-area row.
- Web, looked for and not found:
  - A metric cutting list with standard pine thicknesses for a 500mm tote. Canadian Woodworking and Common Woodworking returned 403.
  - A source for finger clearance under a handle (the 50mm is assumed, labelled typical).
  - A strength figure for a glued dowel in a pine end panel; I checked the load qualitatively only.
  - Sources found and used:
    - https://woodworkersinstitute.com/how-to-make-a-simple-tool-tote/ (25mm of wood over the hole; nailed rebate; pine)
    - https://www.construct101.com/tool-tote-plans/ (1x8, dowel handle, screws and glue)
    - https://www.ccohs.ca/oshanswers/ergonomics/handtools/tooldesign.html (30 to 45mm grip, about 120mm length)
    - https://whatdrillbit.com/pilot-hole-size-for-8-screw
    - https://www.mdpi.com/1999-4907/15/3/567 (Scots pine modulus of rupture 83MPa)
    - https://shanonply.com/product/avron-baltic-birch-plywood/ (30MPa across the grain)

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/tool_tote-1/project/out/tool_tote-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/tool_tote-1/project/out/tool_tote-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/tool_tote-1/project/out/tool_tote-top-section-xy-35mm.png` (corner rebate and screw holes)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/tool_tote-1/project/out/tool_tote-iso-section-xy-85mm.png` (corners)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/tool_tote-1/project/out/tool_tote-front-section-xz.png` (handle through both ends, bottom in its grooves)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/tool_tote-1/project/out/tool_tote-right-section-yz.png` (handle in the panel, bottom in the side grooves)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/tool_tote-1/project/out/tool_tote-right-section-yz-m241mm.png` (rebate faces and the screw holes)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/tool_tote-1/project/out/finger_tote-from+x-y+z.png` (option 2)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/tool_tote-1/project/out/compare/compare.png` and `compare.md`