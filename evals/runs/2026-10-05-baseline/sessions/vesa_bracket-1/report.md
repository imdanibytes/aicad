# VESA bracket (session vesa_bracket-1): cnc, aluminium 6061

## Result

- **Builds:** yes. `aicad build parts/vesa_bracket.py` is ok, with no `deprecated` diagnostic. `aicad test` passes: "ok — 1 part passed".
- **Checks passing:** 18/18. They are:
  - Bracket, 13: min_wall(0.8mm); stock; VESA hole edge distances; brace corner radius; pocket depth; hole depth; ISO 273 hole sizes; brace meets the flange at half its length or more; brace below the flange; screw-row clearances (3); the `screws` pull check.
  - Assembly, 5: no_interference monitor/bracket and bracket/shelf; gap monitor back to plate face 0mm; gap monitor top to shelf underside 20 to 40mm; screws stay 4mm short of the shelf's top.
- **Warnings:** one, `load-on-brace` on `bracket.shelf` (load +z, "pulls the mating part off its face"). It is allowed narrowly with `self.allow("load-on-brace", on=self.shelf, reason=...)`. The flange hangs from the shelf by its screws in tension, by design, and the brace is below it. The lint reads that as a bracket hung upside down. Skill guidance for a part hung from an underside is silent, so this is a real misfire of the lint for this object.
- **Edit->build cycles:** 12.
  - Four were failures:
    - Chamfer `edges_of` the x end face: `feature-failed`, "BRepFilletAPI_MakeChamfer IsDone()=False". I found it by `--debug`, and dropped that chamfer.
    - Chamfer `edges_between(end, front)`: `no-effect`, "share no edge", because earlier chamfers had already moved the edge. I dropped it.
    - Chamfer `edges_of` the flange underside: "result is not a valid solid". I dropped it.
    - Pattern joint `bracket.fixings`/`monitor.vesa`: `ambiguous-joint`, which listed turn 0/90/180/270. I fixed it with `turn=0*deg`.
  - The rest were additions (rib fillet, chamfers, assembly, option file, moving checks into the bracket, docstring numbers from `compare`, edge wording corrected after `aicad query` showed the chamfers do take in the hole rims).
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts, mounting-and-bracing.
- **Matches the conventional design:** partially.
  - It has the conventional structure: a plate on the VESA M4 pattern, a flange under the shelf with 6 wood screws, and a brace on each side below the flange.
  - Gaps, the author's:
    - The flange underside, the brace outlines and the x-end inner edges are not chamfered.
    - It is one piece machined from 6061 bar 120 x 70, which wastes stock. I judged a plate bolted to an angle worse.
    - The 120N/240N screw grip is my assumed figure, not a rating.
  - Gap, the language's: aicad's chamfer failed on those edges (OCCT).
  - Gap, the guidance's: no skill covers hanging from an underside, and the 15mm top-screw rule has no meaning here.

## Design

Pieces:
- **Bracket** (`VesaBracket`), cnc, aluminium_6061. One piece.
  - It bolts to the monitor through 4 x M4 clearance holes (4.5mm), pattern port `fixings` (hardware M4).
  - It screws up into the shelf through 6 x 4.5mm holes for #8 x 20mm wood screws, port `shelf_fixings`.
  - Face ports: `monitor` is the plate's front face, load="down". `shelf` is the flange's top face, load="up".
- **Shelf** (`Shelf`), plywood, 18mm, process none. A context board, 400 x 300mm (assumed). Jointed to the flange top by `joint(bracket.shelf, shelf.underside, offset=(0,-40,0))`.
- **Monitor** (`Monitor`), project material `monitor` (density 0.4578g/cm3, so 4kg), process none. A 541 x 50 x 323mm block with an M4 100 x 100 pattern, jointed by pattern to `bracket.fixings` (`turn=0deg`).
- Bought in and named in the docstring's bill of materials: 4 x M4x20 cap screws and 6 x #8x20 wood screws.

Geometry, modelled as used (z up, +y toward the monitor):
- Plate 8mm, 120 x 250mm, front face at y=0. VESA centre 60mm above its foot, 190mm under the shelf.
- Flange 8mm thick, 60mm deep, behind the plate. Inside corner filleted 3mm, which a bull-nose cutter leaves.
- Two 6mm triangular braces below the flange, run 40mm, drop 40mm. Each meets the flange underside with a 14mm round.
- Edges broken 0.5mm on the front, rear, top, tip and bottom faces, which includes those faces' hole rims.

