# Sawhorses (session sawhorse-2): carpentry (process none), pine

## Result

- **Builds:** yes. `bin/aicad build parts/sawhorse.py --root .../project` gives "ok — 34 checks passed".
- **Checks passing:** 34/34 on the pair (`parts/horse.py` alone: 16/16). `aicad test` passes both parts files. The horse's checks are:
  - 10 `no_interference` checks: each leg against the beam and against its rail, each rail against the stretcher.
  - Beam bending: 5.8 N/mm2 under 1500N at midspan, against the 8.0 N/mm2 design strength. That is C16 f_m,k 16 x 0.65 / 1.3 (Eurocode 5).
  - Tipping across the beam, 363Nm against 210Nm needed. Tipping along it, 926Nm against 210Nm.
  - Notch depth: 10mm, at most a third of the beam's 38mm.
  - Leg splay: 15deg, inside the 10 to 20deg range.
  - Rail height: in the lower half of the horse.
  - The pair adds a `gap()` of 1162mm between the two beams' inner faces (allowed 1100 to 1250mm) and a `no_interference` between the two horses.
- **Warnings:** none, and no info lines. Two `unused-port` infos appeared when each horse exposed both beam sides. I tried an `allow`, which raised `unused-allow`. I fixed it for real by turning horse_b 180deg so both horses use the same single `beam_side` port.
- **Edit->build cycles:** about 10.
  1. `ambiguous-part`: I added `__main_part__`.
  2. `bad-joinery` ("beam and leg_0 meet at 179.654deg ... write the joint out with meeting() and Cut"): I wrote the joints out with `meeting()`/`Cut()`.
  3. A rail housing 19.7mm deep, more than half the leg: I found it with `aicad measure housing_m0.bbox` and recomputed the rail length.
  4. `unknown-param`: a tuple attribute is not a param, so I switched to Length params and a mirrored `RightLeg` subclass.
  5. A gap check named a face inside a child: I forwarded a port from the horse.
  6. An `encapsulation` error: I put the ports on `Beam` and forwarded them.
  7. `unused-port` info, then `unused-allow` info: fixed by the 180deg turn above.
  8. Final: explicit `process = "none"` on every Part, plus the extra checks.
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing.
- **Matches the conventional design:** partially.
  - What matches: a 2x4 top beam on edge, four 15deg compound-splayed legs notched into the beam, lower rails across each leg pair, and a lengthwise stretcher. Fixed, 700mm to the beam top.
  - Language: the wood kit's joints need a square corner, so every joint is written out with `meeting()` and `Cut()`.
    - Each joint is a wedge housing: the overlap of the sloping leg face with the board.
    - A maker would slope the rail's ends to match the leg face. `Cut` only removes the overlap, so the rail ends stay square.
    - Housing depth runs 2.4 to 12.2mm for that reason.
  - Language: the catalog has no wood screw. I used a custom `Bolt` for the clearance holes through the outer leg. The pilot holes in the beam and rails are not modelled.
  - Author: I did not model plywood gussets or an I-beam flat top. The rails and stretcher do the bracing instead.
  - Guidance: nothing in the skills covers a splayed or angled wooden structure. `making-joints` is written for boxes and carcasses.

## Design

**Pieces.** All 2x4 (38 x 89mm) pine, `process = "none"`, one Part per board. Per horse, 8 parts, 10.2kg:
- `Beam`, 900mm, on edge. Its top is loaded "down".
- 4 legs: `Leg` and `RightLeg`, which differ only in which face is outer. Each leans 15deg across and 15deg along the beam. They straddle the beam and are notched 10mm into its faces, so the notch is a wedge. They are glued and screwed.
- 2 `Rail`, 285mm, flat. The rail ends are housed up to 12.2mm in each leg pair, with 2 screws through each leg into the rail end.
- 1 `Stretcher`, 1112mm, flat, housed 12.7mm into the top of each rail.
- 2 clearance holes per leg for the beam screws and 2 for the rail screws, 5.5mm from the custom `SCREW` Bolt (5 x 80mm).
- Each foot has a port with load "up".
- Trim blocks (`Tool`) cut every leg's foot and top flat, to the floor and to the beam's top.

**The pair.** `parts/sawhorse.py` places two Horses 1200mm apart, the second turned 180deg. The intake, options and bill of materials are in its docstring.

**Options, from `aicad compare parts/horse.py --option "compound parts/horse.py" --option "across-only parts/horse.py -o splay_x=0deg"`:**
1. Compound splay (chosen): 1238 x 484 x 700mm, 10.2kg, 16/16 checks.
2. Across-only splay: 900 x 472 x 700mm, 9.5kg, 15/16 checks. The one failing is my splay-range check, as expected. Both tipping checks pass.
   - Rejected for "not fold": with the legs upright along the beam, only the joints resist lengthwise folding. aicad has no folding check, so this is a judgement.
