# Sawhorses (session sawhorse-2): none (carpentry), pine

## Result

- **Builds:** yes. `parts/sawhorse.py` builds with no error, no warning and no `deprecated` diagnostic.
- **Checks passing:** 39/39 (1 for the pair, 19 for each of the two horses). Per horse they are:
  - `no_interference` for beam/cap, cap/leg and rung/leg (10 checks).
  - Beam bending stress and sag, with a 100kg person and a 1.5 load factor at midspan.
  - The beam's ends stay inside the feet along its length.
  - Splay 10 to 20deg and lean 5 to 10deg, both computed from the leg geometry.
  - Stance at least 0.8 x the height, across and along.
  - Rung housing depth at most half the leg's thickness.
  - Screw edge distance (2 diameters) and screw bite into the second board (6 diameters).
  - I checked the checks are live: overriding `beam_length`, `splay` and `frame_y` made 4 of them fail.
  - `aicad test` on the project: ok, 1 part passed.
- **Warnings:** none.
- **Edit->build cycles:** 10, of which 3 failed.
  - Cycle 2: `wood.butt(cap, leg)` gave `bad-joinery` ("touch over 10% of leg's end"). The kit reads a sheared leg as its bounding box. I wrote the joint out as `Cut(cap, by=leg)`.
  - Cycle 3: a list of `Cut`s gave `bad-feature-args` ("a list of features records nothing"). I assigned each one to its own attribute with `setattr`.
  - Cycle 5: `TypeError: must be real number, not Quantity` from `tan(self.splay)`. I used `radians(self.splay / deg)`.
  - I found each fix from the message.
- **Skills the final build lists:** designing-an-object, making-joints
- **Matches the conventional design:** partially.
  - **Matches:** a fixed trestle with a 2x4 beam on edge, four 2x4 legs splayed across and along, a rung at each end, housed joints, glued and screwed, 700mm high.
  - **Author:**
    - No lower lengthwise stretcher or diagonal knee braces. Lengthwise stability is only the 8deg lean of the legs.
    - No countersinks on the screws.
    - No finish.
  - **Language:** a part can only turn about z, so a leaning board is a ruled `Loft` of two shifted rectangles. The kit's `wood.butt` and `wood.dado` cannot read such a board, so the leg and rung housings are written out with `Cut`.
  - **Guidance:** `making-joints` has no trestle, splayed leg or compound angle. It covers boxes, carcasses, frames and straight-leg tables only.

## Design

Per horse, all pine, process none. Every piece is housed, glued and screwed:
- **beam:** 900mm 2x4 on edge, top at 700mm. It stands in a `wood.dado` (12.67mm, a third of the cap) across each cap.
- **caps, 2:** 400mm 2x4 laid flat across the top of each end frame, 350mm each side of the middle.
- **legs, 4:** 2x4 with the top and foot cut horizontal. They splay 15deg across and lean 8deg along. The top is housed 12.67mm in a pocket in the cap's underside (written out as `Cut(cap, by=leg)`), with its outer face flush with the cap end.
- **rungs, 2:** 533mm 2x4 laid flat at 250mm, ends housed in the legs' inside faces (written out as `Cut(leg, by=rung)`). The housing is 12.7mm deep at the middle and 17.8mm at the lower edge.
- **screws:** 20 per horse, 5mm exterior wood screws (8 x 80mm cap to leg, 4 x 60mm cap to beam, 8 x 70mm rung to leg). Each is a `Screw(Tool)` that cuts a 5.5mm clearance hole (`clearance(WOOD5)`, with `[fits] clearance = "0mm"`) in the first board and a 3.5mm pilot (70% of the screw) in the second.

`Pair` places two identical `Sawhorse` assemblies 900mm apart.

Options, compared with `aicad compare --option "capped parts/sawhorse.py:Sawhorse" --option "flat options/sawhorse_flat.py"` (sheet in `out/compare/compare.md` and `compare.png`):

| option | pieces | mass | checks | feet |
|---|---|---|---|---|
| A, capped (chosen) | 9 | 9556g | 19/19 | 721 x 958mm |
| B, flat | 7 | 7668g | 4/5 | 439 x 976mm |

- **A, capped:** beam on edge in cap dados, legs housed in the caps.
- **B, flat:** beam laid flat on the four leg tops, no caps. Its bending check fails: 12 MPa at midspan against 7. Its feet are 439mm across, 63% of the height.
- **C, folding trestle:** rejected, because the user said "not fold". It is not modelled.
- **D, birdsmouth round the beam:** two legs cannot both bear under a 38mm beam, so a cap is needed. It is not modelled.