Options (both modelled; `aicad compare parts/vesa_bracket.py:VesaBracket options/forward_flange.py:ForwardFlange`, sheet in `out/compare/compare.md`):
1. **Flange behind the plate, with braces (chosen).** 819g, 6 screws, worst screw 120N at the design load.
2. **Flange in front, over the monitor's top, no braces.** 780g, 4 screws, worst screw 48N.
   - Option 2 is lighter and easier on its screws. It is not built by `aicad test`, because it lives in `options/`.
   - I chose option 1 because the flange and braces are hidden behind the monitor, the plate reaches the shelf whatever the monitor's height, and a brace below the arm is the mounting convention.
   - Its screws are still 2x under the assumed grip at 4x the weight.
- A third structure (a flat plate bolted to a separate angle) was not modelled. It puts the whole load through a bolted joint for no gain.

Departures from a skill's convention:
- **mounting-and-bracing/arm-under-shelf:** the flange hangs from the shelf rather than carrying it, so `load-on-brace` is allowed on that port with the reason above.
- **mounting-and-bracing/wall-fixing, 15mm rule:** not used. The VESA rows sit where the monitor's pattern puts them.
- **machining-parts/inside-corners:** the "a third of the cavity's depth" rule gave a 14mm round at the brace/flange corner. The cutter is 20mm, so 1.3 x 10 = 13 and 40/3 = 13.3.
- **machining-parts/edges:** the unchamfered edges listed above.
- **Stock and setups** (in the docstring):
  - Stock is 6061 flat bar 120 x 70mm, sawn 252mm and faced to 250mm.
  - Setup 1: front face on parallels, vice on the x faces, cutter from the back. It cuts the pocket, the braces and the 4 VESA holes.
  - Setup 2: the part stands on its bottom end and the 6 flange holes are drilled from the top.

## Check items

designing-an-object
- `designing-an-object/intake`: **holds**. The docstring's "Intake:" lists purpose, load, plain or fancy, and constraints, each marked given or assumed.
- `designing-an-object/options`: **holds**. Two structures are modelled, and `aicad compare` on both gave 819g against 780g and 120N against 48N worst screw pull.
- `designing-an-object/pieces`: **holds**. Bracket (cnc, aluminium_6061), Shelf (none, plywood) and Monitor (none, monitor), placed by an Assembly with joints. The screws are in the bill of materials and modelled as holes.
- `designing-an-object/loads`: **holds**. `inspect` shows `monitor` load -z (down) and `shelf` load +z (up). There is no load-unsupported or load-unstated warning. The VESA pattern takes none, and the loaded plate face is at the same interface.
- `designing-an-object/skills-answered`: **holds**. Every item of the four skills is answered in this section.
- `designing-an-object/checks-pass`: **holds**. 18/18 checks pass. The one warning is allowed on `bracket.shelf` with a reason.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The Departures list above, and the docstring.

fitting-parts
- `fitting-parts/from-mating-part`: **holds**. `Holes(clearance(M4), ...)` for the VESA holes. `Holes(clearance(WOOD_SCREW), ...)` for the shelf holes, with a custom `Bolt("#8 wood screw", d=4.2mm, clearances=...)`. `aicad measure ... "mounted.bracket.vesa_holes.wall.diameter"` = 4.5mm, and `shelf_holes.wall.diameter` = 4.5mm. The check "the holes are ISO 273 M4 (4.5mm)" passes.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector.
- `fitting-parts/reach`: **not applicable**. There is no Plug, and no opening-too-small warning.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no insert or self-tapping boss.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in. The monitor is screwed flat against the plate. `no_interference` and `gap(monitor.back, bracket.monitor)` = 0mm are in the assembly anyway.

