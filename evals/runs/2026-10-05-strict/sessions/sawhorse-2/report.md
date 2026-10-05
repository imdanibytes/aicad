# Sawhorses (session sawhorse-2): none (woodwork), pine

## Result

- **Builds:** yes. The main part is `parts/sawhorse.py`, an `Assembly` `Pair` of two identical `Sawhorse` assemblies. Run with the session's `bin/aicad build parts/sawhorse.py --root <project>`, it gives `ok — 22 checks passed`, with no warnings and no `deprecated` diagnostic.
- **Checks passing:** 22/22. Each Sawhorse has 4 value checks and 6 `no_interference` checks (20 for the two), and the Pair has 2. The value checks are:
  - beam top is 700mm (given);
  - beam bending stress at most 7N/mm2 under 1500N at midspan;
  - feet at least 2/3 of the height apart across the beam;
  - birdsmouth seat 8mm or more wide and at most a third of the leg's 89mm.

  The `no_interference` checks cover leg0/leg1, leg2/leg3 and each rail against its two legs. The Pair adds `no_interference(near, far)` and "a 1220mm sheet overhangs each beam by at least 100mm".
- **Strict:** `aicad test <project> --strict` reports `0 of 9 checks never fail (24 rebuilds)`. It did not perturb nested params such as `pair.near.splay`, `seat_y`, `rake` and `length`. I perturbed those by hand with `-o` on `parts/sawhorse.py:Sawhorse`:
  - splay 11.7deg: the stance check fails.
  - seat_y 57.2mm: the seat-width check fails.
  - length 1100mm: the stress check fails.
  - height 630mm or 770mm: the 700mm check fails, and at 770mm so does the stance check.
  - rake 7.2deg, splay 14.3deg, seat_y 46.8mm and length 900mm pass.
  - The `no_interference` checks never failed under any perturbation, because a touching or overlapping pair does not change with a 10% change in a size. Interference is a hard invariant with no margin to tune.
- **Warnings:** none.
- **Edit->build cycles:** about 16 on `parts/sawhorse.py`, plus 3 on `options/sawhorse_aframe.py`. The failures and how I found each fix:
  - `ambiguous-part`: several parts in one file. I added `__main_part__`.
  - `invalid-solid`: the cap cut left a 149mm³ sliver on the far side of the beam. I moved the leg tops 20mm below the beam top and set the seat offset to 52mm, found from the error text.
  - 8 `no_interference(rail, leg)` FAILs, about 41,000mm³ each. A leg's cross-section was not aligned with its end-frame plane. I flipped the sign of my computed `turn`, which changed nothing. `aicad query faces(leg0)` then showed the face normals, and `turn=0` was already aligned.
  - `no-effect`: the beam bolt was hard-coded at z=650, so it missed the beam when I tested `-o height=630mm`. I made it relative to the seat.
  - Option file: `reference-cardinality` (the rails did not meet the stretcher, because `rake = 0*deg` without an annotation silently did not override the param; I found that by measuring a bbox), then an `IndentationError`.
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing.
- **Matches the conventional design:** yes. It is a 2x4 trestle: a beam on edge, four compound-splay legs straddling it with birdsmouth seats, end rails and through-bolts. Two points differ from the usual build:
  - The birdsmouth had to be written out as `Cut(leg, by=beam)`, because the wood kit's joints are for square-meeting boards (language).
  - The kit has no bolt-through joint, so each bolt is a `Hole` tool (language).

## Design

Pieces, per sawhorse (all pine, process none):
- **Beam:** 1x 38x89x1000 on edge. It bears on the four legs' birdsmouth seats and has one M10 carriage bolt through each end, passing through both legs.
- **Legs:** 4x 38x89, about 710mm along the edge. They straddle the beam and lean 13deg across and 8deg along it, because each leg lies in an end-frame plane that rakes along the beam.
  - The foot is cut flat to the floor and the top stops 20mm under the beam's top, both by saw-cut `Slab` tools.
  - Each top is notched over the beam's side and underside (a birdsmouth) by `Cut(leg, by=beam)`.
  - The seat is about 13mm wide.
- **Rails:** 2x 38x89x370, one per leg pair. Each lies flat on the legs' inner faces, joined by two M8 carriage bolts per leg (`Hole` tools sized from custom `Bolt`s via `clearance()`).
- **Pair:** the two horses stand 1000mm apart centre to centre, so a 1220mm sheet overhangs each beam by 110mm.

