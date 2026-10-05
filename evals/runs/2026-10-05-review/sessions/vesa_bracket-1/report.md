# VESA bracket (session vesa_bracket-1): CNC machined, aluminium 6061

Notation: `A` = `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-1/bin/aicad`, `P` = `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-1/project`. Every command below is `A <cmd> ... --root P`, run from P. Files: `P/parts/vesa_bracket.py` (the bracket, one Part), `P/parts/mounted.py` (context Assembly: the shelf, the bracket and the monitor), `P/options/bare_l.py` (option 2, kept out of parts/), `P/project.toml`, `P/.gitignore`.

## Result

- **Builds:** yes. `A build parts/vesa_bracket.py` gives "ok — 20 checks passed" with no error, warning or `deprecated` diagnostic. `A test P` gives "ok — 2 parts passed" (mounted.py 26 checks, vesa_bracket.py 20).
- **Checks passing:** 20/20 on the bracket, 26/26 on mounted.py. The bracket's checks are:
  - `min_wall(0.8mm)`;
  - the stock bar holds the part;
  - the cavity's corners against the cutter's radius and a third of the cavity's depth;
  - cavity and hole depth rules;
  - the holes are ISO 273 sizes (4.5mm and 5.5mm);
  - the holes lie clear of the clamped ribs;
  - the VESA pattern's edge distance and head room;
  - the monitor's top edge clears the shelf;
  - the screws' edge distance, plus 12mm of thread in the shelf with 5mm of plywood left above;
  - the rear screws' pull-out: 4kg monitor plus the bracket, 40mm centre-of-gravity offset, factor 2 for knocks, factor 4 against an assumed 250N rating;
  - the gusset is 45deg, meets the arm past half its length, and clears the lowest VESA head;
  - the edge break is 0.2 to 0.5mm;
  - the M4 screw's thread engagement.

  mounted.py adds gap() and no_interference() between the bracket, the shelf and the monitor.
- **Warnings:** none. `A review` flags one web under 2mm, as "needs-judgement", not a warning. It is 1.657mm at each gusset's tip, where the diagonal meets the floor's 4mm bull-nose round (at about (±56.4, 8.6, -60)). I named it in the docstring as a feathered point that carries no screw.
- **Edit->build cycles:** 16 on vesa_bracket.py, plus 3 on mounted.py. The failures were:
  1. invalid-sketch (polygon clockwise), twice. The message gave the cause, and I flipped the point order for one face.
  2. duplicate-name: the param `vesa` clashed with the port `vesa`. The message named the fix.
  3. unknown-role: my own BSD `sed` rename was incomplete. I rewrote the file.
  4. `A review` fail (machining-parts/walls): the screw holes at x=±40 left a 0.25mm web where the roof's 20mm corner round begins. I moved the screws to x=±30.
  5. feature-failed: chamfer d=0.5mm on the ribs' trimmed end faces (twice, in two placements). I reverted and left those edges to hand deburring.
  6. mounted.py: ambiguous-joint on the square VESA pattern. I added `turn=0*deg`.
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts, mounting-and-bracing.
- **Matches the conventional design:** partially.
  - It is the conventional form: a milled one-piece L with a shelf plate screwed up into the shelf, a hanging plate with a 100 x 100 four-hole M4 pattern, a gusset at each end, and an inside root radius.
  - Short of that, by the guidance: mounting-and-bracing and the catalog are silent on an object that hangs from a shelf. Details are under Friction (the load convention, VESA numbers, the wood screw).
  - Short of that, by the language: I could not chamfer every edge, because the chamfer of the trimmed end faces fails.
  - Short of that, by me: the fixings are wood screws in 12mm of plywood, where through-bolts with a backing plate would be stronger. I judged the margin large (about 9x on pull-out at the assumed rating) and marked the rating as assumed.
  - Also by me: I did not model the two-plate bolted bracket (option 3 in the docstring).

## Design

The pieces:
- **Bracket**, aluminium 6061, process cnc. It is one Part milled from a 130 x 70 x 240mm flat bar, 130 x 68 x 235mm finished, 915.6g. Parts: an 8mm hanging plate whose front face is the stock face and the datum, an 8mm shelf plate on top, two 8mm end ribs trimmed to 52 x 52mm 45deg gussets, and a cavity cut from the back (60mm deep, open at the foot, 20mm round roof corners, 4mm bull-nose floor round).
  - To the shelf: four 5 x 20mm wood screws up through 5.5mm holes (`fixings` port).
  - To the monitor: four M4 x 16mm screws through 4.5mm holes at 100 x 100mm (`vesa_pattern` port).
- **Shelf** (mounted.py only, plywood, process none): the user's 18mm board, 600 x 250mm, not made.
- **Monitor** (mounted.py only, process none): a 540 x 320 x 50mm block of 4kg, with VESA inserts, not made.