Departures from convention:
- `making-joints` is for square boxes, carcasses and tables. The leg and rung housings are written out with `Cut`, and I checked their depth by hand. The beam in the cap is the kit's dado.
- The legs are a sheared prism. Their horizontal section is 38/cos15 by 89/cos8, so the true section is 38 x 89.
- The bending, sag and stance checks use my typical softwood values (7 MPa, E 8000 MPa). The skills give no timber strength numbers.
- `options/sawhorse_flat.py` deliberately fails one check. It sits outside `parts/` so `aicad test` stays green.

## Check items

- `designing-an-object/intake`: **holds**. The docstring of `parts/sawhorse.py` records purpose, load, height, timber, fixed frame, plain, outdoors and process, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists A to D with the why. A and B are both modelled and compared with the command above; its numbers are cited (9 vs 7 pieces, 9.56 vs 7.67kg, 19/19 vs 4/5 checks, flat beam 12 MPa).
- `designing-an-object/pieces`: **holds**. There is one Part per physical piece (`Beam`, `Cap`, `Leg`, `Rung`), each with `process = "none"` and `material = "pine"`, and an Assembly `Sawhorse` places them. `Pair` places two horses. The screws are `Tool`s and have no process.
- `designing-an-object/loads`: **holds**. `aicad inspect parts/sawhorse.py pair.a.beam` shows `work -> beam.board.top load -z (down)`. `aicad inspect ... pair.a.leg_fl` shows `foot -> stock.start load +z (up)`; the other three legs are the same. No `load-unsupported` or other lint fires in the build. The cap/beam and cap/leg interfaces are internal and carry no port.
- `designing-an-object/skills-answered`: **holds**. This list answers every item of both skills.
- `designing-an-object/checks-pass`: **holds**. The build says "ok — 39 checks passed" with no warnings, and `aicad test` reports "ok — 1 part passed". I used no `allow()`.
- `designing-an-object/measured`: **holds**. See Measurements. The beam's top is at 700mm.
- `designing-an-object/explained`: **holds**. The Design section and the docstring state the departures.
- `making-joints/corner-joint`: **not applicable**. A trestle has no box or carcass corner. Its three joints are named: the kit dado for the beam in the cap, and the written-out `Cut` housings for the leg in the cap and the rung in the leg. There is no `wood.butt`.
- `making-joints/plywood-corner`: **not applicable**. Every piece is pine, with no plywood.
- `making-joints/bottom-groove`: **not applicable**. There is no box or drawer.
- `making-joints/shelf-housed`: **not applicable**. There are no shelves. The nearest equivalents (beam in the cap, rung in the leg) are housed.
- `making-joints/back-rebated`: **not applicable**. There is no carcass back.
- `making-joints/depth-limit`: **holds**. There is no `bad-joinery` error. `aicad measure parts/sawhorse.py "bbox(pair.a.cap_f.cut_by[d_f_meeting])"` gives size 38 x 89 x 12.6667mm, a third of the cap. The leg housings are checked by `check("the rungs' housings are at most half a leg's thickness deep...")`: 17.8mm against a limit of 19mm.
- `making-joints/sliding-lid`: **not applicable**. There is no lid.
- `making-joints/hinged-lid`: **not applicable**. There is no lid, and no hinges (not a folding horse).
- `making-joints/front-rail`: **not applicable**. There is no shelf or rail.

## Measurements

- Height. The user asked for about 700mm, and the model gives exactly 700mm.
  - `aicad measure parts/sawhorse.py "bbox(pair.a.beam)"` gives min (-469, -450, 611) max (-431, 450, 700) size (38, 900, 89)mm.
  - `"bbox(pair)"` gives z from 0 to 700mm, size 1620.65 x 958.055 x 700mm.
- A 2x4 timber, 38 x 89mm. `"bbox(pair.a.cap_f)"` gives 400 x 89 x 38mm, and `"bbox(pair.a.rung_f)"` gives 533.324 x 89 x 38mm.
- The pair. `"bbox(pair.a)"` gives 720.646 x 958.055 x 700mm. The two horses stand 900mm apart (`Pair.spacing`).
- Taking the user's weight (strength).
  - `"mass(pair.a)"` gives 9555.57g, and `"mass(pair)"` gives 19111.1g.
  - The checks "beam on edge: bending stress under 100kg x 1.5 at midspan at most 7.0 MPa" and "midspan sag at most span/300" pass.
- Not wobbling or folding (stance).
  - The legs splay 15deg across and 8deg along; the two angle checks pass.
  - Stance is at least 0.8 x the height both ways: feet 721mm across and 958mm along.
  - The beam's ends (±450) are inside the feet (±479) along its length; that check passes.
  - The frame is fixed, with no hinge.
