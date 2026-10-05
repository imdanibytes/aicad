# Sawhorses (session sawhorse-2): none process, pine (hardware steel, driveway concrete)

## Result

- **Builds:** yes. `aicad build parts/sawhorse.py` prints "ok — 207 checks passed". `aicad test` passes both files in `parts/`.
- **Checks passing:** 207/207. They are:
  - `no_interference` for every leg, spreader, bolt and screw against what it passes;
  - `gap()` checks for the feet spread, the bolt and screw edge distances, the washer seats, the housing core and the tie height;
  - `gap()` checks in `Pair` for the height from the driveway and the feet standing on it;
  - two checks computed from the beam's own section (beam bending, housing bearing).
- **Warnings:** none, and no info. The option file `parts/sawhorse_trestle.py` allows `unused-port` on its shared parts with a reason.
- **Edit->build cycles:** about 35. The failures and how each was found:
  - A cut that "removes nothing": the leg did not reach the floor slab. The build error named it.
  - The leg's turn about its axis was wrong. I measured the face centres to see which way the frame lay (see Friction).
  - An unassigned datum, a duplicate port name (`shank`, `floor`, `ground`), and a negative extrude depth from a sign error. I found the sign error with a debug print.
  - `wood.dado` refused the 15deg leg (`bad-joinery`), so I wrote the housings as `Cut`s.
  - `meeting(beam, leg)` notched the beam's top edge. It used the raw, uncut leg, which I saw in the removed volume and bbox.
  - `gap()` refused a datum port, so I added a context driveway.
  - A screw modelled at its thread diameter overlapped its pilot hole. I modelled the thread at its root diameter.
  - Washer seats, wall margins (9.7mm against 10mm, fixed by re-centring the screws and shortening them to 70mm) and a bolt 10mm too long (fixed by changing M8x130 to M8x120).
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing, reviewing-a-design.
- **Matches the conventional design:** yes, in structure. It is a 2x4 beam on edge, four splayed legs housed in it and bolted twice each, spreader ties, and bolts and screws named in a bill of materials.
  - The language limit: the wood kit refuses a 15deg joint (`bad-joinery`: "need a square corner"), so the angled housings are written out as `Cut`s.
  - The author's call: the spreaders are screwed into end grain (flagged in the docstring).

## Design

Pieces, per horse (the main part `Pair` is two horses 1000mm apart on a driveway):
- **Beam:** 1 x 38x89 2x4 on edge, 1000mm, pine. Its 38mm top edge carries the board (`load="down"`).
- **Legs:** 4 x 2x4, pine. Splay is 15deg across and 10deg along the beam, and each leg is 709mm along every edge.
  - The top is cut level at z=675, 25mm under the beam's top, and bears up on the roof of a 12.67mm housing in the beam's side.
  - The foot is cut level on the floor.
  - Housing depth is `wood.dado_depth(38mm)`, a third of the board.
- **Spreaders:** 2 x 2x4, pine, laid flat between each end's two legs at 230mm up. Their ends are bevelled to the leg faces and housed 12.67mm in each leg (288mm long at the longest edge).
- **Bolts:** 4 x M8x120 hex bolts (ISO 4014) with washers (ISO 7093-1, 24x2) and nuts (ISO 4032), steel. Two per end go through both legs and the beam. Washers sit on 26mm spot faces cut flat across each leg's sloping face, and the 9mm bore (ISO 273 medium) is drilled once through the stack.
- **Screws:** 8 x 5x70 wood screws, steel. Two per leg go through a 5.5mm clearance hole, square to the leg's face, into a 3.5mm pilot in the spreader's end grain.
- **Driveway:** concrete context part, not made.
- **Cutters:** the floor and top-plane slabs, `BoltHole` and `ScrewHole` are `Tool`s, not pieces to make.

Options (compared with `aicad compare parts/sawhorse.py:Horse parts/sawhorse_trestle.py`, sheet at `out/compare/compare.md`):
1. **Chosen:** four compound-splayed legs bolted to the sides of a beam on edge, housed, with end spreaders. It stands 1130 x 453 x 700mm, 8345g, 19 parts.
2. **Modelled:** two A-frame ends with the beam laid on the leg tops, screwed down into end grain (`parts/sawhorse_trestle.py`). It stands 1000 x 406 x 700mm, 7326g, 7 parts, and its screws are listed, not modelled.
   - Its legs stand upright along the beam: leg bbox 89mm along x (`bbox(trestle.leg_en)`), against 211mm for option 1.
   - Only end-grain screws resist racking along the beam, so `decisions.md`'s "fewer pieces" rule does not apply: the two do not carry the load equally.