Options:
1. L with end gussets, one piece (chosen).
2. Bare L (`options/bare_l.py`). `A compare parts/vesa_bracket.py --option "bare options/bare_l.py"` gives:

   | | gusseted | bare L |
   |---|---|---|
   | size | 130 x 68 x 235mm | 130 x 68 x 235mm |
   | mass | 915.6g | 835.7g |
   | checks | 20/20 | 16/16 |
   | lints | none | none |

   The gussets cost 80g (9.6%). aicad has no stiffness analysis, so the choice rests on the mounting-and-bracing convention (a brace for any load beyond light decor), not on these numbers. Hand-estimated bending stresses are tiny either way.
3. Two plates bolted at the corner. Not modelled: the bolted corner carries a moment, and each plate would be one setup. It is cheaper to machine and weaker where the load bends.

Load path: monitor screws, hanging plate, root, shelf plate, rear screws in tension, plywood. The weight hangs from the screws and the monitor's centre of gravity pries the plate's front edge against the shelf. The `shelf` port (the top face) is `load="down"` for that prying contact. The `monitor` port (the front face) is `load="down"` along the face. The two hole-pattern ports take no `load=`.

Departures:
- mounting-and-bracing is written for brackets that carry a shelf. Arm-length and top-screw-within-15mm do not apply here.
- Two edges are not broken in the model (see machining-parts/edges).
- The 5mm wood screw is a custom `Bolt` with ISO M5 clearances, since the catalog has none.
- Everything marked "assumed" in the docstring (drop 170mm, 40mm centre-of-gravity offset, factor 2, the 250N rating, M4 x 16, bar stock) is the designer's.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's "Intake" lists purpose, load, VESA mount, shelf, hang position, finish, process and material, and fixings, each marked given or assumed (`P/parts/vesa_bracket.py`, lines 1-45).
- `designing-an-object/options`: **holds**. Three options are listed with the choice and why. The two plausible structures, gusseted and bare L, are both modelled and compared (numbers above, `P/out/compare/compare.png`). The two-plate option is not modelled, and the docstring says so.
- `designing-an-object/pieces`: **holds**. There is one Part, `VesaBracket`, with `process = "cnc"` and `material = "aluminium_6061"` declared on the class and in `project.toml`. `parts/mounted.py` is the Assembly placing the context Parts, each with process none and its material (plywood, `monitor`).
- `designing-an-object/loads`: **holds**.
  - `A inspect parts/vesa_bracket.py` shows: shelf -> block.top load -z (down); monitor -> block.front load -z (down); vesa_pattern and fixings are hole patterns with hardware.
  - In mounted.py the loads are also restated on forwarding ports `plate_top` and `plate_front`, and the shelf's `underside` is `load="up"`.
  - No load-unsupported, load-unstated, load-on-brace or port-obstructed warning appears in `A build parts/mounted.py`.
- `designing-an-object/skills-answered`: **holds**. Every item of the four skills is answered in this section.
- `designing-an-object/checks-pass`: **holds**. `A review` reports "checks-pass: the build is ok; 20 of 20 checks pass; no unallowed warning". There are no allow() calls.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The docstring ends with "Departures from a skill's convention, and why", repeated above. `A review` also asks to name every web under 2mm and every unfilleted root. The only web is the gussets' 1.657mm tip, which is a point and carries no load. The gusset roots are filleted: 20mm at the roof corners and 4mm at the floor.
- `fitting-parts/from-mating-part`: **holds**. The VESA holes are `clearance(M4)` = 4.5mm (`vesa_bracket.vesa_holes.wall.diameter`). The screw holes are `clearance(WOOD_SCREW)` = 5.5mm (`screw_holes.wall.diameter`), from a custom `Bolt`. The 3.5mm pilot holes in the shelf are drilled on site and named in the bill of materials. The check "the holes are ISO 273 clearances" confirms `[fits] clearance = 0mm`.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector or plug.
- `fitting-parts/reach`: **holds**. No opening-too-small in either build (the review item holds).
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no insert or boss. The monitor's VESA inserts are a context stand-in.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in. In mounted.py, `gap(bracket.shelf, shelf.underside, at_most=0.01mm)`, `gap(bracket.monitor, monitor.back)` and `gap(monitor.top, shelf.underside, 15..25mm)` pass, and no_interference passes for all three pairs.
- `machining-parts/stock`: **holds**. The docstring names a 130 x 70 x 240mm 6061 bar. The check "stock: a 130 x 70 x 240mm bar holds the part, the back skimmed 2mm" passes.
- `machining-parts/setups`: **holds**. There are two setups, set out in the docstring.
  - Setup 1: front face down as datum, gripped by the end faces, cutter from the back. It cuts the back skim, the cavity, the gusset diagonals in z-levels (the slope faces the cutter, so there is no undercut) and the four M4 holes.
  - Setup 2: bolted to an angle plate through the M4 holes. It faces the top and drills the four 5.5mm holes.
  - Check: "every hole lies inside the cavity's width, clear of the clamped ribs".
