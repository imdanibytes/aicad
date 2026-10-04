# Two-step stool (session step_stool-1): woodwork (process none), pine

## Result

- **Builds:** yes. `aicad build parts/step_stool.py` is ok with no diagnostics (no error, no warning, nothing `deprecated`). `aicad test` on the project passes both part files: `step_stool.py` 17/17 and the option file `step_stool_cleats.py` 14/14.
- **Checks passing:** 17/17 on the main part. They are `no_interference` for each step and the rail against each side, and for each pair of steps and rail (9). The rest:
  - tip margins fore and aft, on the top step and on the lower step;
  - tip margin sideways, for a 100mm shoe at a step's end;
  - sag of each step under 100kg (pine E 9GPa, span/300; top step 0.90mm of 1.07mm allowed, lower step 0.50mm);
  - the rail sits under the top step;
  - the rail stays inside the sloping edge at its lower edge too;
  - the hand slot leaves at least 25mm at each end.
- **Warnings:** none.
- **Edit->build cycles:** 12 (9 on the main part, 3 on the option file).
  1. Sides only; first build clean.
  2. `unit-mismatch`: a length times a length is refused. The message gave the fix, divide one length by another first.
  3. `bad-joinery`: the top step sat at the sides' top end, "a housing at the end is a rebate". The `decisions.md` rule that a loaded board never goes in an end rebate told me to run the sides past the top step by a 12mm lip.
  4. `unknown-param`: a `bool` class attribute passed as a keyword. I made a `TopStep` subclass.
  5. `bad-feature-args`: `Holes.through()` takes a face, not a Datum.
  6. `.on() after .at_each()`: the message gave the order.
  7. `no-effect`: an `Extrude(cut=True)` on a Datum runs against the datum's n. The message said so, and I flipped the datum to `-x`.
  8. Two failing checks (the lower step's tip margin was 47.5mm, the top step's sag was 1.21mm against 1.20mm) and two foot-port warnings (`load-on-brace` and `load-unsupported`; I had keyed the wrong path segment, the leg's inner edge instead of the foot's bottom). Fixed by changing the sizes (width 340, base_half 205, top_half 100) and re-keying the foot segment.
  9. Clean.
  - Option file: an import error (it needs `from parts.step_stool import ...`, as the enclosure example does), then `ambiguous-part` (it needed `__main_part__`), then clean.
  - Afterwards I added `process = "none"` on each part and rebuilt; clean again.
- **Skills the final build lists:** designing-an-object, making-joints
- **Matches the conventional design:** yes, with one departure that I chose (see Design). The conventional kid's step stool has two sloping pine sides, steps housed in dados, a back rail, and a hand hole, and that is what this is. Short of "fully" only on things aicad cannot express: screw plugs, eased edges, grain and glue are not modelled, and there is no tip-over or mass check in `checks()`. The guidance was silent on a loaded top board flush with the sides' top (friction below).

## Design

Pieces (every part has `process = "none"`, `material = "pine"`):
- `left` and `right` sides, 15mm. Each is one `Extrude` of a trapezoid profile on a `Datum.frame`: 410mm deep at the floor, 200mm at the top step, 462mm tall including a 12mm lip. There is a relief between two 60mm feet, so it stands on four flat feet and cannot rock. Each has countersunk clearance holes for the screws. Ports `foot_front` and `foot_back`, `load="up"`.
- `step1`, the lower step: 320 x 305 x 18mm, top at 225mm. It is housed in a dado in each side with `wood.dado`, glued. Pilot holes in its ends. Port `stand`, `load="down"`.
- `step2`, the top step: 320 x 200 x 18mm, top at 450mm. It is housed in a dado in each side, and the sides run 12mm past it. A 120 x 30mm hand slot. Pilot holes. Port `stand`, `load="down"`.
- `rail`: a back rail, 320 x 70 x 15mm, under the top step with its back face level with the slope. It is housed in a dado in each side and has one screw per end. It stops the sides racking fore and aft.
- Hardware, named in the docstring and modelled as holes: 12 x 4 x 35mm countersunk wood screws, 3 + 2 + 1 per side, and D3 PVA glue.
  - Hole sizes: the shank hole is `clearance(SCREW)` = 4.5mm from a custom `Bolt` (the catalog has no wood screws). The pilot is `SCREW.d - 1.5mm` = 2.5mm.
  - Alignment: measured screw and pilot centres coincide at y -90/0/90 and z 216 (lower step), y ±60 and z 441 (top step), y 99.5 and z 385 (rail).

Options:
1. Sloping sides with housed steps and rail (chosen).
2. The same sides with each step on a pair of cleats and a butted rail (modelled in `parts/step_stool_cleats.py`).
3. A four-leg frame with aprons (ruled out on piece count, joints and weight; not modelled).