3. **Rejected at once:** a folding horse, since the user asked for one that does not fold.

Departures from a skill's convention:
- `making-joints` asks for a kit joint at every box corner. This is a frame of slanting legs, not a box, so the housings are written out as `Cut(beam, by=leg)` and `Cut(leg, by=spreader)`.
- `mounting-and-bracing` is about wall brackets. It is listed only because the foot and seat ports sit on cut faces ("load across"), so I answer it as not applicable except its load item.
- Weak joint, flagged in the docstring: the spreader screws sit in end grain.

## Check items

designing-an-object:
- `designing-an-object/intake`: **holds**. The docstring's "Intake" section covers purpose, load, plain or fancy, and size, process, material, tools and fixings, each marked given or assumed. It also quotes the user's words.
- `designing-an-object/options`: **holds**. The docstring lists three options with the chosen one and why. Both plausible structures are modelled, and the why cites the compare numbers above.
- `designing-an-object/pieces`: **holds**. One Part per physical piece: Beam, 4 Leg, 2 Spreader, 4 HexBolt, 8 Screw, plus the context Driveway. Process and material come from `Timber` (none, pine), `Steel` (none, steel) and `Driveway` (none, concrete), and `aicad inspect` shows each. Assemblies `Horse` and `Pair` place them.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows:
  - `pair.a.top` load -z;
  - `foot_en/es/wn/ws` load +z;
  - `seat_en/es/wn/ws` load -z;
  - `pair.ground.top` load -z.
  - No load-unsupported or load-on-brace warning. There is no hole-pattern port.
- `designing-an-object/skills-answered`: **holds**. Every item below has evidence or a reason.
- `designing-an-object/checks-pass`: **holds**. `aicad build` gives ok with 207 checks passed and no diagnostics. `aicad test` gives "ok — 2 parts passed".
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See Design and the docstring's "Departures".

making-joints:
- `making-joints/corner-joint`: **not applicable**. There is no box or carcass corner. The joints are housings written out with `Cut` (docstring "Joints"), and none is a butt.
- `making-joints/plywood-corner`: **not applicable**. There is no plywood in the object; the user's sheets are the workpiece.
- `making-joints/bottom-groove`: **not applicable**. There is no box or drawer.
- `making-joints/shelf-housed`: **not applicable**. There is no shelf. The nearest thing, the spreader tie, is housed 12.67mm in each leg: `aicad measure "pair.a.c_tie_en.removed"` = 43533mm³.
- `making-joints/back-rebated`: **not applicable**. There is no carcass back.
- `making-joints/depth-limit`: **holds**. There is no `bad-joinery` error. `"bbox(pair.a.c_beam_en)"` gives a housing 12.6667mm deep in a 38mm board, a third and under the kit's half. The kit's calls could not be used at 15deg, so the depth is `wood.dado_depth(38mm)`.
- `making-joints/sliding-lid`, `making-joints/hinged-lid`, `making-joints/front-rail`: **not applicable**. There is no lid or rail.

mounting-and-bracing:
- `mounting-and-bracing/load-stated`: **holds**. The ports and loads are the `inspect` lines above, in the part's own axes (the horse stands upright). Each is on a face that bears: the floor or the leg's level top.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. There is no bracket or hook. The beam's top is the carrying face and nothing stands on it (no `port-obstructed`).
- `mounting-and-bracing/brace-below`: **not applicable**. There is no bracket. The spreaders are ties, and their height is checked by `gap(horse.tie_e, ground.top, 175..280mm)`, which measures 211mm.
- `mounting-and-bracing/arm-length`, `mounting-and-bracing/wall-fixing`, `mounting-and-bracing/shelf-fixing`, `mounting-and-bracing/hanging`: **not applicable**. There is no shelf or wall; the horse stands on the floor.
- `mounting-and-bracing/print-orientation`: **not applicable**. The object is pine, not printed.

reviewing-a-design:
- `reviewing-a-design/intake`: **holds**. The user's words beside the docstring:
  - a pair, 2x4 timber and ~700mm are all in the model;
  - weight on a board is covered by the 1.5kN bending check (5.98MPa against 7) and the housing bearing check (0.67MPa against 1.0);
  - no wobble or fold is covered by feet 453mm across and 1130mm along, two bolts per leg, and the tie.
  - The option compared (a trestle) is one the words leave open. Bought parts name their datasheets (ISO 4014, 4032, 7093-1, 273) because the catalog has no M8 (`aicad catalog M8`: no match).