3. Straddle legs flat on the beam, splayed along it only, with plywood gussets (plankbuild.com). Not modelled.
   - Its half-width across the beam is 57mm. That gives 85Nm against the 315Nm the tipping check needs, which is 3.7 times short, so it was rejected for "not wobble".
   - It cannot be built by an `-o` override either: with no splay across, the rail between the legs collapses to 33mm and the build fails with `reference-cardinality`.

**Departures from skills:**
- `making-joints`: every joint is written out, as the skill allows.
- `making-joints`: no corner is a box corner.
- `mounting-and-bracing`: this is not a bracket, so only `load-stated` applies.

**Sources** (also in the code comments):
- 2x4 = 38 x 89mm: en.wikipedia.org/wiki/Dimensional_lumber
- C16 f_m,k = 16: engineeringtoolbox.com/structural-softwood-strength-classes-d_1804.html
- k_mod 0.65 and gamma_M 1.3: calcs.com/docs/calculators/eu/beams/EUtimberCustomComplexBeam
- 15deg splay, 36in beam, horses about 4ft apart, 2-1/2in screws: plankbuild.com/blog/how-to-build-sawhorses/
- 15deg splay: finehomebuilding.com/forum/buildin-me-sum-sawhorses

## Check items

- designing-an-object/intake: **holds**. The `parts/sawhorse.py` docstring lists purpose, load, plain or fancy, height, material, process, fixings, beam length, spacing and splay, each marked given or assumed.
- designing-an-object/options: **holds**. The docstring lists compound (chosen) against across-only, both modelled, with `compare` numbers (above). A third option, the plankbuild straddle, is rejected by calculation.
- designing-an-object/pieces: **holds**. One Part per board (`Beam`, `Leg`, `RightLeg`, `Rail`, `Stretcher`), each with `process = "none"` and `material = "pine"`. `Horse` and `Sawhorses` are Assemblies with no body.
- designing-an-object/loads: **holds**.
  - `inspect` shows `beam.top` load -z (down), and `foot_0..3` load +z (up) on the cut faces. The build has no `load-unsupported`, `load-on-brace` or `port-obstructed`.
  - The screw hole patterns carry no `hardware=` port. The joints are written-out housings, so no `load-unstated` arises.
- designing-an-object/skills-answered: **holds**. This report answers every item below.
- designing-an-object/checks-pass: **holds**. "ok — 34 checks passed", with no diagnostics and `aicad test` 2/2.
- designing-an-object/measured: **holds**. See Measurements.
- designing-an-object/explained: **holds**. The departures are in the docstring and in Design above.
- making-joints/corner-joint: **holds**.
  - The object has no box or carcass corners.
  - Its angled joints are written out with `meeting()` and `Cut()`, which the item allows. The kit itself refuses them: `bad-joinery`, "meet at 179.654deg".
  - No `wood.butt` is used. The notches are `notch_0..3`, the housings `housing_0..3` and the laps `lap_0..1`.
