# Sawhorses (session sawhorse-2): none (furniture), pine

## Result

- **Builds:** yes. `aicad build parts/sawhorse.py --root .../sawhorse-2/project` is ok, with no error, no warning and no `deprecated` diagnostic. `aicad test .../project` passes: 1 part passed.
- **Checks passing:** 115/115. These are 90 `no_interference` checks over every pair of pieces in each of the two horses, 11 structural and layout `check()`s per horse (22 in all), and 3 checks on the pair. The structural ones are listed under Check items, `checks-pass`.
- **Warnings:** none.
- **Edit->build cycles:** 9 on `parts/sawhorse.py`, plus 1 build of `options/horse_flat_beam.py`.
  - Cycle 1, one horse with caps, legs and rails, built clean. Cycle 2 added the stretcher and the pair, nested assemblies, also clean. Cycle 3 added screws as tools, then cycle 4 added the structural checks, both clean.
  - One failure: a `gap()` between two horses' feet was refused, "a check names its own faces or a direct child's ports". The message gave the fix, a port on the child.
  - Forwarding the foot port on `Horse` made the build list `mounting-and-bracing` (load across foot_r). I removed the port, which was cycle 8. I replaced the `gap()` with a `check()` computed from the stance (`stance_across`).
  - The last cycle was the final rewrite with the docstring and a helper function.