- Holes. `"pair.a.ls_fl0.clear.side.diameter"` gives 5.5mm and `"pair.a.ls_fl0.pilot.side.diameter"` gives 3.5mm. `"bbox(pair.a.cap_f.cut_by[ls_fl0])"` shows a 5.5 x 5.5 x 25.33mm hole through the cap.

## Friction

- Wanted: a leg or rung joined to a sloped board with `wood.butt` or `wood.dado`. Had to write: `Cut(cap, by=leg)` and `Cut(leg, by=rung)`, because the kit reads a sheared leg as its bounding box ("touch over 10%"). Fix: let the kit read a sloped or sheared board's real end or face, or document that it takes square boards only.
- Wanted: a splayed-leg trestle, bench or stool recipe. Had to write: a ruled `Loft` of two shifted rectangles, found from the README's Loft example. Fix: add to `making-joints` a section on splayed and compound-angle legs, trestles, sawhorses and benches (beam, caps, rungs, leg-to-cap joints).
- Wanted: to tilt a board about x or y with `.at()`. Had to write: a sheared prism with its horizontal section scaled by 1/cos. Fix: a rotation about an arbitrary axis for parts and boxes, or a `Box.tilted(...)` helper.
- Wanted: `tan(self.splay)` on an `Angle` param. Got: `TypeError: must be real number, not Quantity`. Had to write: `radians(self.splay / deg)`. Fix: document how to turn an `Angle` into a float, or let `math` functions accept it.
- Wanted: a list of `Cut`s, or one `Cut` for a list of tools. Got: `bad-feature-args`. Had to write: about 80 `setattr(self, f"...", Cut(...))` lines in loops. Fix: allow a list or a pattern of cuts, or `Cut(target, by=[...])` on a target's several tools with one name.
- Wanted: a wood screw in the catalog, with a pilot hole and a countersink. Had to write: `Bolt(name="WOOD5", ..., nut_af=8*mm, nut_h=4*mm)` with unused nut fields, `PILOT = 0.7 * d` as a bare constant, and a `Tool` of two cylinders per screw. The countersink is not modelled. Fix: catalog wood screws (`WOOD4`, `WOOD5`, `WOOD6`) with a pilot hole, a countersink and `nut` optional.
- Wanted: to know whether a screw modelled as a `Tool` counts as hardware. Got: `fitting-parts` was not listed, since the `Bolt` is only in a `Tool`. Fix: say in `fitting-parts` or `designing-an-object` how to declare hardware for a screw cut by a `Tool`, and when `fitting-parts` applies to wood screws.
- Wanted: a timber strength or stability rule in the skills, such as a softwood design bending stress, E, a sag limit or a stance rule. Had to write: my own typical values (7 MPa, 8000 MPa, span/300, 0.8 x height), labelled typical. Fix: `making-joints` or a new numbers resource with sourced timber values for beams.
- Wanted: `aicad measure` of a cut's bbox to match the hole. Got: `bbox(pair.a.leg_fl.cut_by[ls_fl0])` is 5.5mm wide for a 3.5mm pilot (the area, 624.85mm², is right for 3.5mm). Fix: make the bbox of a cut's faces cover the cut's own faces only, or say that it includes neighbouring faces.
- Wanted: foot-to-foot width from `distance(leg_fl.foot, leg_fr.foot)`. Got: nearest points (641.965mm), not the extent. Had to write: `bbox` of the horse (720.646mm). Fix: say in `aicad measure --help` that `distance` is the nearest points, and show the `bbox` idiom for an overall span.
- Wanted: to nest an `Assembly` (`Pair` of `Sawhorse`). Result: worked, and the children's checks run. Fix: document nesting, and `--part a` for a nested part's render and the section offset in world coordinates (a section on a horse at x=-450 needs `yz:-450`).

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/sawhorse-2/project/out/pair-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/sawhorse-2/project/out/pair-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/sawhorse-2/project/out/pair.a-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/sawhorse-2/project/out/pair.a-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/sawhorse-2/project/out/pair.a-right.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/sawhorse-2/project/out/pair.a-front-section-xz-m350mm.png` (through the caps and the beam's dados)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/sawhorse-2/project/out/pair.a-front-section-xz-m372mm.png` (through the cap-to-leg screw holes)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/sawhorse-2/project/out/pair.a-front-section-xz-m399mm.png` (through the rung housings)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/sawhorse-2/project/out/pair.a-right-section-yz-m450mm.png` (through the beam, caps and cap-to-beam screws)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/sawhorse-2/project/out/pair.a-right-section-yz-m180mm.png` (through a leg and its rung)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/sawhorse-2/project/out/pair.a-right-section-yz-m638mm.png` (through the leg-in-cap pocket and screws)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/sawhorse-2/project/out/compare/compare.png` and `compare.md` (option A against option B)