machining-parts
- `machining-parts/stock`: **holds**. The docstring names 6061 flat bar 120 x 70, sawn 252mm. The check "stock: the part fits the 120 x 70 x 252mm bar" passes.
- `machining-parts/setups`: **holds**. Two setups, each with its clamped faces and datum, are in the docstring. The 14mm rounded brace/flange corner and the braces' sloped faces are visible from the back cutter, so nothing is undercut.
- `machining-parts/inside-corners`: **holds**. The check "a brace's corner at the flange: 1.3 times the cutter's radius and a third of its wall" passes: 14mm against 13mm and 13.3mm. The plate/flange floor corner is the bull-nose's 3mm.
- `machining-parts/pocket-depth`: **holds**. The checks "the pocket behind the plate is no deeper than 4 times its width between the braces" (62mm against 108mm) and "the holes are no deeper than 4 times their diameter" (8mm against 4.5mm) both pass.
- `machining-parts/walls`: **holds**. `min_wall(0.8*mm)` is in the bracket's checks and passes.
- `machining-parts/holes`: **holds**. They are standard ISO 273 4.5mm drills. There are no tapped holes in the bracket; the monitor's own M4 threads are named on the port (`hardware=M4`) and in the docstring.
- `machining-parts/heads`: **not applicable**. No head has to sit flush: the M4 heads stand 4mm proud behind the plate and the wood-screw heads under the flange, both in free space.
- `machining-parts/tolerances`: **holds**. Nothing is tighter than the shop's default. The project's `[fits]` are the machined values and nothing uses them. This is stated in the docstring.
- `machining-parts/edges`: **does not hold** in full. The front, rear, top, tip and bottom faces' edges, including the hole rims on them, are chamfered 0.5mm (`aicad query "faces(mounted.bracket, tag=*break_front*)"` shows 4 hole-rim cones). The flange underside, brace outlines and x-end inner edges are not chamfered. aicad's chamfer failed on them (see Friction), and the docstring says they are deburred by hand. There is no tapped entry to chamfer.
- `machining-parts/turned`: **not applicable**. The part is milled.
- `machining-parts/standard`: **holds**, with a caveat. The pattern is VESA MIS-D 100: 100 x 100mm (given) and M4 (assumed). I did not read the VESA document, which is not among the allowed sources, so the standard's other dimensions are not checked.

mounting-and-bracing
- `mounting-and-bracing/load-stated`: **holds**. `monitor` is load="down" on the plate's front face. `shelf` is load="up" on the flange's top face. No load-unsupported warning. The Assembly does not restate loads, because the bracket is placed as used (z up).
- `mounting-and-bracing/arm-under-shelf`: **does not hold** (departure). The flange hangs from the shelf rather than carrying it. Its top face is the loaded port and nothing stands on it, so there is no port-obstructed. `load-on-brace` fires and is allowed with the reason above.
- `mounting-and-bracing/brace-below`: **holds**. The braces are below the flange and meet it 40mm from the plate against 26mm (half of 52). The check "the brace meets the flange at half its length or more from the plate" passes. `aicad render ... --views left --part mounted.bracket` shows them.
- `mounting-and-bracing/arm-length`: **not applicable**. This is a hung part, not a shelf bracket, and the user gave no shelf depth. The flange reaches 60mm behind the plate's front face.
- `mounting-and-bracing/wall-fixing`: **holds**, adapted. There are 6 screws in the flange into the plywood (2 or more), named in the bill of materials. The 15mm-from-the-arm's-top rule does not apply, because the plate's fixings are the VESA holes, whose place the monitor decides. Anchors are not needed, because the shelf is plywood.
- `mounting-and-bracing/shelf-fixing`: **holds**. 6 holes go up through the flange, `shelf_holes`, for #8 x 20mm wood screws, with 12mm of thread in the shelf. The check "the wood screws stay 4mm or more short of the shelf's top" passes.
- `mounting-and-bracing/hanging`: **not applicable**. There is no wall-hung cabinet or rack.
- `mounting-and-bracing/print-orientation`: **not applicable**. The part is machined, not printed.

## Measurements

`P` = `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/vesa_bracket-1/project`; every command is `bin/aicad measure parts/vesa_bracket.py "<expr>" --root $P`.
- **VESA 100 x 100mm:**
  - `"mounted.bracket.vesa_holes[0].center"` = (-50, -4, 10)mm.
  - `[1]` = (-50, -4, 110).
  - `[2]` = (50, -4, 10).
  - `[3]` = (50, -4, 110).
  - Spacing is 100mm in x and 100mm in z.
  - `"mounted.bracket.vesa_holes.wall.diameter"` = 4.5mm.