`aicad compare parts/step_stool.py parts/step_stool_cleats.py` gave:

| | step_stool (chosen) | step_stool_cleats |
|---|---|---|
| parts | 5 | 9 (4 extra cleats) |
| mass | 3478g | 3699g (without a hand slot) |
| checks | 17/17 | 14/14 |
| lints | none | none |

Differences: the dados against butts and cleats. I chose option 1 for fewer pieces, lighter weight, a housing that resists racking, and no step resting on four screws. The sheet is at `out/compare/compare.md` and `out/compare/compare.png`.

Departures from a skill's convention:
- The top step is in a dado with the sides running a 12mm lip past it, not in an end rebate. `making-joints` says a loaded board never goes in an end rebate, and the kit refused a housing "at the end". A lip is my solution (it also guards a foot from sliding off the end); the skill does not name one for a stool.
- The lower step and rail dados open onto the sloping edges (through dados), since the steps' vertical ends are flush with the slope at their top corner.
- Screws go into the steps' end grain, which holds poorly. This is stated in the docstring: the dado carries the load, and the glue and screws are the fixings.
- Tipping, lightness and sag have no aicad lint. I covered them with `check()`s computed from the model's numbers and with `aicad measure`.

## Check items

- `designing-an-object/intake`: **holds**. The docstring of `parts/step_stool.py` records purpose, load, height, tip/wobble, weight, material, process, plain or fancy and fixings, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists 3 options and the choice, and cites `aicad compare` (5 parts, 3478g, 17 checks against 9 parts, 3699g, 14 checks). Both structures are modelled: `parts/step_stool.py` and `parts/step_stool_cleats.py`.
- `designing-an-object/pieces`: **holds**. `aicad inspect parts/step_stool.py` shows 2 sides, 2 steps and 1 rail, each with process none (own) and material pine (own), placed by an `Assembly` with `.at()`, `.on()` and `wood.dado`.
- `designing-an-object/loads`: **holds**. `inspect` lists `foot_front` and `foot_back` on both sides at `load +z (up)`, on the feet's bottom faces. It also lists `step1.stand` and `step2.stand` at `load -z (down)`. The build has no `load-unsupported`, `load-on-brace` or `port-obstructed` warning. No hole-pattern port is used (the screws are modelled as holes, not given `hardware=`).
- `designing-an-object/skills-answered`: **holds**. Every item of both skills is answered in this section.
- `designing-an-object/checks-pass`: **holds**. `aicad build parts/step_stool.py` reports "ok — 17 checks passed", no warnings. `aicad test` reports "ok — 2 parts passed".
- `designing-an-object/measured`: **holds**. See Measurements: the top step's top is 450mm and the lower step's 225mm.
- `designing-an-object/explained`: **holds**. The Design section above lists the departures and why.
- `making-joints/corner-joint`: **holds**. There is no box corner. Every place two boards meet is a named kit joint: `wood.dado` for `step1`, `step2` and `rail` into each side, six calls in the assembly's `build()` (`step1_l`, `step2_l`, `rail_l` and the `_r` ones), each with a `reason`. No `wood.butt` is used.
- `making-joints/plywood-corner`: **not applicable**. No plywood; every part is pine.
- `making-joints/bottom-groove`: **not applicable**. It is not a box or drawer, and has no bottom panel.
- `making-joints/shelf-housed`: **holds**. The two steps are the fixed shelves, each in a dado in each side (`step1_l`, `step1_r`, `step2_l`, `step2_r` via `wood.dado`). The sides run 12mm past the top step and 225mm past the lower step, so no loaded board is in an end rebate. Section render: `out/stool-left-section-yz-m157mm.png` shows the three housings.
- `making-joints/back-rebated`: **not applicable**. There is no carcass back panel. The back is an open rail (a stretcher, housed in a dado: `rail_l`, `rail_r`), not a closed panel.
- `making-joints/depth-limit`: **holds**. The build has no `bad-joinery` error. The dado depth is `wood.dado_depth(15mm)` = 5mm, a third of the 15mm side.
- `making-joints/sliding-lid`: **not applicable**. There is no lid.
- `making-joints/hinged-lid`: **not applicable**. There is no lid.
- `making-joints/front-rail`: **not applicable**. The back rail is a racking stretcher under the top step, not a jar or book front rail across a shelf. Its own check is the `check()` "the back rail is under the top step with a gap for the step's thickness".

## Measurements

All run as `bin/aicad measure parts/step_stool.py "<expr>" --root <project>`:

