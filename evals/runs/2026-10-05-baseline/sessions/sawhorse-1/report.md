# Sawhorses (session sawhorse-1): none (joinery), pine

## Result

- **Builds:** yes. `aicad build parts/sawhorse.py` says "ok — 43 checks passed". It has no diagnostics at all, so no `deprecated` one. `aicad test` says "ok — 1 part passed".
- **Checks passing:** 43/43. They cover:
  - 20 `no_interference` checks: the beam against each of the 4 legs, the two legs of each frame, and the head against the rung, per horse, plus horse a against horse b.
  - Beam bending: under 8N/mm2, with the 1.5kN load assumed.
  - Beam deflection: at most span/300.
  - Leg Euler buckling: at least 10x the leg's axial load.
  - Rung tie: its pull is within the capacity of the 2 screws a leg has in it.
  - Splay: 15 to 20deg. Lean: 10deg or less.
  - Stance: across and along, each at least 3/4 of the height.
  - Tip-over: a sideways push held with a factor of 2.
  - Notch depth: at most a third of the head's depth.
  - Screw penetration: the 5x70 and the 5x120.
  - Cutting list: every piece fits a 2.4m length.
- **Warnings:** none.
- **Edit->build cycles:** 15 (7 failed builds, 8 clean).
  - Fix found from the error text:
    - Polygon points were clockwise. I wrote an orientation helper.
    - A Length times a Length is a `unit-mismatch`. I used floats.
    - `Holes.through()` refused a `Datum` (`bad-feature-args`). I used one `Extrude(cut=True)` per hole.
    - `p * h > 0` compared a Length with 0. I used `0 * mm`.
    - The notch check failed at 30mm against 89/3. I set the notch to 28mm.
  - Fix found from the refusal's measured numbers:
    - `wood.dado` was refused because the head and beam meet at 115.5deg, not a square corner. I wrote the notch out with `meeting()` and `Cut`.
    - `wood.butt` was refused for a face lap (32% of the end bearing, against the half required). I replaced it with a plain `meeting()`.
  - Fix found from a measurement: after a clean build, `aicad measure` of `foot_r1.normal` gave (0.139, 0, -0.990). The feet were tilted, so I added a `Ground` Tool that cuts them flat.
  - The other 6 cycles were clean builds that added the docstring, the process attributes and the length-formula checks.
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing
- **Matches the conventional design:** partially. It is a conventional trestle: a 2x4 beam on edge, two A-frame ends with a head, splayed legs and a rung, and a flat cut to the floor.
  - Author: a maker would more often gain each leg's top into the beam and cut compound angles on each leg. I seat the beam in the heads instead.
  - Author: the leg tops are cut in the frame's plane, not horizontal.
  - Language: the kit has no angled or lapped joint. The beam seat and the face laps are written out with `meeting()` and `Cut`, and screw heads and threads are not modelled.

## Design

The pair stands 1000mm apart (assumed). Each horse has 9 parts, so the pair has 18. Every board is pine, process none, 38 x 89mm.

- **Beam**: 1000 x 38 x 89 on edge, z 611 to 700. It sits in a 28mm housing in each head: `Cut(head, by=meeting(head, beam))`. It is glued, with one 5x120 screw down through it into each head (a 5.5mm shank hole in the beam, a 3.5mm pilot 31mm deep in the head).
- **Head** x 2 per horse: on edge across the top of the end frame, ends cut parallel to the legs. It is lapped on the legs' inner faces, glued and screwed.
- **Leg** x 4 per horse: splayed 18deg across the horse. The frame leans 8deg outward along the horse, so the legs splay both ways. The feet are sawn long and cut flat to the floor by the `Ground` Tool.
- **Rung** x 2 per horse: across the legs at 230mm up the slope. It is lapped on the legs' outer faces, so each leg is sandwiched between head and rung.
- **Screws**: 2 x 5x70 per leg per lap, with a 5.5mm shank hole through the head or rung (`clearance(WOOD_SCREW)`) and a 3.5mm pilot 32mm deep in the leg.
- **Options**:
  - A, chosen: leaning trestle ends.
  - B: upright frames, modelled with `-o lean=0deg`. Both were built and compared with `aicad compare parts/sawhorse.py --option "vertical parts/sawhorse.py -o lean=0deg"`. For the pair, A is 19287.5g and B 19109.5g, both 18 parts and 43/43 checks. Per horse, the inner feet are 920mm apart along the beam in A against 740mm in B. A's mass is 0.9% more. I chose A for the lengthwise stance and the side-view A.
  - C: legs screwed to the beam's faces. Rejected: the feet would be about 114mm apart across the horse, so it rocks sideways.
  - D: folding or hinged. Rejected: the user said it must not fold.
  - E: plywood gussets. Rejected: the user asked for 2x4.