- `machining-parts/inside-corners`: **holds**. The roof corners are 20mm. The check "the cavity's corners: 1.3 times the cutter's radius and a third of its depth or more" is 20 >= 10.4 and >= 20. The floor is a 4mm round (`root_r`). Section: `P/out/vesa_bracket-right-section-yz.png`.
- `machining-parts/pocket-depth`: **holds**. The cavity is 60mm deep and 114mm wide (`bbox(vesa_bracket.cavity)` = 114 x 60 x 227mm). The holes are through 8mm. The check "no deeper than 4 times its width ... hole ... 4 times its diameter" passes.
- `machining-parts/walls`: **holds**. `min_wall(0.8mm)` passes. The thinnest walls are 8mm, apart from the gusset tips named above.
- `machining-parts/holes`: **holds**. Both hole sets are ISO 273 clearance holes, drilled, none tapped. The M4 thread (x 0.7) is in the monitor and is named on `vesa_pattern` (`hardware=M4`) and in the docstring.
- `machining-parts/heads`: **not applicable**. No head must sit flush. The heads sit inside the cavity against nothing, and the cavity is open at the foot for a driver.
- `machining-parts/tolerances`: **holds**. The docstring states that nothing is tighter than the default (about ±0.1mm) and that `[fits]` press and close are unused. The 4.5mm hole takes ±0.25mm of the pattern.
- `machining-parts/edges`: **does not hold** in full. Chamfers of 0.5mm are modelled on the top, front, foot and back faces (`break_top`, `break_front`, `break_foot`, `break_back`; `vesa_bracket.break_top.faces.area` = 266.9mm²). The ribs' outer-face edges and the gusset diagonals are not chamfered in the model, because the chamfer fails (feature-failed). They are hand-deburred and the docstring says so. No hole is tapped.
- `machining-parts/turned`: **not applicable**. It is a milled part.
- `machining-parts/standard`: **holds**, with a caveat. The VESA pattern is the user's 100 x 100mm, centres measured at ±50mm. M4 and the 16mm screw are assumed typical. aicad's catalog and skills hold no VESA table, so no other dimension of the standard could be checked.
- `mounting-and-bracing/load-stated`: **holds**. `shelf` is `load="down"` on the top face. `monitor` is `load="down"` on the front face. The hole patterns state none, as the skill says. mounted.py restates them on `plate_top` and `plate_front`. No load-unsupported or load-on-brace appears.
- `mounting-and-bracing/arm-under-shelf`: **holds**, adapted. The shelf plate's flat top is the loaded `shelf` port and nothing stands on it: no port-obstructed or load-on-brace in `A build parts/mounted.py`, and the section `P/out/mounted-right-section-yz.png` shows the plate against the shelf's underside.
- `mounting-and-bracing/brace-below`: **holds**. The gussets are under the shelf plate. The check "the gusset meets the shelf plate half its length or more from the hanging plate" passes: 52mm of a 60mm arm. Section: `P/out/vesa_bracket-right-section-yz-61mm.png`.
- `mounting-and-bracing/arm-length`: **not applicable**. The bracket hangs from the shelf and carries no shelf. The plate is 60mm behind the hanging plate under a 250mm shelf, sized to the monitor's pattern and overturning.
- `mounting-and-bracing/wall-fixing`: **holds**, adapted. There are four screws in the shelf plate (`screw_holes[0..3].center` = (±30, 20 or 56, -4.25)). The "top one within 15mm" rule is not applicable, since the plate is horizontal. It goes into 18mm plywood: 12mm of thread with 5mm or more of plywood left above (a check). The rear screws' pull-out margin is also checked.
- `mounting-and-bracing/shelf-fixing`: **holds**, adapted. The bracket is fixed to the shelf by screws up through the plate (the `fixings` port, 5 x 20mm wood screws in the bill of materials).
- `mounting-and-bracing/hanging`: **not applicable**. It is not a cabinet or rack, and no cleat is used.
- `mounting-and-bracing/print-orientation`: **not applicable**. The part is CNC machined, not printed. `A review` reports "no load-across-layers".

## Measurements