- `reviewing-a-design/views`: **holds**.
  - `out/pair-iso.png`: the pair on its driveway.
  - `out/pair-front.png`: the pair from the front.
  - `out/pair.a-from+x-y+z.png` and `out/pair.a-right.png`: one horse, from a corner and end-on (the A of the legs).
  - `out/pair.a-iso-section-xy-643mm.png`: bolts through legs and beam.
  - `out/pair.a-iso-section-xy-240mm.png`: spreaders and screws.
  - `out/pair.a-iso-section-xz-m490mm.png`: housings in the beam face.
  - `out/pair.a-iso-section-yz-384mm.png`: a bolt through both legs, the beam and the housing roofs.
  - `out/pair.a-iso-section-yz-455mm.png`: a spreader end in its housing.
- `reviewing-a-design/sizes`: **holds**. See Measurements. Walls measured between features:
  - bolt shank to the beam's lower edge 28mm, to its top 53mm, to its end 68.7mm, to a leg's top 28mm, to a leg's nearer edge 18.4mm;
  - screw pilot to the spreader's top 10.9mm and underside 10.8mm;
  - beam core between a leg's two housings 12.67mm.
- `reviewing-a-design/evidence`: **holds**. Each fastener followed end to end:
  - Head seat: washer flat on the spot face, `gap(bolt.seat_head, c_bolt_es_0.faces)` = 0mm.
  - Clearance: 9mm bore round an 8mm shank, `no_interference` passes.
  - Nut: sits on its washer, with 7.7mm of thread past it.
  - Length: 120mm covers washers, 101.5mm of legs and beam, and the nut.
  - Far end: nearest part is the spreader at 393mm.
  - Screw: clearance hole through the leg, pilot into the spreader, thread tip 11.6mm from the spreader's underside.
- `reviewing-a-design/break-checks`: **holds**. Each check fails when its param is pushed:
  - `-o pair.a.across=5deg` fails both feet gaps (131mm against >=350mm).
  - `-o pair.a.bolt_end=20mm` fails the bolt-to-underside gaps (16mm).
  - `-o pair.a.bolt_off=35mm` fails the leg-edge gaps (5.8mm).
  - `-o pair.a.housing=17mm` fails the core gap (4mm).
  - `-o pair.a.housing=5mm` fails the housing bearing check.
  - `-o pair.a.beam.depth=60mm` fails the bending check and the height gap.
  - `-o pair.a.height=750mm` fails the height gap.
  - `-o pair.a.spreader_z=420mm` fails the tie-height gap (401mm).
  - `-o pair.a.floor.thick=500mm` fails the feet-on-floor gaps (100mm) and the feet gaps.
  - `-o spacing=300mm` fails `no_interference(a, b)`.
  - `-o pair.a.bolthole_e0.hole_d=7mm`, `-o pair.a.screwhole_en0.clear_d=4mm` and `-o pair.a.screwhole_en0.pilot_d=2mm` each fail their fastener `no_interference` checks.
  - The leg-to-beam, leg-to-spreader and leg-to-leg `no_interference` checks cannot fail by a param, because a `Cut` removes the overlap by construction. They guard a later edit that drops a cut. The screw wall margin is 10.8mm against 10mm and is not wide.
- `reviewing-a-design/objections`: **holds**. Listed and answered in the docstring's Review item 6:
  - narrow 38mm top: the usual 2x4 on edge, the board lies across two;
  - bolt holes weaken the beam: they sit at the legs where the moment is near zero, 28mm from the lower edge;
  - made: legs cut level at both ends, housing chiselled as a 12.67mm wedge, 9mm hole drilled once along y;
  - assembled: the drill path is clear of every other part (`"distance(pair.a.bolt_e0, pair.a.spreader_e)"` = 385mm), and the screws go in square from outside;
  - taken apart: nuts and screws are accessible;
  - tipping: outer feet 226mm either side, about 18deg across before it goes over;
  - the weak joint: the spreader's end-grain screws carry only the spreading thrust.

## Measurements