- **Departures from a skill's convention**:
  - The `making-joints` skill covers boxes and carcasses. Nothing here is one, so its items are not applicable.
  - The face laps are screwed face to face and the beam seat is a housing. The kit's `wood.butt` is for an end on a board and refused the face lap.
  - The docstring bill of materials lists 6 x 2.4m of 2x4, 32 x 5x70 screws, 2 x 5x120 screws and PVA glue.
  - Assumed values, all in the docstring and in check names: 1.5kN person, 8N/mm2 allowable stress, E 8000N/mm2, 600N per screw, 20% sideways push. I took these from general C16 softwood practice; the skills give no timber numbers.

## Check items

- `designing-an-object/intake`: **holds**. The module docstring of `parts/sawhorse.py` records purpose, load, height, timber, fixings, tools and look, each marked (given) or (assumed).
- `designing-an-object/options`: **holds**. Options A to E are listed with the choice and why. A and B are both modelled, and the why cites the `aicad compare` numbers above.
- `designing-an-object/pieces`: **holds**. One Part per board (`Beam`, `Head`, `Leg`/`LegLeft`, `Rung`), each with `process = "none"` and `material = "pine"`. `Horse` and `Sawhorses` are Assemblies.
- `designing-an-object/loads`: **holds**. `inspect sawhorses.a` shows port `board` on the beam's top, load -z (down). It also shows ports `foot_r1`, `foot_r2`, `foot_l1` and `foot_l2` on each leg's cut flat face (`Cut(leg, by=floor).faces`), load +z (up). The build has no `load-unsupported` warning.
- `designing-an-object/skills-answered`: **holds**. Every item of the three skills is answered in this section.
- `designing-an-object/checks-pass`: **holds**. 43 of 43 checks pass and there are 0 warnings.
- `designing-an-object/measured`: **holds**. The 700mm is measured in the Measurements section below.
- `designing-an-object/explained`: **holds**. The Design section above names the departures.
- `making-joints/corner-joint`: **not applicable**. There is no box or carcass corner. The joints are a beam housing in a head (written out, `notch_r` and `notch_l`) and screwed face laps (`hl_*`, `rl_*`).
- `making-joints/plywood-corner`: **not applicable**. No plywood.
- `making-joints/bottom-groove`: **not applicable**. No box or drawer.
- `making-joints/shelf-housed`: **not applicable**. No shelf.
- `making-joints/back-rebated`: **not applicable**. No carcass back.
- `making-joints/depth-limit`: **holds**. There is no `bad-joinery` error. The only housing is the 28mm beam seat, and the check "the notch (28mm) is at most a third of the head's 89mm depth" passes.
- `making-joints/sliding-lid`: **not applicable**. No lid.
- `making-joints/hinged-lid`: **not applicable**. No lid or hinge.
- `making-joints/front-rail`: **not applicable**. No rail across a shelf. The rung is a frame tie.
- `mounting-and-bracing/load-stated`: **holds**. The `board` port has load down, and each `foot_*` port has load up, on a face at the assembly's bottom, so there is no `load-unsupported`. Each part's own `foot` port was dropped once the feet were cut flat, and the horse restates the loads on the cut faces.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. There is no bracket or hook.
- `mounting-and-bracing/brace-below`: **not applicable**. No bracket. The frame's brace is the rung and the head.
- `mounting-and-bracing/arm-length`: **not applicable**. No shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. Free-standing.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. No shelf.
- `mounting-and-bracing/hanging`: **not applicable**. Nothing hangs on a wall.
- `mounting-and-bracing/print-orientation`: **not applicable**. It is timber, not printed.

## Measurements

- Height, 700mm given:
  - `aicad measure parts/sawhorse.py "sawhorses.a.beam.body.top.center"` gives (0, -500, 700mm). For horse b, `sawhorses.b.beam.body.top.center` gives (0, 500, 700mm).
  - `"bbox(sawhorses.a)"` gives size (1006.11, 659.959, 700)mm, min z 0. `"bbox(sawhorses.b)"` gives max z 700mm.
- 2x4 section: `"bbox(sawhorses.a.beam)"` gives size (1000, 38, 89)mm.
- Feet flat: `"sawhorses.a.foot_r1.normal"` and `"sawhorses.b.foot_l2.normal"` both give (0, 0, -1). Each leg's bbox min z is 0 (`bbox(sawhorses.a.leg_r1)` and the other three).
- Stance: along, `"distance(sawhorses.a.foot_r1, sawhorses.a.foot_l2)"` = 919.611mm between the inner feet. Across, from the bbox, 656mm for horse a and 660mm for horse b, feet outer edge to outer edge.
- Pair spacing: `"distance(sawhorses.a.beam, sawhorses.b.beam)"` = 962mm between faces, so the beams are 1000mm centre to centre.
- Lean angle: `"angle(sawhorses.a.leg_r1.body.face(-y), sawhorses.a.beam.body.bottom)"` = 8deg.
- Mass: `"mass(sawhorses.a)"` = 9643.75g. The pair is 19287.5g (compare sheet).
- Screws and notch:
  - `"bbox(sawhorses.a.beam_shank_r)"` gives size (5.5, 5.5, 89)mm.
  - `"bbox(sawhorses.a.head_pilot_r)"` gives size (3.5, 3.5, 31)mm.
  - `"bbox(sawhorses.a.seat_r)"` gives depth 28mm.
  - `"sawhorses.a.hl_r1.area"` = 8281.12mm2 (head-leg lap contact). `"sawhorses.a.rl_r1.area"` = 8281.12mm2 (rung-leg lap contact).