- **Skills the final build lists:** `designing-an-object`, `making-joints`.
- **Matches the conventional design:** partially. It has the usual elements: a 2x4 beam on edge, four legs splayed both ways with the ends cut flat, a rail tying each pair of legs low, and a stretcher joining the two ends. Every joint is a housing, glued and screwed.
  - **The cap (author).** The cap pieces under the beam are my own structure. Common plans are simpler (legs lapped on the beam's sides, or a flat beam on the legs). I chose the caps because a wedge-shaped lap gives the beam no bearing, and the flat-beam option compared worse (see Design).
  - **No diagonal brace (author).** I rely on the splay and the stretcher. I believe this is stable (a sway lifts the beam), but it is argued rather than analysed.
  - **Tilted-leg joints (language).** The kit cannot cut them, so I wrote them out with `Cut`.
  - **Splayed-leg sawhorse (guidance).** `making-joints` is silent on a splayed-leg or trestle frame, so the rail height, splay angles and stance are my typical values.

## Design

A horse is an `Assembly` of 10 pieces and the pair is an `Assembly` of two horses (`Sawhorses`, 800mm between centre lines). Every piece is one `Part`, pine, process none, from a planed 38 x 89mm 2x4. Per horse:
- **`Beam`, 38 x 900 x 89mm, on edge.** Its top is 700mm up and carries the board (`load="down"`). It sits in a 12.67mm dado (`wood.dado_depth(38)`, a third of the cap) across each cap, `wood.dado(cap, beam)`, glued and screwed up from below.
- **2 x `Cap`, a 2x4 flat, 260mm.** Its top is the beam's seat (`load="down"`).
- **4 x `Leg`, a 2x4 about 622mm long.**
  - **Shape:** splayed 14 degrees across and 8 along the beam. It is a ruled `Loft` between two level rectangles, so the foot is flat on the floor (`load="up"`) and the top end is flat (`load="down"`).
  - **Joint:** the leg's top stands 12.67mm in a socket in the cap's underside (`Cut(cap, by=leg)`). The leg is 89.9mm wide on the level and the cap 89mm, so the socket runs out through the cap's two faces.
- **2 x `Rail`, a 2x4 on edge, 140 to 229mm up.** That is a third of the height or lower. Its ends are cut parallel to the legs and housed 12.67mm in a stopped dado in each leg's inner face (`Cut(leg, by=rail)`). It stops the pair spreading.
- **1 x `Stretcher`, a 2x4 on edge, 764mm.** It is housed 12.67mm in each rail, `wood.dado(rail, stretcher)`. It ties the two ends.
- **48 screws in the pair, 24 a horse.** They are `Tool`s whose holes are cut in the parts: a 5.5mm clearance hole (`clearance(SCREW)`, `[fits] clearance = "0mm"`) through the near piece and a 3mm pilot (0.6 of the screw's diameter) in the far one. They are 4 beam-to-cap, 8 leg-to-cap, 8 rail-to-leg and 4 stretcher-to-rail per horse.

Options (the numbers come from `aicad compare --option "capped parts/sawhorse.py:Horse" --option "flat options/horse_flat_beam.py"`, sheet at `out/compare/compare.md`):
- **A, chosen (capped, beam on edge).** 10 parts, 9.67kg, 56/56 checks. Beam bending is 6.6MPa and sag 1.3mm under the design load.
- **B, flat beam straight on the legs (modelled, `options/horse_flat_beam.py`, kept out of `parts/`).** 8 parts, 9.12kg, 28/30 checks. The two failures are the same load bending the flat beam at 15.5MPa against the 9MPa design value, and sagging 6.9mm against the 3mm span/300 limit. Rejected.
  - Caveat: B has no screw holes modelled, so its part and tool counts understate it.
- **C, not modelled, legs lapped on the beam's sides.** Splayed legs touch a vertical side only along a wedge, so the beam hangs on screws with no bearing under it. Rejected.
- **D, not modelled, a folding horse.** The user said "not fold". Rejected.

Departures from a skill's convention:
- `making-joints` is written for boxes and carcasses. The corner, bottom, back and lid items do not apply to a frame. Its dados follow the kit (a third of the board). The tilted leg joints are written out with `Cut`, which the skill allows ("or one written out").
- aicad has no structural check. Bending, sag, bearing, buckling, tipping and screw bite are `check()`s from the model's own numbers, on typical C16 softwood values. Load: 100kg person x 1.5 dynamic factor = 1.47kN on one horse at midspan, all of it assumed. Values: 9MPa design bending, 8GPa, 2.2MPa across the grain.
- The 5mm wood screw is not in the catalog, so a custom `Bolt(clearances=...)` sizes its holes. It had to be given a nut size, so the head's size stands in.
- The docstring has the full intake with each line marked given or assumed, the options, the pieces, the cut list and the bill of materials: 4 x 3m of 2x4; 8 x 5x50, 8 x 5x60 and 32 x 5x70 coated screws; exterior glue.

## Check items

- `designing-an-object/intake`: **holds**. The docstring of `parts/sawhorse.py` records the purpose, the load (100kg x 1.5), the height, the timber, the stability, plain or fancy, length and spacing, and tools and fixings. Each is marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists options A to D with the one chosen and why. Two structures are both modelled: A in `parts/sawhorse.py:Horse` and B in `options/horse_flat_beam.py`. The why cites the `aicad compare` numbers above.
- `designing-an-object/pieces`: **holds**. There is one `Part` per piece: `Beam`, `Cap`, `Leg`, `Rail`, `Stretcher`. Each declares `material = "pine"`, and process none comes from `project.toml`. `inspect` shows "process none (project default) material pine (own)" for each. The `Horse` and `Sawhorses` assemblies only place pieces.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows:
  - `beam.top` load -z (down);
  - `cap.seat` load down;
  - `leg.foot` load +z (up);
  - `leg.head` load down.
  The build has no `load-unsupported` and no `load-unstated` warning. `aicad review` lists the rails and the stretcher as "no port states a load". They are ties carrying tension through their screws, and no face of theirs bears. `load=` points into a face, so a tension has no direction to state, and I left them unported on purpose.
- `designing-an-object/skills-answered`: **holds**. This report answers all 17 items of the two skills.
- `designing-an-object/checks-pass`: **holds**. The build is ok, 115/115 checks pass (`aicad review`: holds), no warning, and nothing is allowed with `allow()`. The `check()`s per horse, besides the pair-wise `no_interference`:
  - beam bending <= 9MPa;
  - beam sag <= span/300;
  - cap bending;
  - beam-on-cap bearing across the grain;
  - leg Euler buckling >= 3 x load;
  - rail thrust within two screws;
  - rail at or below a third of the height;
  - stance >= 0.65 of the height;
  - tipping at a 150N sideways push;
  - splay angles;
  - screw bite >= 4 diameters.
  The pair has checks for `no_interference`, 200mm between the horses' nearest feet, and the 1220mm sheet's overhang (191mm, within 150 to 300mm).
- `designing-an-object/measured`: **holds**. `aicad measure parts/sawhorse.py "bbox(sawhorses.horse_a)"` gives size 487.5 x 918.1 x 700mm, and `"sawhorses.horse_a.beam.top.center"` gives z = 700mm. See Measurements.
- `designing-an-object/explained`: **holds**. The Design section above and the docstring state the departures. The `review` prompt about screws is met: each screw's length is the piece it clamps (25.33mm, or 26.14mm for a rail screw through a leg) plus its pilot depth, 24.7 to 44.7mm. The pilot is a blind hole, 4 or more diameters deep.
  - Thin webs: the socket, housing and screw cuts were not measured for webs under 2mm, so I cannot state that none exist.
  - The only slivers I know of: the leg is 0.45mm proud of the cap's faces where the socket runs out through them (named above), and each leg's mortise (`Cut(leg, by=rail)`) is 12.67mm deep in 38mm stock.
  - No roots are filleted (square-edged timber).
- `making-joints/corner-joint`: **holds**, read for a frame. A sawhorse has no box or carcass corner. Every place two boards meet is a named housing, none a butt:
  - `seat_a`/`seat_b`, `wood.dado(cap, beam)`;
  - `tie_a`/`tie_b`, `wood.dado(rail, stretcher)`;
  - `socket_*`, `Cut(cap, by=leg)` (leg into cap), and `housing_*`, `Cut(leg, by=rail)` (rail into leg), both written out.
- `making-joints/plywood-corner`: **not applicable**. There is no plywood; every piece is solid pine.
- `making-joints/bottom-groove`: **not applicable**. There is no box or drawer bottom.
- `making-joints/shelf-housed`: **holds** as the nearest case. The stretcher and the beam, the members that bear, sit in dados (`wood.dado`) and the rails sit in mortises in the legs. There is no shelf or carcass bottom.
- `making-joints/back-rebated`: **not applicable**. There is no carcass back.
- `making-joints/depth-limit`: **holds**. `aicad review` says "no bad-joinery". `aicad measure parts/sawhorse.py "bbox(sawhorses.horse_a.seat_a_meeting)"` gives size 38 x 89 x 12.6667mm, so the dado is 12.67mm, a third of the 38mm cap (limit half). `tie_a_meeting` is 12.67mm deep too.
- `making-joints/sliding-lid`: **not applicable**. There is no lid.
- `making-joints/hinged-lid`: **not applicable**. There is no lid or hinge.
- `making-joints/front-rail`: **not applicable**. The rails are leg ties, not a front rail across a shelf; there is no shelf.

## Measurements

- **Height, about 700mm.**
  - `aicad measure parts/sawhorse.py "bbox(sawhorses.horse_a)"` returns min (-643.763, -459.028, 0) max (-156.237, 459.028, 700) size (487.526, 918.055, 700)mm.
  - `aicad measure parts/sawhorse.py "sawhorses.horse_a.beam.top.center"` returns (-400, 0, 700)mm.
  - `aicad measure parts/sawhorse.py "bbox(sawhorses)"` returns size (1287.53, 918.055, 700)mm, so both horses are 700mm.
- **A 2x4's section, 38 x 89mm.** `bbox(sawhorses.horse_a.beam)` is 38 x 900 x 89mm, on edge, spanning z = 611 to 700. `bbox(sawhorses.horse_a.cap_a)` is 260 x 89 x 38mm.
- **Joint depth.** `bbox(sawhorses.horse_a.seat_a_meeting)` has z size 12.6667mm and `.volume` = 42838.7mm³.
- **Pair spacing (assumed 800mm).** The beam centres are at x = -400 and 400. `distance(sawhorses.horse_a.beam.top, ...)` was not needed.
- **Feet clearance.** `aicad measure parts/sawhorse.py "distance(sawhorses.horse_a.foot_r, sawhorses.horse_b.foot_l)"` gave 312.474mm when I briefly had the forwarded feet ports. That test port is removed. The check now computes the same from the stance.
- **Other sizes.** `bbox(sawhorses.horse_a.leg_ar)` is 188.3 x 174.0 x 598.3mm. `bbox(sawhorses.horse_a.stretcher)` is 38 x 763.654 x 89mm. `bbox(sawhorses.horse_a.rail_a)` is 365.496 x 38 x 89mm. `mass(sawhorses.horse_a)` is 9672.56g, and `mass(sawhorses)` is 19345.1g.

## Friction

- Wanted: to place a part tilted, as a leaning leg. `.at()` turns only about z. Had to write: each leg as a `Loft` between two level rectangles, one shifted. Fix: a documented idiom for a leaning stick, for instance `.on(Datum.frame(normal=(x, y, z)))` with a worked frame, or a tilt in `Pose`.
- Wanted: a kit joint for a tilted board (a leg's housing, a bevelled shoulder). Had to write: `Cut(target, by=part)` by hand for the socket and the rail housings. Fix: a `wood` call for a housing at an angle, or a `Cut` example for it in `making-joints`.
- Wanted: a wood screw in the catalog, and a `Bolt` without a nut. Had to write: a custom `Bolt` with a made-up `nut_af` and `nut_h` (the head's size), and a `Tool` with two cylinders (clearance, then pilot) cut into the two pieces. Fix: a wood-screw type with its clearance and pilot sizes, or optional nut fields.
- Wanted: the guidance to cover trestles and sawhorses. Had to write: the rail height, splay angles and stance from my own knowledge, marked "typical". `making-joints` has frames (picture) and tables only. Fix: a trestle or frame section in its `decisions.md` and `numbers.md` (splay, brace, stance, tie height).
- Wanted: closed-form beam checks (bending, sag, bearing, Euler buckling). Had to write: the formulas by hand in `check()`s, with typical C16 values. Fix: a span or beam helper, which the skill lists as "Later".
- Wanted: a `gap()` between a child's grandchild ports in the pair. Had to write: a `check()` computed from a module-level `stance_across()` function. Fix: allow gap on descendants' ports, or document a forwarded port. The refusal message was clear, but forwarding a foot's `load="up"` port onto the assembly pulled in `mounting-and-bracing` (load across foot_r), which was surprising for a free-standing object.
- Wanted: a `load=` for a tie in tension (rail, stretcher). `load=` is compression into a face only, so `review` flags them. Had to write: no port, and an explanation. Fix: a way to mark a tie, or have `review` accept a tie.
- Wanted: a section through one horse at its own coordinates. Had to write: the world-frame offsets (`xz:330`, `yz:-400`), with `--part sawhorses.horse_a` to isolate it. Fix: say in `render --help` that the offset is world, not the part's.
- Wanted: to import classes into an option file. Had to write: `from parts.sawhorse import Leg, Rail, Stretcher, T, W` in `options/horse_flat_beam.py`. It worked, but is undocumented. Fix: one sentence in the designing skill that an option file may import from `parts/`.
- Wanted: `aicad measure` of a leg's true length. `bbox` is axis-aligned, so the true length (622mm) is hand-computed from the rise and the two offsets. Fix: a length along a feature's axis.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/sawhorse-2/project/out/sawhorses-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/sawhorse-2/project/out/sawhorses-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/sawhorse-2/project/out/sawhorses-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/sawhorse-2/project/out/sawhorses.horse_a-front-section-xz-330mm.png` (through the caps: beam in its dado, legs in their sockets)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/sawhorse-2/project/out/sawhorses.horse_a-front-section-xz-352mm.png` (through the leg-to-cap and stretcher screws)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/sawhorse-2/project/out/sawhorses.horse_a-front-section-xz-388mm.png` (through the rail housings in the legs)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/sawhorse-2/project/out/sawhorses.horse_a-front-section-yz-m400mm.png` and `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/sawhorse-2/project/out/sawhorses.horse_a-right-section-yz-m400mm.png` (along the beam: caps and beam screws, the stretcher housed in both rails)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/sawhorse-2/project/out/compare/compare.png` and `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/sawhorse-2/project/out/compare/compare.md` (A against B)