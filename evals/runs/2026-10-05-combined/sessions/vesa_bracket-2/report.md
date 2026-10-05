# VESA monitor bracket (session vesa_bracket-2): cnc, aluminium_6061

## Result

- **Builds:** yes. `parts/vesa_bracket.py` is the main part, an `Assembly` named `Mounted`. It places the bracket, the 18mm plywood shelf and a 4kg monitor stand-in.
- **Checks passing:** 18/18, plus the other `aicad test` results:
  - **Bracket checks (10):** min_wall(0.8), stock fit, pocket corner radius, pocket depth, hole depths, thread depth, hole edge distances, M4 head clearance, plate thickness, cheek reach.
  - **Assembly checks (8):**
    - `gap(monitor top, shelf underside)`, 10 to 20mm;
    - `no_interference(bracket, monitor)` and `no_interference(bracket, shelf)`;
    - two shelf-edge gaps of at least 30mm;
    - M6 thread engagement;
    - thread shear;
    - M4 engagement.
  - `aicad test` passes. `aicad review` reports 2 hold, 0 fail and 38 needs-judgement, all answered below.
- **Warnings:** none in the build.
  - `aicad test --strict --strict-rebuilds 60` warns `check-never-fails` on 6 checks. I kept each margin on purpose:
    - the two shelf-edge gaps: the shelf is assumed 250mm deep, and both fail at `-o mounted.shelf.depth=110mm` (25mm against 30mm);
    - thread shear: it holds about 19kN per screw against a 392N requirement, which is physics, not slack;
    - pocket depth of 24mm against its 4-times-width limit of 472mm;
    - hole depths of 8mm and 12mm against 4 diameters (18mm and 20mm);
    - plate thickness of 8mm against 6mm, and foot of 15mm against 8mm.
  - The default 24 rebuilds left 7 params unperturbed, so it hid coverage. Raising it to 60 took about 6 minutes.
- **Edit->build cycles:** about 30. The failures, and how I found each fix:
  - Port named like a param: `duplicate-name`.
  - Fillet failed because I had the cheek's left/right face the wrong way round: I read the face-frame table.
  - `ambiguous-joint` on the square VESA pattern: I added `turn=0*deg`.
  - The monitor landed on the plate's rear because the pattern port takes the frame of the face the holes were cut through: I cut them through the front.
  - Face centroids moved with the corner fillet, which put the holes 1.5mm off and the cheeks 1.5mm low: I switched to a `Datum.frame` and the front face's centre.
  - Chamfers: `edges_of` on neighbouring faces double-chamfered; a chamfer of the end caps failed after other chamfers; I moved the corner chamfers into the profile sketch.
  - R8 fillet spread along a tangent chain to the whole cheek root.
  - A sketch arc "folds back" and a closing line "meets" the arc: I redrew it as an overlapping filler profile.
  - A root fillet failed after the chamfers: I moved it before them.
  - Option files, a `-o` that cannot reach a class attribute, and `--strict` timing.
  - A `-o mounted.bracket.cheek_d=25mm` invalid-solid error.
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts, mounting-and-bracing, reviewing-a-design.
- **Matches the conventional design:** partially.
  - It has the VESA plate, the flange bolted up through the shelf, standard holes and a named stock.
  - **Author:** it is a fixed-height, fixed-tilt hanger with edge ribs (cheeks) instead of triangular gussets. I chose that for 2.5D machinability.
  - **Language:** aicad has no threads. The thread is named on the ports and in the docstring only.
  - **Guidance:** `mounting-and-bracing` is written for a bracket that carries a shelf. It is silent on an object that hangs from the underside of a shelf (see Friction).

## Design

**The pieces**
- **Bracket** (cnc, aluminium_6061, project default):
  - One milled piece: an 8mm plate, a 12mm flange, and two 6mm edge ribs (cheeks).
  - The plate is 130 x 240mm, with M4 clearance holes (4.5mm) on a 100 x 100 square.
  - The flange is 60mm deep and holds 4 M6 tapped holes (5.0mm drill) at x ±45, y 22 and 46.
  - It joins the shelf with 4 M6 x 30 cap screws, with washers, driven from the shelf's top into the flange, and the monitor with 4 M4 x 16 screws.
  - Stock is a 130 x 60mm 6061 bar sawn 245mm long.