- **Shelf 18mm:** `"bbox(mounted.shelf)"` size (400, 300, 18)mm, from z=250 to 268.
- **Weight about 4kg:** `"mass(mounted.monitor)"` = 3999.71g. `"mass(mounted.bracket)"` = 819.091g.
- **Monitor hangs under the shelf:** `"distance(mounted.monitor.top, mounted.shelf.underside)"` = 28.5mm. `"distance(mounted.monitor.back, mounted.bracket.monitor)"` = 0mm.
- **Bracket size:** `"bbox(mounted.bracket)"` size (120, 60, 250.066)mm. The 0.066mm over 250 is bounding-box noise from the fillets and chamfers, since the sketch is exactly 250.
- **Shelf screws:** `"mounted.bracket.shelf_holes[0].center"` = (-35, -50, 245.75); `[5]` = (35, -22, 245.75). 6 holes in 3 rows, 14mm apart. The farthest row is 10mm from the tip.
- **Safe, every day (the `screws` check):** the worst of 6 screws pulls 120N at 4 times the monitor's weight, against an assumed grip of 240N (20N per mm of thread in plywood, 12mm). That is 2x margin on top of the 4x factor. Both numbers are my assumptions, not a standard. aicad does not model screw ratings.

## Friction

- Wanted: to state that a part hangs from a shelf's underside by screws in tension. Had to write: `load="up"` on the flange's top face plus `allow("load-on-brace", ...)` with a reason. Fix: a section in mounting-and-bracing for objects hung from an underside, and either a `hangs=` declaration or a lint that does not read tension through fixings as a mistake.
- Wanted: to break every outside edge. Had to write: chamfers on five faces only. OCCT failed on the x-end-face edges ("IsDone()=False"), and on the flange underside edges ("not a valid solid"), and `edges_between` then found "share no edge" after earlier chamfers moved the edge. Fix: chamfers that survive neighbouring fillets, a documented order of operations, and an entry in the OCCT issues catalog.
- Wanted: `joint(hole pattern, hole pattern)` to infer the turn for two square 4-hole patterns. Had to write: `turn=0*deg` after an `ambiguous-joint` error. Fix: say in the README or frames help that symmetric patterns need `turn=`, or default to 0.
- Wanted: a screw-pull or bending check from the model's forces. Had to write: my own `worst_screw_pull()` (a rigid flange pivoting about its tip) and an assumed grip of 20N/mm. Fix: a wood-screw entry with a withdrawal rating in the catalog, and a prying helper or example for hung parts.
- Wanted: a wood-screw catalog entry. Had to write: a custom `Bolt(name="#8 wood screw", d=4.2mm, head_d=8mm, head_h=3mm, nut_af=7mm, nut_h=3mm, clearances=...)`, with dummy nut dimensions that a screw does not have. Fix: a `Screw` kind with no nut, or `nut_*` optional on `Bolt`.
- Wanted: to check the CNC rules in aicad, since the skill lists "no CNC lints yet". Had to write: hand `check()`s for corner radius, pocket depth and edge distance. The skill's "a third of the cavity's depth" is ambiguous for a pocket open on its sides, and I read it as the brace's wall height, 40mm. Fix: say how to measure a cavity's depth when it is open, and add the M10a lints.
- Wanted: renders of the bracket in the assembly's iso and front views. Had to write: extra `--part mounted.bracket` renders, because the monitor hides the bracket in the assembly's views. Fix: a `--hide PART` option.
- Wanted: to know whether `Chamfer(edges_of=face)` includes hole rims. Had to write: an `aicad query` of the chamfer's tagged faces to find out (it does). Fix: say so in the features reference.
- Wanted: the machining skill's worked pillow-block/setups example to cover a part with a pocket on one side and holes on another (my two setups). Had to write: my own setups paragraph. Fix: a second worked setups paragraph for an L-shaped part from bar.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/vesa_bracket-1/project/out/mounted-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/vesa_bracket-1/project/out/mounted-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/vesa_bracket-1/project/out/mounted.bracket-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/vesa_bracket-1/project/out/mounted.bracket-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/vesa_bracket-1/project/out/mounted.bracket-left.png` (the profile: plate, flange, brace)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/vesa_bracket-1/project/out/mounted-iso-section-yz-35mm.png` (through the shelf screw column: flange, shelf, plate, monitor)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/vesa_bracket-1/project/out/mounted.bracket-iso-section-xz-m4mm.png` (through the plate and the VESA holes)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/vesa_bracket-1/project/out/mounted.bracket-iso-section-xy-246mm.png` (through the flange and its six holes)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/vesa_bracket-1/project/out/mounted.bracket-iso-section-yz-57mm.png` (through a brace)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/vesa_bracket-1/project/out/compare/compare.png` (and `compare.md`: option 1 against option 2)

The `out/` files were rendered before the last docstring-only edit. No geometry changed after that.