- making-joints/plywood-corner: **not applicable**. There is no plywood.
- making-joints/bottom-groove: **not applicable**. There is no box or drawer.
- making-joints/shelf-housed: **not applicable** (no carcass). The nearest thing is the rail, whose ends are housed in the legs (12.2mm at most, under a third of the leg). The stretcher is housed 12.7mm into each rail (`lap_m0.bbox`, size 89 x 89 x 12.7mm).
- making-joints/back-rebated: **not applicable**. There is no carcass.
- making-joints/depth-limit: **holds**.
  - The build has no `bad-joinery` error.
  - Measured with `aicad measure parts/horse.py "notch_m0.bbox" "housing_m0.bbox" "lap_m0.bbox"` (the lap's depth is its z size):
    - notch depth 10.05mm in the 38mm beam;
    - housing depth 12.19mm in the 38mm leg;
    - lap depth 12.7mm in the 38mm rail.
  - All are at most a third, inside the one-half limit.
- making-joints/sliding-lid: **not applicable**. There is no lid.
- making-joints/hinged-lid: **not applicable**. There is no lid.
- making-joints/front-rail: **not applicable**. There is no shelf. The rails here are structural ties, not a jar rail.
- mounting-and-bracing/load-stated: **holds**. `Beam.top` is `load="down"` (line 48 of `parts/horse.py`). The `foot_*` ports are `load="up"` on the cut foot faces (`self.port(f"foot_{j}", ... .faces, load="up")`). No load warning in the build.
- mounting-and-bracing/arm-under-shelf: **not applicable**. There is no bracket or hook. The loaded beam top has nothing standing on it, with no `port-obstructed` or `load-on-brace`.
- mounting-and-bracing/brace-below: **not applicable**. It is not a bracket. The braces are the rails and stretcher, in the lower half. The check "the rails tie each pair of legs in the lower half of the horse's height" passes.
- mounting-and-bracing/arm-length: **not applicable**. There is no shelf bracket.
- mounting-and-bracing/wall-fixing: **not applicable**. The horse is free-standing.
- mounting-and-bracing/shelf-fixing: **not applicable**. There is no shelf.
- mounting-and-bracing/hanging: **not applicable**. Nothing hangs on a wall.
- mounting-and-bracing/print-orientation: **not applicable**. It is carpentry, not FDM.

## Measurements

The user gave one size: about 700mm high.

- `bin/aicad measure parts/sawhorse.py "bbox(horse_a)" "bbox(horse_b)" "bbox(horse_a.beam)"` gives:
  - horse_a: z from 0 to 700mm, size 1238.27 x 483.878 x 700mm.
  - horse_b: z from 0 to 700mm.
  - horse_a beam: z from 611 to 700mm, which is 89mm on edge, so the beam top is exactly 700mm.
- `bbox(sawhorses)` gives 1238.27 x 1683.88 x 700mm.
- `distance(horse_a.beam_side, horse_b.beam_side)` gives 1162mm.
- `mass(horse_a)` gives 10200g.

## Friction

- Wanted: the wood kit's `wood.dado` and `wood.rebate` on a leg that meets the beam at an angle. Had to write: `meeting()` plus `Cut()` by hand for every joint, with the housing depth varying along the rail. Fix: let the kit joints take a non-square meeting, or add an angled housing/birdsmouth. The refusal text ("meet at 179.654deg", for a leg leaning about 21deg) also reads oddly.
- Wanted: to tilt a Box by a compound angle with one call. Had to write: a `Datum.frame` with a hand-computed normal, then `turn=90*deg` found by trial. `aicad help frames` says v is the +z projection, but the `inspect` values for a tilted normal did not match my hand calculation. Fix: a tilt placement (`.tilt(...)`), or a worked example of u and v for a tilted normal.
- Wanted: each leg's foot and top cut flat inside the `Leg` part. Had to write: a `Tool` block and a `Cut` per leg in the assembly, and take the foot port from `Cut.faces`. That worked, but I did not know it would. Fix: show a plane-trim idiom in `help features`.
- Wanted: a tuple of hole positions as a Part attribute. Had to write: Length params plus a `RightLeg` subclass that sets `outer = "+u"`. Fix: let a tuple of Lengths be a param, or give Holes a mirror option.
- Wanted: a `check()` that reads the model (notch depth from `notch_m0.bbox`, the beam's height). Had to write: checks computed from my own params, which can drift from the geometry. Fix: expose `bbox`/`volume` of features and meetings inside `checks()`.
- Wanted: a wood screw in the catalog. Had to write: a custom `Bolt(clearances=...)`. The pilot hole in the receiving board is not modelled. Fix: add wood screws, and a helper that drills clearance in one board and pilot in the other.
- Wanted: to put a port on a child's face for a pair-level `gap()`. The refusal was `encapsulation` ("use one of its ports"), and a check on a grandchild's port was refused too. Had to write: ports on `Beam`, forwarded by `Horse`. Fix: the error could say "forward it with `self.port(..., self.child.port)`".
- Wanted: a placed child to use only one of two same-named ports without `unused-port` info. Had to write: the second horse turned 180deg so both use `beam_side`. An `allow` gave `unused-allow` info. Fix: `unused-port` should not fire for a port a sibling instance of the same class uses.
- Wanted (web): an authoritative sawhorse plan with its geometry, a tip-stability or load rating for a trestle, and a rail height. Found only summaries of blog and forum plans, and the extracts disagree on how the legs are splayed. WebFetch of Instructables returned nothing, the Home Depot page was empty, myoutdoorplans.com gave 403, and www2.familyhandyman.com did not resolve (the familyhandyman.com page did load). Not found: any standard for sawhorse tipping or capacity. The 20% sideways push, the 1500N load and the 230mm rail height are my assumptions, marked as such.
- Wanted: a third structural option (straddle legs along the beam only) modelled for `aicad compare`. Had to write: reasoned through the same tipping formula in the docstring. An `-o` override could not build it (see Design). Fix: structural options as subclasses were allowed, but the Horse geometry assumes a splay across.

## Renders

All under `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/sawhorse-2/project/out/`:
- `sawhorses-iso.png`
- `sawhorses-front.png`
- `sawhorses-right.png`
- `sawhorses-top.png`
- `sawhorses-iso-section-yz-m387mm.png` (through the leg tops and the beam notch)
- `sawhorses-iso-section-yz-m511mm.png`
- `sawhorses-right-section-yz-m511mm.png` (through the rails and the leg housings)
- `sawhorses-iso-section-xz-m600mm.png`
- `sawhorses-front-section-xz-m600mm.png` (through the stretcher laps)
- `sawhorses-iso-section-xy-230mm.png` (through the rails and the stretcher)
- `sawhorses-iso-section-xy-660mm.png` (through the beam and the leg notches)
- `compare/compare.png`
- `compare/compare.md`
- `compare/compound-iso.png`
- `compare/across-only-iso.png`