Options, both modelled and compared (`aicad compare parts/sawhorse.py:Sawhorse --option "aframe options/sawhorse_aframe.py:AFrame"`):
- **(1) Chosen trestle:** 1070 x 481 x 700mm, 8316g, 7 parts.
- **(2) A-frame ends with rake 0 and a long 2x4 stretcher** between the rails, joined by `wood.butt` (end-grain screws): 1000 x 477 x 700mm, 9648g, 8 parts.
- **Why (1):** it is 1.3kg lighter and has one part fewer. Its feet stand 35mm past the beam's ends, so it resists folding lengthways without a stretcher.
- **Where (2) wins:** it is simpler to saw, with no rake and square leg cuts.

Departures from skill conventions:
- No kit joint is used. Box and carcass corners do not apply, and the birdsmouth and rail laps are written out. The rail laps are face laps, bolted and glued.
- I used rules of thumb that no skill gave, marked typical in the check names: the 7N/mm2 beam stress, a 1500N load, and a stance of at least 2/3 of the height.
- Feet and seat ports state loads. This lists mounting-and-bracing, whose items are all not applicable.
- The hardware, glue and finish are listed in the docstring's bill of materials.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake section marks every line given or assumed.
- `designing-an-object/options`: **holds**. The docstring names two options and chooses (1), citing the `aicad compare` numbers above. `out/compare/compare.md` and `out/compare/compare.png` hold the sheet.
- `designing-an-object/pieces`: **holds**. There is one Part per board (`Beam`, `Leg`, `Rail`), each with `process = "none"` and `material = "pine"`. The Assemblies `Sawhorse` and `Pair` place them; the `Slab` and `Hole` tools are cuts, not pieces.
- `designing-an-object/loads`: **holds**. `inspect` shows:
  - `board`, the beam top, `load -z (down)`;
  - `beam.underside`, `load +z (up)`;
  - `foot0..3`, `load +z (up)`;
  - `seat0..3`, `load -z (down)`.

  The build has no `load-unsupported` or other warning.
- `designing-an-object/skills-answered`: **holds**. This section answers every item.
- `designing-an-object/checks-pass`: **holds**. The build gives `ok — 22 checks passed` with no warning. `aicad test` passes, and so does `aicad test --strict`.
- `designing-an-object/measured`: **holds**. The Measurements section below has the height.
- `designing-an-object/explained`: **holds**. The Design section lists the departures.
- `making-joints/corner-joint`: **not applicable**. There is no box or carcass. The leg-to-beam joint is a named birdsmouth, `Cut(leg, by=beam)`, and the rails are bolted face laps.
- `making-joints/plywood-corner`: **not applicable**. There is no plywood in the object.
- `making-joints/bottom-groove`: **not applicable**. There is no box or drawer.
- `making-joints/shelf-housed`: **not applicable**. There is no shelf or carcass.
- `making-joints/back-rebated`: **not applicable**. There is no carcass back.
- `making-joints/depth-limit`: **holds**. There is no `bad-joinery` error, and no kit groove, dado or rebate is used. The birdsmouth seat is held to at most a third of the leg by the check "each birdsmouth seat is 8mm or more wide and at most a third of the leg's 89mm".
- `making-joints/sliding-lid`: **not applicable**. There is no lid.
- `making-joints/hinged-lid`: **not applicable**. There is no lid or hinge.
- `making-joints/front-rail`: **not applicable**. There is no shelf. The rails are leg ties, not front rails.
- `mounting-and-bracing/load-stated`: **holds**. Loads are stated on the beam top, beam underside, feet and seats (see `loads` above). Each is on a face that really bears, and there is no `load-unsupported` warning.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. There is no bracket or hook. The board rests on the flat beam top and nothing stands on it; there is no `port-obstructed` or `load-on-brace`.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no braced bracket. The rails are ties between the legs.
- `mounting-and-bracing/arm-length`: **not applicable**. There is no shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. The object is free-standing.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. There is no shelf or bracket. The board across the pair is loose.
- `mounting-and-bracing/hanging`: **not applicable**. Nothing is wall-hung.
- `mounting-and-bracing/print-orientation`: **not applicable**. The parts are sawn pine, not printed.

## Measurements

Run with `<session>/bin/aicad measure parts/sawhorse.py "<expr>" --root <project>`:
- **Height 700mm (given):** `bbox(pair)` gives size (1070.11, 1481.47, 700)mm, and `bbox(pair.near.beam)` has z from 611 to 700mm (top 700). The check "the beam's top is 700mm above the floor (given)" passes.
- **Beam size:** `bbox(pair.near.beam)` is 1000 x 38 x 89mm. The same beam is at y 481 to 519mm on the far horse.
- **Spacing:** `distance(pair.near.beam, pair.far.beam)` = 962mm between faces, so 1000mm centre to centre. The sheet-overhang check passes with 110mm.
- **One sawhorse footprint:** `bbox(pair.near)` is 1070.11 x 481.468 x 700mm. Feet stand 35mm past the beam's ends along its length, and the feet span 481mm across.
- **Birdsmouth gap:** `distance(pair.near.leg0, pair.near.leg1)` = 11.4mm at the seat, so the legs do not collide.
- **Contacts:** `distance(pair.near.rail0, pair.near.leg0)` = 0mm and `distance(pair.near.beam, pair.near.leg0)` = 0mm.
- **Bolt holes:**
  - `bbox(pair.near.beam_bolt0)` is 11.3 x 200 x 11.3mm, at z=650 (the M10 through-bolt).
  - `bbox(pair.near.rail_bolt00)` is 100.3 x 9.3 x 23.1mm (an M8 hole).