## Friction

- Wanted: `Holes(d, depth, at=[...]).through(datum)` for screw holes on a tilted or trapezoid face, because a face's (u, v) starts at its centroid. Had to write: one `Extrude(Sketch.circle(r).on(datum, offset=...), depth, cut=True)` per hole, and work out by hand that the cut goes against the datum's normal and which way u runs (-x for a `-z` datum). Fix: let `through()` take a `Datum`, or say in the README and `help frames` that `Holes` needs a face and how to put holes at a known point.
- Wanted: a face lap, screwed face to face (a head over a leg), as a named joint in the wood kit. Had to write: a plain `meeting(a, b)` as the lap, with no cut. `wood.butt` is refused as `bad-joinery` ("32% of head_r's end... a butt joint needs the end to bear on the other board over at least half its area"). Fix: add `wood.lap` or `wood.face_joint`, or say in `making-joints` that a screwed face lap is just a `meeting()`.
- Wanted: `wood.dado(head, beam)` for a beam housed in a leaning head. Had to write: `Cut(head, by=meeting(head, beam))`. The refusal said "head_r and beam meet at 115.494deg", which is neither the 90deg the kit wants nor the 8deg lean, and does not say which axes it measured. Fix: report the angle between the boards' long axes, and say how to write a non-square housing.
- Wanted: a frame leaning 8deg, built flat and tilted. Found by trial that `Datum.frame(normal=(x, y, z))` takes a vector and that `.on(frame)` puts a part's x, y, z on the frame's u, v, n. Fix: a tilted-placement example in the README or `help frames`. The README only shows `normal="+z"`; the vector form is mentioned only in `help frames` ("a general direction is (x, y, z)").
- Wanted: legs leaning in two planes with a foot cut flat to the floor. Had to write: an oversize leg and a `Ground` Tool (a big Box) with `Cut(leg, by=floor)`, then a port on `cut.faces`. Fix: a `plane` or `trim` operation, or document the Tool-as-floor idiom and that a Cut's `.faces` can be a load port.
- Wanted: `check()` or `gap()` to read the model, such as a bbox or a foot's height. Had to write: engineering checks (stance, stress, buckling, cut list) computed from params with formulas, which can drift from the geometry. Fix: expose `bbox(x)` and `.area` of a feature inside `checks()`.
- Wanted: to use `Length` values in formulas (`math.tan`, area, products). Had to write: `float(x / mm)` and `float(a / deg)` conversions everywhere, a helper to order polygon points by signed area, and a `unit-mismatch` workaround for products of lengths. Fix: add `Angle` trig functions (`tan(a)`, `cos(a)`) and a documented `Quantity.value` or `.mm`.
- Wanted: a wood screw in the catalog (5mm, with a shank hole and a pilot). Had to write: a custom `Bolt(name="5x70", ..., nut_af=8mm, nut_h=4mm, clearances={...})` and a fixed `PILOT = 3.5mm`. Those nut fields are meaningless for a wood screw, and `clearance()` gives only the shank hole. Fix: a `WoodScrew` type with a pilot size, or `pilot_hole(screw)`.
- Wanted: the skills to give timber numbers: span and deflection of a 2x4 on edge, an allowable stress, the leg splay and lean of a sawhorse, screw capacity. Had to write: values from my own knowledge of C16 softwood, labelled "assumed" and "typical" in the check names. Fix: add `resources/numbers.md` rows for softwood strength, with sources.
- Wanted: the `making-joints` and `mounting-and-bracing` check lists only when relevant. Had to write: 9 and 8 "not applicable" answers for a free-standing trestle, because pine with 2 or more parts lists `making-joints`, and a foot load lists `mounting-and-bracing`. Fix: list `making-joints` only for a box or carcass, or add a "frames and trestles" section; say that a foot port is not a "load across its face".
- Wanted: `aicad compare` to report numbers for one horse of the pair. Had to write: separate `aicad measure` calls under `-o lean=0deg` for the stance and mass. Fix: allow `compare --measure "expr"` per option.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/sawhorse-1/project/out/sawhorses-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/sawhorse-1/project/out/sawhorses-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/sawhorse-1/project/out/sawhorses-right.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/sawhorse-1/project/out/sawhorses-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/sawhorse-1/project/out/sawhorses-iso-section-xz-m500mm.png` (through horse a's beam, seats, notches and long screws)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/sawhorse-1/project/out/sawhorses-iso-section-xz-m420mm.png` (through the leg laps, head and rung screws)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/sawhorse-1/project/out/sawhorses-iso-section-yz-353mm.png` (across the head, showing the beam seat)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/sawhorse-1/project/out/compare/compare.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/sawhorse-1/project/out/compare/compare.md`