- 100 x 100mm VESA pattern, from `A measure parts/vesa_bracket.py "vesa_bracket.vesa_holes[i].center"` for i = 0..3. The results are (-50, 4.25, -220), (-50, 4.25, -120), (50, 4.25, -220) and (50, 4.25, -120)mm. So the pitch is 100mm in x and 100mm in z. The pattern's centre is 170mm under the shelf (`vesa_holes.wall.diameter` is read at (0, 4.25, -170)).
- M4 clearance: `vesa_bracket.vesa_holes.wall.diameter` = 4.5mm.
- Wood-screw clearance: `vesa_bracket.screw_holes.wall.diameter` = 5.5mm.
- 18mm shelf: `bbox(mounted.shelf)` = size 600 x 250 x 18mm.
- Monitor about 4kg: `mass(mounted.monitor)` = 4000.16g. The bracket is `mass(vesa_bracket)` = 915.6g.
- Monitor top 20mm under the shelf: `distance(mounted.monitor.top, mounted.shelf.underside)` = 20mm.
- Height 235mm: `distance(vesa_bracket.block.bottom, vesa_bracket.block.top)` = 235mm. `bbox(vesa_bracket)` reads 130 x 68 x 235.033mm because the foot chamfer inflates the bounding box by 0.033mm. The face itself is at z=-235 (`vesa_bracket.block.bottom.center`).
- Cavity: `bbox(vesa_bracket.cavity)` = 114 x 60 x 227mm.

## Friction

- Wanted: VESA MIS-D numbers (the hole pattern, M4, the usual screw engagement) from `aicad catalog` or `working-to-a-standard`. Had to write: the user's 100mm, an assumed M4 x 16, and typical 6-10mm engagement. Fix: a VESA entry in the catalog or the skill's numbers.md.
- Wanted: a wood screw in the catalog (the plywood fixing). Had to write: a custom `Bolt(name="5x20 wood screw", ...)` with ISO M5 clearances. Fix: wood screws #6 to #10 in the catalog.
- Wanted: mounting-and-bracing guidance for an object that hangs from a shelf (a load that pulls the part off its face). Had to write: `load="down"` on the shelf plate's top face, as the prying contact, with the weight on a hole-pattern port, which takes no load. Fix: a "hung from a ceiling or shelf" section, and a note that a top face loaded "up" fires load-on-brace.
- Wanted: to chamfer the edges of the trimmed rib end faces, and beside the other chamfers. Had to write: those edges left to hand deburring. `Chamfer` fails with only "chamfer d=0.5mm failed", both on the trimmed face and as a neighbour of other chamfers. Fix: a hint (which edge) or a chamfer of all outside edges at once.
- Wanted: to fillet only the floor-to-roof edge. Had to write: the fillet followed the tangent chain onto the floor and rib corners, and the trimmed gusset tip then left a 1.66mm web. Fix: `inspect` listing the edges a Fillet takes, or a way to limit it.
- Wanted: a polygon on the left end face with the same point list as the right. Had to write: the points reversed for one face, because the left face's u runs the other way. Fix: accept either winding, or have the error name which face and its u direction.
- Wanted: the pitch of a hole pattern as one number. Had to write: four `.center` measures, since `distance(holes[0], holes[1])` gives edge to edge (95.5mm). Fix: a centre distance, or document `.center` in the README.
- Wanted: the height of the chamfered part from `bbox`. Had to write: `distance(bottom, top)` as the evidence, because `bbox` reads 235.033mm after the foot chamfer. Fix: an exact bounding box.
- Wanted: to compare the gusset and bare options by stiffness. Had to write: mass and checks only. Fix: a simple load or deflection estimate, or say plainly in the skill that compare cannot judge strength.
- Wanted: CNC lints for corner radius, pocket depth and setups. Had to write: hand checks in `checks()`. Known gap (M10a).
- Wanted: to join two hole-pattern ports with a four-fold pattern. Had to write: `turn=0*deg` after `ambiguous-joint`. The message was clear.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-1/project/out/vesa_bracket-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-1/project/out/vesa_bracket-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-1/project/out/vesa_bracket-from+x+y-z.png` (from the back and below: the cavity, the gussets)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-1/project/out/vesa_bracket-right-section-yz.png` (the L at x=0: root, shelf plate, cavity)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-1/project/out/vesa_bracket-right-section-yz-61mm.png` (through a gusset)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-1/project/out/vesa_bracket-right-section-yz-30mm.png` (through the screw holes)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-1/project/out/vesa_bracket-iso-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-1/project/out/vesa_bracket-iso-section-yz-61mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-1/project/out/vesa_bracket-iso-section-yz-30mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-1/project/out/vesa_bracket-iso-section-xz-20mm.png` (through the front screw row)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-1/project/out/vesa_bracket-right-section-xz-20mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-1/project/out/vesa_bracket-iso-section-xz-4mm.png` (through the hanging plate's VESA holes)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-1/project/out/vesa_bracket-right-section-xz-4mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-1/project/out/mounted-iso-section-yz.png` (shelf, bracket and monitor)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-1/project/out/mounted-right-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/vesa_bracket-1/project/out/compare/compare.png` (gusseted against bare L; its table is `compare/compare.md`)