- **Mass:** `mass(pair)` = 16631.9g, and `mass(pair.near)` = 8315.96g.
- **Birdsmouth:** `pair.near.birdsmouth0.removed` = 76522mm³.

## Friction

- Wanted: to lean a leg across and along its beam, a placement with a lean angle. Had to write: `Datum.frame(at=..., normal=(nx, ny, nz))` with the unit vectors computed by hand in Python, and a `turn` I computed wrongly. For a tilted normal, `turn=0` already puts the part's x on the plane normal, but `aicad help frames` only describes v and u for horizontal faces. I found this by querying face normals after 8 `no_interference` failures. Fix: a worked leaning-member example in `help frames`, and a note that for a general normal u already follows the member's plane.
- Wanted: to saw a leg's foot to the floor and its top to a plane. Had to write: a `Slab(Tool)` and `Cut(leg, by=slab)` per end. `Split` leaves the body unchanged. Fix: a trim operation, `Trim(part, at=plane, keep="below")`, or a kit saw-cut.
- Wanted: a birdsmouth or notch joint for a leg that is not square to the beam. Had to write: `Cut(leg, by=beam)`. When the leg crossed to the beam's far side it gave `invalid-solid` and a sliver, which I only found by trial. Fix: a `wood.birdsmouth(leg, beam)`, or an `invalid-solid` message that names the sliver's location.
- Wanted: a bolt through two or three boards at an angle. Had to write: a `Hole(Tool)` cylinder, one per bolt, with a `Cut` per board, about 24 Cuts for one horse. `Holes` only drills into a face. Fix: `wood.bolted(a, b, bolt)` or `Holes(...).through([face_a, face_b])` along an axis.
- Wanted: catalog sizes for carriage bolts and wood screws (M8, M10; `aicad catalog "wood screw"` finds nothing). Had to write: custom `Bolt(..., clearances={...})`, with invented head and nut sizes. Fix: add M6 to M12 bolts, and wood screws.
- Wanted: `rake: Angle` overridable in a subclass. Had to write: `rake: Angle = 0 * deg` after finding that `rake = 0 * deg` (no annotation) silently changed nothing, with no `unknown-param` or any warning. Fix: warn when a subclass assigns a name that is a parent's param without an annotation.
- Wanted: the `--strict` perturbation of the splay, seat and length params. Got: `not perturbed: pair.near.splay, ...` for params of nested sub-assemblies, so the strict test never judged the checks that depend on them. Fix: perturb nested assemblies' Length and Angle params too, or document that only the main part's are perturbed.
- Wanted: to state that the floor holds the legs up (`foot` ports, load up) without a spurious skill. Got: mounting-and-bracing listed, as "load across foot0..", though the load is square into the face (face normal -z, load +z). Fix: read the load against the face's normal in the assembly's axes, not the tilted leg's axes.
- Wanted: guidance for a trestle, a sawhorse or a leg-on-beam structure. The skills have none: no stance, no leg splay, no beam size, no bolt edge distance and no span or stress rule (`making-joints` is the only wood skill and covers boxes and carcasses). I used rules of thumb marked typical and assumed. Fix: a frames-and-trestles section in `making-joints` or a new skill.
- Wanted: a shorter `aicad build` tree for a nested assembly. The `Pair` prints about 50 lines of Tool and hole nodes before the diagnostics. Fix: collapse Tools, or add a `--short` option.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/sawhorse-2/project/out/pair-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/sawhorse-2/project/out/pair-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/sawhorse-2/project/out/pair-right.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/sawhorse-2/project/out/pair-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/sawhorse-2/project/out/pair-right-section-yz-424mm.png` (birdsmouth seat and beam bolt)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/sawhorse-2/project/out/pair-front-section-xz-m500mm.png` (through the beam)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/sawhorse-2/project/out/pair-front-section-xz-m379mm.png` (through the rail laps and bolts)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/sawhorse-2/project/out/compare/compare.png` and `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/sawhorse-2/project/out/compare/compare.md` (the two options)