The commands were run through the session's `bin/aicad` with `--root project`.
- About 700mm high, `measure parts/sawhorse.py "distance(pair.a.beam.top, pair.ground.top)"`: 700mm. The same for `pair.b` gives 700mm, and `"bbox(pair.a)"` has z max 700mm.
- A pair, `"bbox(pair.a)"`: 1130.06 x 453.079 x 700mm. `"bbox(pair.b)"` is identical, 962mm beam to beam.
- Beam, `"bbox(pair.a.beam)"`: 1000 x 38 x 89mm.
- Take my weight:
  - The `beam bending under 1.5kN` check gives 5.98MPa against 7.
  - The `housing bearing under 750N` check gives 0.67MPa against 1.0.
  - Horse mass, `"mass(pair.a)"`: 8344.71g.
- Not wobble or fold:
  - Feet across, `"distance(pair.a.foot_en, pair.a.foot_es)"`: 374.4mm between inner edges.
  - Feet along the beam, `"distance(pair.a.foot_en, pair.a.foot_wn)"`: 946mm.
  - Spreader height, `"distance(pair.a.tie_e, pair.ground.top)"`: 211mm.
  - Two bolt bores per leg, 34.4mm apart.
  - Housing, `"bbox(pair.a.c_beam_en)"`: 12.67mm deep. Core between the two housings, `"distance(pair.a.c_beam_en.faces, pair.a.c_beam_es.faces)"`: 12.67mm.

## Friction

- Wanted: a kit housing for a leg meeting a board at 15deg (`wood.dado(leg, spreader)`). Had to write: `Cut(leg, by=spreader)` and `Cut(beam, by=leg)`. Fix: kit calls that accept non-square corners, or a `wood.housing`.
- Wanted: to place a leg at a compound tilt with a plain `.at(..., tilt=)`. Had to write: `Datum.frame(normal=(x,y,z), turn=)` and compute the turn by hand. For a normal within some angle of z the frame uses +y, not "+z projected", and the turn's sign is not stated; I found both by measuring face centres. Fix: a tilt placement, or document the threshold and the turn direction with a tilted example.
- Wanted: the leg's foot and top as faces of the leg with a stated load. Had to write: a `Tool` slab, `Cut`, and a port on `Cut(...).faces`. Any port on cut faces makes the build list `mounting-and-bracing` ("load across") although the load is square into the face. Fix: read cut-face ports' normals like part-face ports.
- Wanted: `meeting(beam, leg)` to be the cut leg's overlap. Had to write: `Cut(beam, by=leg)`. `meeting` uses the raw leg and notched the beam's top edge, which the docs' "own placed bodies" does not make obvious. Fix: say it ignores earlier cuts, or give it an `after_cuts` option.
- Wanted: `gap(beam.top, floor)` for the height, with the floor a datum port. Had to write: a context `Driveway` part (concrete, defined in `project.toml`). Fix: let `gap` take a datum, or expose a measured height or `bbox()` inside `checks()`.
- Wanted: measured numbers (section, span, bbox) inside `check()` for the stress checks. Had to write: arithmetic on params (`self.beam.thick`, `self.beam.depth`, `self.leg_x`). Fix: expose bbox, volume and area to `check()`.
- Wanted: an M8 bolt, nut, washer and a wood screw from the catalog (it stops at M5). Had to write: custom `HexBolt` and `Screw` parts with ISO sizes. Fix: extend the catalog to M6-M12 with hex bolts, nuts, washers and wood screws.
- Wanted: a screw in a pilot hole not to be an interference. Had to write: the thread modelled at its root diameter with a separate smooth shank, since `no_interference(screw, spreader)` flagged the thread-over-pilot overlap. Fix: a fastener kind whose pilot overlap is expected.
- Wanted: a quieter build. Had to write: every build prints all four skills' full Check lists (about 40 lines), which I piped through grep. Fix: a `--quiet` flag, or print the lists once.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/sawhorse-2/project/out/pair-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/sawhorse-2/project/out/pair-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/sawhorse-2/project/out/pair.a-from+x-y+z.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/sawhorse-2/project/out/pair.a-right.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/sawhorse-2/project/out/pair.a-iso-section-xy-643mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/sawhorse-2/project/out/pair.a-iso-section-xy-240mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/sawhorse-2/project/out/pair.a-iso-section-xz-m490mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/sawhorse-2/project/out/pair.a-iso-section-yz-384mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/sawhorse-2/project/out/pair.a-iso-section-yz-455mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/sawhorse-2/project/out/compare/compare.png` (and `compare.md`)

Files, all under the session's project: `project.toml`, `.gitignore`, `parts/sawhorse.py` (main part `Pair`) and `parts/sawhorse_trestle.py` (option 2).