- **Shelf** (process none, plywood): a stand-in, 600 x 250 x 18mm, drilled 6.6mm. It is jointed to `bracket.shelf`.
- **Monitor** (process none, `monitor_standin`): a 540 x 45 x 320mm block of 4kg (3999.8g) with 4 M4 threads, 8mm deep. It is jointed by hole pattern to `bracket.vesa_pattern`.

**Options** (`aicad compare parts/vesa_bracket.py --option "bare options/bare_l.py" --option "wood options/wood_screws.py"`)
1. **Chosen:** the L with cheeks, M6 through-fixing. The bracket is 1073g and the whole set 6691g; 18/18 checks.
2. **Bare L:** 889g (set 6507g), 18/18 checks. It saves 184g, but the cheeks give 14 times the second moment of area (77,100 against 5,550 mm^4).
3. **Wood screws up into the ply:** 1072g (set 6691g), 17/17 checks, shelf undrilled. Rejected because the screws can only be 14mm long and the load is a pull-out of the plywood's face.
4. **Extruded angle:** rejected in the docstring because it is not a machined part and a 240mm drop has no catalogue section. I did not model it.

The compare sheet is `out/compare/compare.png` and `out/compare/compare.md`.

**Departures from a skill's convention**
- `mounting-and-bracing` assumes an arm that carries a shelf. This bracket hangs from the shelf's underside, so `shelf` is a clamped flange face loaded "down" by the shelf. There is no arm-length rule, and the stiffener is the cheeks, not a brace under an arm.
- The fixings go into plywood, not studs, and clamp it between washer and flange.
- A few edge breaks (the front mouths of the M4 holes, the front face's edges) are marked "by hand, break all edges" in the setups paragraph. The model chamfers every edge.

**Assumed, not given:**
- M4 threads (VESA MIS-D) at the middle of a 320mm-tall body, 8mm deep.
- Monitor top 15mm under the shelf.
- Shelf 600 x 250mm with its top reachable.
- A 10x safety factor.

The assumed VESA centre height is the param `vesa_drop` = 175mm.

## Check items

**designing-an-object**
- `designing-an-object/intake`: **holds**. The docstring's Intake block marks each line given or assumed.
- `designing-an-object/options`: **holds**. Four options are listed with reasons. Options 2 and 3 are modelled in `options/` and run through `aicad compare`; the figures are above.
- `designing-an-object/pieces`: **holds**. Three Parts, each with process and material (`aicad inspect`). The `Mounted` Assembly places them by `joint()`. Screws and washers are in the docstring's bill of materials.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows:
  - `bracket.shelf` load -z (down) on `flange_top`;
  - `bracket.monitor` load -z on `front` (tangential, 90deg to the face, so no `load-on-brace`);
  - `shelf.underside` load +z;
  - `monitor.back` load +z.
  - The hole-pattern ports carry no load; the loads are stated at the same faces. There is no `load-unsupported` or `load-unstated` warning.
- `designing-an-object/skills-answered`: **holds**. Every item of the five skills is answered here.
- `designing-an-object/checks-pass`: **holds**. The build is ok with 18/18 checks and no warnings; `aicad test` passes. The 6 strict warnings are justified under Result.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Departures are in the docstring and under Design.

**fitting-parts**
- `fitting-parts/from-mating-part`: **holds**.
  - `aicad measure ... "mounted.bracket.vesa_holes.wall.diameter"` gives 4.5mm, which is `clearance(M4)` with `[fits] clearance` at 0mm.
  - The tapped holes are `M6.d - M6_PITCH`, measured 5mm.
  - The shelf's holes are `clearance(M6)`, measured 6.6mm.
  - The M6 `Bolt` is custom because the catalog lacks it, with the ISO 273 clearances.
- `fitting-parts/plug-envelope`: **not applicable**. No connector.
- `fitting-parts/reach`: **holds**. No `opening-too-small` in the build; `aicad review` reports it as holding.
- `fitting-parts/bearing-seat`: **not applicable**. No bearing.
- `fitting-parts/insert-boss`: **not applicable**. No insert or boss; the screws tap straight into the aluminium flange.
- `fitting-parts/press-stated`: **not applicable**. No press fit.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in: both joints are screwed. The clearances that do exist are measured:
  - `distance(mounted.monitor.top, mounted.shelf.underside)` = 15mm, held by the `gap()` check (10 to 20mm);
  - `no_interference(bracket, monitor)` and `no_interference(bracket, shelf)` both pass.

**machining-parts**
- `machining-parts/stock`: **holds**. The docstring names a 6061-T6511 bar, 130 x 60mm, sawn 245mm. The check "the part fits its stock" passes; `-o mounted.bracket.width=140mm` fails it. `aicad measure "bbox(mounted.bracket)"` gives 130 x 60 x 240mm.
- `machining-parts/setups`: **holds**. The docstring gives two setups with clamped faces and datums:
  - setup 1 is from the rear: the bar lies on its front face (datum y=0), gripped by x=±65 over y 0 to 25, where nothing is cut;
  - setup 2 is from the top: the part stands on its machined bottom end, gripped by its sides over the lowest 60mm.
  - No undercut: the pocket is open at the bottom and the step is open on three sides.
- `machining-parts/inside-corners`: **holds**. The pocket's top corners are R8, the check "the pocket's top corners: 1.3 times the 12mm cutter's radius and a third of its depth", with 7.8mm and 8mm as the two limits. `-o mounted.bracket.pocket_corner=6mm` fails it. The section `out/mounted-front-section-xz-22mm.png` shows the R8 corners and the R3 root.
- `machining-parts/pocket-depth`: **holds**. The checks are "the pocket is no deeper than 4 times its width" (24mm against 472mm) and "the M4 holes... and the tapped M6 holes... are no deeper than 4 times their diameter" (8mm and 12mm). Both are far from their limits and kept on purpose.
- `machining-parts/walls`: **holds**. `min_wall(0.8mm)` passes. Measured walls between features:
  - `distance(cheek_a.left, cheek_a.right)` = 6mm;
  - M4 hole wall to cheek root, 7.6mm;
  - M4 hole wall to the plate's edge, 12.75mm;
  - M6 hole wall to the flange's side, 17.5mm;
  - M6 hole wall to the flange's rear, 11.5mm;
  - M6 hole wall to the plate's rear face, 11.9mm.
- `machining-parts/holes`: **holds**. Standard sizes: M4 clearance 4.5mm, M6 tap drill 5.0mm (M6 less its 1mm pitch), M6 clearance 6.6mm. The flange gives 12mm of thread, which is 2 diameters; the M6 x 30 screw engages 10.4mm, 1.7 diameters. The check "M6 x 30 ... 1.5 to 2 diameters" fails at `-o mounted.shelf.thickness=22mm`. The thread is named on `fixings` (hardware M6) and `vesa_pattern` (M4), and in the docstring.
- `machining-parts/heads`: **not applicable**. No head must sit flush. The M4 heads stand proud inside the pocket, 5.5mm from the cheeks and 2.5mm from their root fillets (a check). The M6 heads sit on the shelf's top over washers.
- `machining-parts/tolerances`: **holds**. There are no fits, so nothing is tighter than the shop default (about ±0.1mm). `[fits] press` and `close` are set to the machined values (-0.015mm, 0.01mm) and unused; clearance is 0mm.
- `machining-parts/edges`: **holds**. Every outside edge carries a 0.5mm chamfer in the model, by sketch corners, end-cap `edges_of`, cheek edges and hole mouths. The front mouths of the M4 holes (`mouth_front`) and the front face's edges are marked "by hand" in the setups text. The M6 entries are chamfered by `screw_entry`.
- `machining-parts/turned`: **not applicable**. The part is milled.
- `machining-parts/standard`: **holds**. VESA FDMI MIS-D 100 is named, with `VESA_PITCH` as a constant carrying its source. The four hole centres are measured below. `-o mounted.bracket.vesa_pitch=110mm` fails with `port-mismatch` ("4 holes 110 x 110mm; 4 holes 100 x 100mm"), so the model itself checks the pattern. `working-to-a-standard` is not listed by the build, so I did not answer its items separately.

**mounting-and-bracing**
- `mounting-and-bracing/load-stated`: **holds**. See `designing-an-object/loads`; every port states its load in its own axes.
- `mounting-and-bracing/arm-under-shelf`: **not applicable** as a shelf bracket. The flange is a hanger plate on the shelf's underside, not an arm carrying a shelf. Its loaded face has nothing standing on it, so there is no `port-obstructed` or `load-on-brace`.
- `mounting-and-bracing/brace-below`: **holds** by analogy. The stiffeners are the cheeks, below the flange, reaching 32mm of its 60mm depth. The check "the cheeks reach half the flange's depth or more" passes and fails at `-o mounted.bracket.cheek_d=28mm`.
- `mounting-and-bracing/arm-length`: **not applicable**. No shelf is carried on an arm.
- `mounting-and-bracing/wall-fixing`: **not applicable** as written. There is no wall; the fixings are 4 M6 screws in the flange, which satisfies the "two or more" part. There are no studs, so I cite the plywood clamp instead.
- `mounting-and-bracing/shelf-fixing`: **holds** in the inverse sense. The flange is fixed to the shelf by four M6 screws, so it cannot slide.
- `mounting-and-bracing/hanging`: **not applicable**. This is not a cabinet or rack, and the fixings are not screws through a thin back: they go through a 12mm aluminium flange and clamp the plywood.
- `mounting-and-bracing/print-orientation`: **not applicable**. CNC.

**reviewing-a-design**
- `reviewing-a-design/intake`: **holds**. I re-read the docstring against the user's words: a 24-inch monitor, 100 x 100mm VESA, 4kg, 18mm plywood, machined aluminium and "safe every day" are each in the model or named as assumed. The options are all open under the user's words. The M6 values come from ISO 273, ISO 4762 and ISO 7093-1 as named in the docstring. The M4 values come from `aicad catalog M4`.
- `reviewing-a-design/views`: **holds**. Rendered and looked at:
  - `out/mounted-iso.png`;
  - `out/mounted-front.png`;
  - `out/mounted.bracket-iso.png`;
  - `out/mounted.bracket-front.png`;
  - `out/mounted.bracket-from-x+y-z.png` (the underside);
  - `out/mounted-right-section-yz-45mm.png` (through the M6 fixings, shelf and flange);
  - `out/mounted-right-section-yz-50mm.png` (through the M4 holes and the monitor's threads);
  - `out/mounted-front-section-xz-22mm.png` (through the M6 holes and the pocket's R8 corners);
  - `out/mounted-front-section-xz-4mm.png`;
  - `out/mounted-top-section-xy-100mm.png` (the channel);
  - `out/mounted-top-section-xy-234mm.png` (the flange).
- `reviewing-a-design/sizes`: **holds**. See Measurements, including walls measured between features under `machining-parts/walls`, not from `min_wall()`.
- `reviewing-a-design/evidence`: **holds**. Each item above names its check, measure or render. Every fastener followed end to end:
  - M6: the washer and head sit flat on the shelf's top; the screw passes the 6.6mm shelf hole; it threads 10.4mm into the flange; its tip stops 1.6mm short of the flange's underside (the check "M6 x 30 ... tip short of the flange's underside"); nothing is below it, because the pocket is open air.
  - M4: the head sits flat on the plate's rear face; it passes the 4.5mm hole; it engages 8mm in the monitor (16 less the 8mm plate); `-o mounted.bracket.plate_t=12mm` fails, and 6mm fails.
  - Checks that compare params, such as stock and hole depth, are backed by the measures above.
- `reviewing-a-design/break-checks`: **holds**. Each check was broken with `-o`:
  - `mounted.shelf.thickness=22mm`: M6 engagement fails.
  - `mounted.bracket.plate_t=6mm`: M4 engagement and pocket corner fail.
  - `mounted.bracket.pocket_corner=6mm`: pocket corner fails.
  - `mounted.bracket.width=140mm`: stock fails.
  - `mounted.bracket.vesa_drop=200mm`: monitor gap and stock fail.
  - `mounted.shelf.depth=110mm`: both edge gaps fail.
  - `mounted.monitor.height=340mm`: monitor gap fails.
  - `mounted.bracket.plate_t=12mm`: M4 engagement and hole edge distance fail.
  - `mounted.bracket.cheek_d=28mm`: cheek reach fails.
  - `mounted.bracket.vesa_pitch=110mm`: `port-mismatch`.
  - Not broken: thread shear, hole depths and the plate-thickness rule. They keep far margins by design.
  - `-o mounted.bracket.cheek_d=25mm` gave `feature-failed: boolean cut failed` rather than a clean check failure.
- `reviewing-a-design/objections`: **holds**. The objections, each answered in the docstring's Review paragraph:
  - A recessed VESA area (a spacer and a longer screw) and a monitor whose hole centre is off the middle (`vesa_drop` is a param).
  - Fixed height and tilt (a monitor arm is another object).
  - Screws visible on the shelf's top (blind inserts do not clamp the veneers).
  - Corrosion and loosening (thread-locker, anodise).
  - The shelf's own strength is the user's.
  - Still due: a test hang, the monitor's manual (thread depth and screw length), and a torque check after a week.
  - The object's life: made (the setups), installed (drill the shelf through the flange as a template, drop the M6 screws in from above, then four M4 from behind), used, taken apart. The M6 reach is shown in the yz:45 section; the M4 reach by the measured 7.6mm and 5.5mm clearances and the open pocket.

## Measurements

Run from the project root, with `--root` given; every command is `aicad measure parts/vesa_bracket.py ...`.
- **VESA 100 x 100:** `bbox(mounted.bracket.vesa_holes[0..3])` gives centres (-50,4,15), (-50,4,115), (50,4,15), (50,4,115). The pitch is 100mm in x and z; the hole is 4.5mm across.
- **Monitor weight:** `mass(mounted.monitor)` = 3999.83g.
- **Shelf:** `bbox(mounted.shelf)` = 600 x 250 x 18mm (z 240 to 258), so the shelf is 18mm.
- **M6 screws:** the tapped holes measure 5mm (`mounted.bracket.screw_holes.wall.diameter`); the shelf's holes measure 6.6mm (`mounted.shelf.screw_holes.wall.diameter`). Centres are at x ±45, y 22 and 46: `bbox(mounted.bracket.screw_holes[0])` is at (-45,22) and `[3]` at (45,46).
- **Bracket size:** `bbox(mounted.bracket)` = 130 x 60 x 240mm; `mass(mounted.bracket)` = 1072.68g.
- **Monitor to shelf:** `distance(mounted.monitor.top, mounted.shelf.underside)` = 15mm.
- **Edge distances:** `distance(mounted.shelf.front_edge, mounted.bracket.monitor)` = 95.0mm; `distance(mounted.bracket.flange_rear, mounted.shelf.back_edge)` = 95.0mm.
- **Cheek:** `distance(mounted.bracket.cheek_a.left, mounted.bracket.cheek_a.right)` = 6mm.
- **Contacts:** `distance(mounted.bracket.shelf, mounted.shelf.underside)` = 0mm and `distance(mounted.bracket.monitor, mounted.monitor.back)` = 0mm, so both joints seat flat.
- **Machined material:** aluminium 6061, from `inspect`.

## Friction

- Wanted: to say which face a hole-pattern port's joint uses. Had to write: cut the VESA holes `.through(front)` instead of the back, after the monitor landed on the plate's rear. Fix: the README or `help frames` should say a pattern port takes the frame of the face the holes are cut through.
- Wanted: to fillet one edge. Had to write: filler Extrudes, because `Fillet` spread along the tangent chain (cheek face and flange underside through the R3 corner to the whole plate/cheek root), giving an R8 fillet over the full pocket floor. Fix: a note, or a `chain=False` option.
- Wanted: a concave fillet profile as one sketch path. Had to write: an overlapping polygon, because an arc leaving a line tangentially is refused as "folds back along segment 0", and a closing line across the arc as "meets segment 1". Fix: allow zero-angle cusps, or document the overlap trick.
- Wanted: `check()` to read the model (a hole's centre, the stock's envelope). Had to write: param checks plus `aicad measure` evidence; only `gap()`, `no_interference()` and `fits()` read the model. Fix: a measure function in `checks()`.
- Wanted: `.on(face, offset)` placement stable under fillets and holes. Had to write: `Datum.frame` and the front face's centre, because a face's centroid moves with a fillet or holes (the plate back's centre was 112.6mm, not 114mm). Fix: an anchor on the bounding-box centre.
- Wanted: to chamfer every outside edge. Had to write: corner chamfers in the sketch plus separate `edges_of` or `edges_between` ops, because `edges_of` on two neighbouring faces double-chamfers (an extra 22.5 degree facet), and a chamfer of the end cap failed after other chamfers. Fix: one `Chamfer` over several faces, or a guard against double chamfers.
- Wanted: `-o` to flip a plain attribute (`cheeks=False`). Had to write: a subclass in `options/` for each option. Fix: allow bool params, as the README and `compare --help` already say a structure is a subclass.
- Wanted: the catalog's M6 and wood screws. Had to write: a custom `Bolt(...)` for M6 and for a 5mm wood screw. Fix: add M6 and M8, and wood screws. `aicad catalog wood screw` also fails with an argparse "unrecognized arguments: screw" instead of a quoted-query hint.
- Wanted: `aicad measure` of a hole's centre. Had to write: `bbox(holes[i])`, because `.wall.center` was biased by 0.05 to 0.12mm (x=50.0468). Fix: say in the README that a hole's centre is read from `bbox(feature[i])`.
- Wanted: a quick `--strict`. Had to write: a 200s run in the background (a 120s tool timeout), and `--strict-rebuilds 60` to perturb the shelf and monitor params. Fix: list the unperturbed params next to the warning, or raise the default.
- Wanted: to know which way `turn=` goes for a 4-fold-symmetric pattern joint. Had to write: `turn=0*deg` and measure the monitor's bbox to confirm it was upright. Fix: the error could say which turn is upright, or say how turn maps.
- Wanted: guidance for an object that hangs from the underside of a shelf. Had to write: `load="down"` on the flange top, on the argument that the shelf presses it down under the screws' preload, and `load="up"` on the shelf's underside. `mounting-and-bracing` and the lints only describe an arm carrying a shelf, and `load="up"` on a hung face would warn `load-on-brace` (the load pulls the part off the face). Fix: a worked "hung from above" row in `mounting-and-bracing/decisions.md`.
- Wanted: `aicad review` to say something useful about 30 of its 38 items. Had to write: "no machine form", answered by hand. Fix: none needed; noting it only.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/vesa_bracket-2/project/out/mounted-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/vesa_bracket-2/project/out/mounted-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/vesa_bracket-2/project/out/mounted.bracket-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/vesa_bracket-2/project/out/mounted.bracket-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/vesa_bracket-2/project/out/mounted.bracket-from-x+y-z.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/vesa_bracket-2/project/out/mounted-right-section-yz-45mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/vesa_bracket-2/project/out/mounted-right-section-yz-50mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/vesa_bracket-2/project/out/mounted-front-section-xz-22mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/vesa_bracket-2/project/out/mounted-front-section-xz-4mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/vesa_bracket-2/project/out/mounted-top-section-xy-100mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/vesa_bracket-2/project/out/mounted-top-section-xy-234mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/vesa_bracket-2/project/out/compare/compare.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/vesa_bracket-2/project/out/compare/compare.md`