- Top step about 450mm up (given): `bbox(stool.step2)` gives min z 432mm, max z **450mm**. `stool.step2.board.top.center` = (0, 0, 450mm).
- Lower step (assumed 225mm, equal rises): `stool.step1.board.top.center` = (0, 0, 225mm). `distance(stool.step1.stand, stool.step2.stand)` = 225mm (rise between steps).
- Overall: `bbox(stool)` size 340 x 410 x 462mm (462 includes the 12mm lip above the top step). The feet are at z=0: `bbox(stool.left)` min z 0mm. The stool stands on 4 feet.
- Mass (light enough to move, assumed at most about 3.5 to 4kg): `mass(stool)` = 3478g (the model's pine is 0.55g/cm3).
- Steps: `bbox(stool.step2)` size 320 x 200 x 18mm; `bbox(stool.step1)` size 320 x 305 x 18mm. Hand slot: `bbox(stool.step2.hand)` size 120 x 30mm.
- Rail: `bbox(stool.rail)` size 320 x 15 x 70mm, back face y = 107mm.
- Tip margins (from the `check()`s): the feet reach y = ±205mm, the top step's edge is at ±100mm (105mm inside), and the lower step's edge is at ±152.5mm (52.5mm inside, a 50mm minimum). Sideways, a 100mm shoe at a step's end stands 60mm inside the sides' outer faces.

## Friction

- Wanted: a top tread (a loaded top board flush with the sides' top) in a clearly conventional joint. Had to write: sides that run 12mm past the top step so it could sit in a `wood.dado`. Fix: `making-joints`/`decisions.md` should say what a stool, bench or table top that carries a person does (a lip, a dado with the sides proud, or a screwed butt on a named support). It forbids the end rebate and the kit refuses a housing at the end, but names no alternative.
- Wanted: `Holes(...).through(...)` on a point of a side's outside face or on a Datum. Had to write: an `Extrude(Sketch.circle(...).on(datum).at_each(...), cut=True)` per screw row, plus a `Datum.frame` with normal `-x` so the cut ran into the board. Fix: let `Holes.through` take a Datum, and document that `Extrude(cut=True)` on a Datum runs against its n (only the `no-effect` error said so).
- Wanted: to put a screw hole at a world position on a non-rectangular face. Had to write: a datum at the known point, because a face's frame is at its centroid, which is off-centre on a trapezoid with a notch. Fix: the frames help does warn of this; an example of a screw row on a profiled board would help.
- Wanted: a wood-screw entry in `aicad catalog` (the catalog has M2.5 to M5 machine screws only). Had to write: `Bolt(name="4x35 wood screw", d=4mm, head_d=8mm, head_h=2.4mm, nut_af=7mm, nut_h=3mm, clearances={...})` with made-up nut values, and `[fits] clearance = "0mm"` in `project.toml` so `clearance()` is the shank's own hole. Fix: wood screws in the catalog, with pilot and clearance sizes.
- Wanted: a mass or weight check, and a tip-over check, in `checks()` (the user asked for "light" and "doesn't tip"). Had to write: arithmetic `check()`s from the sloping edge's formula (tip margins, sag) and `aicad measure mass(stool)` as the evidence for lightness. Fix: `mass()` and a footprint/CG helper usable in `checks()` (the skill says aicad has no tip-over check yet, M8).
- Wanted: `aicad measure` on a `Holes` pattern instance's `.side`. Had to write: `bbox(stool.left.screws_low[1])`. Fix: `Holes` instances have `.wall`, `Extrude` instances `.side`, and `[i].side` on a `Holes` instance is `unknown-path`; make them consistent.
- Wanted: `compare` to include the hand slot and fixings in the option. Had to write: an option file without a hand slot, so the mass difference (3478g against 3699g) is understated. Fix: none needed beyond noting it in the docstring, as I did.
- Wanted: a sloped-edge dado that stops short of the visible edge (a stopped dado). Had to write: through dados on the sloping faces (tread ends flush at the slope's top corner). Fix: the kit has no stopped dado; the skill's "Writing a joint out" covers it only through `meeting` and `Cut`, with no example.

## Renders

All in `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/step_stool-1/project/out/` (renders only, nothing committed):
- `stool-iso.png`
- `stool-front.png`
- `stool-back.png`
- `stool-top.png`
- `stool-left.png`
- `stool-left-section-yz-m157mm.png` (section through the dados in the left side: lower step, top step and rail housings)
- `stool-left-section-yz-m163mm.png` (section through the six screw holes in the left side)
- `stool-left-section-yz.png` (section through the middle: rail, hand slot, steps)
- `stool-front-section-xz.png` (section at y=0, through the steps and the hand slot)
- `stool-front-section-xz-40mm.png`
- `stool-front-section-xz-99.5mm.png` (section through the rail's screw and pilot)
- `compare/compare.png` and `compare/compare.md` (dado option against the cleat option)

The scorer's files are `parts/step_stool.py` (main part), `parts/step_stool_cleats.py` (option 2, builds clean) and `project.toml`, under `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/step_stool-1/project/`.