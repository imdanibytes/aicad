# VESA bracket (session vesa_bracket-2): CNC, 6061 aluminium

## Result

- **Builds:** yes. `aicad test` on the project passes, and the build has no diagnostics of any kind.
- **Checks passing:** 23/23.
  - Bracket, 17: `min_wall(0.8)`, the VESA pattern and hole edge distance, M4 screw length, wood-screw thread depth and withdrawal at 3x weight, bending at the corner, stiffness and reach of the cheeks, driver clearance, pocket corner, floor corner and depth, drilled-hole depth, and stock.
  - Assembly, 6: the monitor sits on the VESA face, the flange sits on the shelf, three `no_interference`, and the monitor's gap under the shelf.
- **Warnings:** none.
- **Edit->build cycles:** 10.
  - Fixes that took a build to find: `port-mismatch` (a custom hardware `Bolt` named differently on the two joined hole patterns, so I used `M4` on both ports); `ambiguous-joint` (a square pattern needs `turn=0*deg`); a TypeError from `Quantity ** int` in a check (floats fixed it).
  - Edge breaks cost five cycles (details under Friction): a face-by-face chamfer chain gave `feature-failed`, a cheek-edge chamfer gave `no-effect`, and chamfering the front hole mouths gave `bad-port` twice. I searched orderings on scratch copies, then settled on a chain that builds.
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts, mounting-and-bracing.
- **Matches the conventional design:** yes, with gaps.
  - It is the conventional under-shelf VESA bracket: a vertical 100x100 plate with 5mm holes, a flange with four wood-screw holes up into the shelf, and cheeks at the corner.
  - The gaps: two short edges and the front hole mouths are unbroken (the guidance was silent on how to chain chamfers); the VESA drop and the monitor's centre of mass are assumed because I found no public source for them; and I could not read the VESA standard itself, only Wikipedia's summary of it.

## Design

**Pieces**
- `Bracket`: CNC, aluminium_6061, one piece. It screws to the monitor with four M4 screws through four 5mm holes and washers, and to the shelf with four 5x20 wood screws up through the flange.
- `Monitor`: process none, material `monitor`. It is a 538.64x314.23x50.03mm block (Dell Pro 24 Plus P2425H without stand) with four tapped M4 holes. The density is set in `project.toml` so the block is the given 4kg.
- `Shelf`: process none, plywood, 600x300x18mm. It is the user's shelf, shown as context.
- Placement: `joint(bracket.vesa, monitor.vesa, turn=0deg)` joins the hole patterns face to face. `joint(bracket.shelf, shelf.underside)` seats the flange on the shelf.

**Shape**
- Plate: 117 wide (VESA 100 plus 2x8.5mm clearance) x 6 thick x 236.5 tall.
- Flange: 50 deep x 8 thick.
- Cheeks: 8mm thick, 40mm down the plate, with 15mm corner radii.
- Pocket floor corners: R6.
- Stock: 6061-T651 plate, 50mm thick, cut 127x250mm. The 50mm is the part's depth, so the VESA face and the flange rear are the stock's own faces.
- Setup 1: stand on end and drill the flange holes from the top.
- Setup 2: lie on the VESA face (the datum) and cut the 44mm pocket, then the VESA holes, outline and edges from the back.
- Both setups are written out in the docstring.

**Options**
1. A plain L, modelled in `options/plain_l.py`.
2. The L with two cheeks (chosen).
3. A flat plate on a hook or French cleat, which I did not model. It comes off with a knock, which is unsafe for something hanging every day.

`aicad compare parts/vesa_bracket.py --option "plain options/plain_l.py"` gives:

| | Bracket mass | Whole assembly | Checks | Lints |
|---|---|---|---|---|
| Cheeks (chosen) | 647g | 6591g | 23/23 | none |
| Plain L | 558g | 6502g | 21/21 | none |

I chose the cheeks. They add 89g (16%) and make the corner about 80 times stiffer (a `check()`). The plain L is already far under yield, so the cheeks add margin and stiffness, not strength the numbers need.

**Safety**
- The limit is the wood screws in the plywood, not the aluminium.
- The monitor's weight acts 50mm in front of the holes (its full depth, the worst case).
- The flange turns about its rear edge, so the front screws take 65N and the rear ones 33N at 4kg.
- Each screw holds about 1156N at 12mm of thread (APA E830 Table 3, an average ultimate load, scaled linearly from 12.7mm).
- That is about 17.7x the load at the monitor's actual weight. The check requires 15x, which is 3 (mounts are strength-tested at 3x) times 5 (APA's traditional safety factor).
- Bending at the plate's corner at 3x weight, ignoring the cheeks and fillet, is about 9 MPa against 276 MPa yield.

**Departures from a skill's convention**
- `mounting-and-bracing` is written for a shelf bracket with an arm. Here the flange hangs from the shelf and carries nothing on its top.
  - The flange top is the `shelf` port with `load="down"`, which is the clamping contact (the shelf presses down on the flange where it bears).
  - The screw pull is on the hole-pattern port, which takes no `load=`.
  - The VESA face is loaded `"down"` along the face (90 degrees to its normal, so `load-on-brace` does not fire).
  - The assembly forwards both loads on its own ports.
- `machining-parts` asks for a countersink where a head must sit flush. None must, and a cutter cannot reach the flange underside (the ceiling of the pocket), so I used pan-head wood screws.
- The VESA holes are 5mm, the standard's bracket-hole size, not ISO 273's 4.5mm.
- Wood screws are modelled as holes only, from a custom `Bolt(...)`, because the catalog has none.

## Check items

- `designing-an-object/intake`: **holds**. The part file's docstring records purpose, load, safety, shelf, monitor, process and plain-or-fancy, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists three options and the one chosen. Options 1 and 2 are both modelled, and the why cites the `aicad compare` numbers above (647g vs 558g, 23/23 vs 21/21).
- `designing-an-object/pieces`: **holds**. Bracket (cnc, aluminium_6061), Monitor (none, `monitor`) and Shelf (none, plywood), placed by an `Assembly` (`VesaShelfMount`). `aicad inspect` shows each process and material.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows:
  - `bracket.vesa_face` load -z, `bracket.shelf` load -z, `monitor.back` load +z, `shelf.underside` load +z;
  - the two hole-pattern ports (`vesa`, `fixings`) with no `load=`, and the load stated on the face ports at the same interface;
  - assembly ports `hung_from_shelf` and `monitor_hangs`;
  - no `load-unsupported` warning.
- `designing-an-object/skills-answered`: **holds**. Every item of the four skills is answered below.
- `designing-an-object/checks-pass`: **holds**. The build says "ok - 23 checks passed" with no warnings, and `aicad test` says "1 part passed".
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See Design, "Departures".
- `fitting-parts/from-mating-part`: **holds**. The VESA holes come from `clearance(VESA_M4)`, a custom `Bolt` with clearances of 5mm (the VESA bracket hole). The wood-screw holes come from `clearance(WOOD5)`, a custom `Bolt` at ISO 273 medium 5.5mm. The monitor's tap drill is `M4.d - 0.7mm`. `aicad measure ... bracket.vesa_holes.wall.diameter` gives 5mm and `bracket.wood_holes.wall.diameter` gives 5.5mm.
- `fitting-parts/plug-envelope`: **not applicable**. There are no connectors or openings.
- `fitting-parts/reach`: **holds**. There is no `opening-too-small` warning, and the build has no plugs.
- `fitting-parts/bearing-seat`: **not applicable**. There are no bearings.
- `fitting-parts/insert-boss`: **not applicable**. There are no heat-set inserts or bosses.
- `fitting-parts/press-stated`: **not applicable**. There are no press fits.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in. `gap(bracket.vesa_face, monitor.back, at_most=0.01)` and `gap(bracket.shelf, shelf.underside, at_most=0.01)` pass, and `no_interference` covers all three pairs.
- `machining-parts/stock`: **holds**. The docstring names the stock: 6061-T651 plate, 50mm thick, cut 127x250mm. The `check` "the part is cut from a 50mm plate block 127 x 250mm, 5mm of margin a side" passes (117+10 <= 127; 236.5 <= 250).
- `machining-parts/setups`: **holds**. Two setups are written out, each with its clamped faces and the datum (the front face, y=0).
  - Setup 1: stand on end and drill the four flange holes from the top.
  - Setup 2: lie on the VESA face and cut the pocket, VESA holes and outline from the back.
  - Nothing is cut under an overhang, and no hole goes through a clamped face.
  - `render ... bracket-bottom.png` shows the pocket open to the back.
- `machining-parts/inside-corners`: **holds**. The pocket's vertical inside corners are R15 against a 12mm cutter (radius 6) and a 44mm depth. The `check` requires >= 7.8mm and >= 14.67mm, and passes. The floor corners are R6, the ball end's radius, with a `check`.
- `machining-parts/pocket-depth`: **holds**. The pocket is 44mm deep against a 101mm narrowest width. The drilled holes are 10mm deep (against 5.5mm diameter) and 6mm deep (against 5mm). Checks "the pocket is 4 times its narrowest width deep or less" and "every drilled hole is 4 diameters deep or less" pass.
- `machining-parts/walls`: **holds**. `min_wall(0.8mm)` passes. The thinnest wall is the 6mm plate.
- `machining-parts/holes`: **holds**, with one departure. The 5.5mm holes are ISO 273 and the VESA holes are the standard's own 5mm. The bracket has no tapped holes. The monitor's tapped holes are modelled at the 3.3mm tap drill (M4 x 0.7, ISO 261) and the thread is named on the port as `hardware=M4`.
- `machining-parts/heads`: **not applicable**. No head must sit flush. The M4 caps sit on 0.8mm washers on the plate's back, and the wood-screw heads sit on the flange underside.
- `machining-parts/tolerances`: **holds**. Everything is at the default of about +-0.1mm. The docstring says why: the VESA hole is 5mm to absorb the standard's +-0.25mm. `[fits]` is set to a machined project's (clearance 0mm) and no `fit()` is used.
- `machining-parts/edges`: **does not hold fully**.
  - Broken 0.5mm: the VESA face's four edges, the flange top and rear, the plate's sides and bottom end, the back-side mouths of the VESA holes, and the wood-hole mouths on the top.
  - Not broken: the VESA holes' mouths on the monitor face, and the two short edges where the cheeks' bottom faces meet the sides. aicad refused those chamfers (see Friction), so the docstring leaves them to a general "break all sharp edges" note.
  - The model is `edge_front`, `edge_top`, `edge_back` and the `edge_*_end` / `edge_*_back` features.
- `machining-parts/turned`: **not applicable**. The part is milled.
- `machining-parts/standard`: **holds**. VESA FDMI MIS-D 100 is named, with named constants, each sourced: `VESA_PITCH` 100mm, `VESA_EDGE` 8.5mm, `VESA_SCREW_MIN` 7.4mm, `VESA_DEPTH_MAX` 10mm, and the 5mm hole in `VESA_M4`. The `check` "the VESA pattern is MIS-D 100..." passes.
- `mounting-and-bracing/load-stated`: **holds**. See `designing-an-object/loads`. The assembly restates the loads on `hung_from_shelf` and `monitor_hangs`. There is no `load-on-brace` warning.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. It is a shelf-bracket rule. This flange hangs from the shelf and carries nothing on its top. In the same spirit, nothing stands on the loaded faces: there is no `port-obstructed` and no `load-on-brace`.
- `mounting-and-bracing/brace-below`: **holds**, as the cheeks.
  - The cheeks sit below the flange and meet it along 44mm of its 50mm depth.
  - The `check` "the cheeks are below the flange and meet it along more than half its depth" passes, and the stiffness check "10 times the plate's alone or more" passes.
  - Evidence: `render ... bracket-bottom.png`.
- `mounting-and-bracing/arm-length`: **not applicable**. The flange is not a shelf arm. Its depth is set by the screw rows, the driver clearance and the stock (50mm).
- `mounting-and-bracing/wall-fixing`: **not applicable**. The part is shelf-mounted, not wall-mounted. In the same spirit, there are four fixings (at least two) into 18mm plywood, named in the bill of materials.
- `mounting-and-bracing/shelf-fixing`: **holds**. Four 5.5mm holes pass up through the flange. The `fixings` port has `hardware=WOOD5`. The `check` "the wood screws take 10mm or more of thread and leave 3mm or more of the 18mm shelf unpierced" passes (12mm of thread, 6mm of plywood left). `render ... vesa_shelf_mount-right-section-yz-30mm.png` shows the holes through the flange.
- `mounting-and-bracing/hanging`: **not applicable**. It is not a cabinet or rack. I rejected a French cleat on purpose, since a hanging monitor must not lift off with a knock.
- `mounting-and-bracing/print-orientation`: **not applicable**. The part is CNC, not printed.

## Measurements

- **24-inch monitor mounted** (`monitor.body` is the 538.64x314.23x50.03mm block): `aicad measure parts/vesa_bracket.py "bbox(vesa_shelf_mount.monitor)"` gives size (538.64, 50.03, 314.23)mm.
- **VESA 100 x 100, bracket:** `"bbox(vesa_shelf_mount.bracket.vesa_holes)"` gives 105 x 105mm, minus the 5mm hole, so a 100mm pitch. The centre is at x=0, z=58.5.
- **VESA 100 x 100, monitor:** `"bbox(vesa_shelf_mount.monitor.holes)"` gives 103.3 x 103.3mm, minus the 3.3mm tap drill, so a 100mm pitch, centred at x=0, z=58.5. The two patterns coincide.
- **VESA hole diameter:** `"vesa_shelf_mount.bracket.vesa_holes.wall.diameter"` = 5mm.
- **Monitor weight about 4kg:** `"mass(vesa_shelf_mount.monitor)"` = 4000.08g.
- **18mm plywood shelf:** `"bbox(vesa_shelf_mount.shelf)"` gives size (600, 300, 18)mm.
- **Monitor sits on the plate:** `"distance(vesa_shelf_mount.bracket.vesa_face, vesa_shelf_mount.monitor.back)"` = 0mm.
- **Flange sits on the shelf:** `"distance(vesa_shelf_mount.bracket.shelf, vesa_shelf_mount.shelf.underside)"` = 0mm.
- **Monitor top under the shelf (assumed 20mm):** `"distance(vesa_shelf_mount.shelf.underside, vesa_shelf_mount.monitor.top)"` = 20.885mm.
- **Bracket envelope:** `"bbox(vesa_shelf_mount.bracket)"` gives size 117 x 50 x 236.533mm (z reads 0.033mm above the 236.5mm designed height).
- **Bracket mass:** 646.8g (plain option 557.9g).
- **Flange screw holes:** `"vesa_shelf_mount.bracket.wood_holes.wall.diameter"` = 5.5mm.

## Friction

- Wanted: break every outside edge 0.5mm. Had to write: front, top and back with `edges_of=<face>`, plus `edges_between` pairs for the sides, bottom end and floor, leaving two short edges and the front hole mouths unbroken.
  - Failures: chaining `edges_of` over left/right/bottom after front/top/back gave `feature-failed`. A cheek-bottom pair gave `no-effect ... share no edge` once other chamfers were applied. Chamfering the front hole mouths made the VESA hole-pattern port `bad-port` ("do not pass through block.front").
  - I tried 25 random face orderings on scratch copies and none worked.
  - Fix: let `edges_of` take a list or "all outside edges", make chamfers robust in sequence, and keep a hole-pattern port valid after its face is chamfered.
- Wanted: read one hole's centre or the pitch of a `Holes` pattern. Had to write: `bbox(holes)` minus the diameter, since `holes.wall[0]` is `unknown-path`. Fix: index individual holes in a pattern.
- Wanted: a wood screw, a vesa-hole size and a tension capacity in the catalog. Had to write: custom `Bolt(..., clearances=...)` for the 5mm VESA hole and the 5mm wood screw, and my own withdrawal formula in a `check()`. Fix: wood screws in the catalog, with maker head sizes.
- Wanted: the `fitting-parts` Check items to match a bolt-only build. Had to write: "not applicable" for plug-envelope, reach, bearing-seat, insert-boss, press-stated and sliding-fit. Fix: list those items only when the build has a plug, bearing or insert (they are triggered by "hardware bolt" here).
- Wanted: a sketch's `u` direction predictable on `block.back`. It is -x, so the key `cheek_l` is the +x cheek, which broke an edge-chamfer reference. Fix: say so in `aicad help frames`'s sketch notes, or name the keys by world side.
- Wanted: a way to see which machine setup reaches a face. Had to write: the setups paragraph by hand. I found only by reasoning that a countersink under the flange cannot be cut, since the flange underside is the ceiling of a 44mm pocket. Fix: a `machining-parts` note on feature reach in a pocket's ceiling and tool length, and a lint.
- Wanted from the web:
  - The VESA FDMI standard itself (paywalled). I used Wikipedia's summary (100x100, M4, 5mm bracket hole, 8.5mm clearance, 7.4mm screw length, 10mm clearance depth). I did not find the exact clearance-area height or how much of the display's back must be flat.
  - A monitor's centre-of-mass offset (I took the full 50mm depth).
  - Where a 24-inch monitor's VESA pattern sits relative to its top edge (I assumed centred).
  - A dimensioned drawing of an under-shelf VESA bracket (only product pages: VIVO's, rated 44lb and strength-tested at 3x).
  - A pan-head 5mm wood-screw head size (9.5mm assumed).
  - A pilot-drill size for plywood (3.5mm assumed).
  - APA gives average ultimate values, not design values; the factor of 5 is its "traditional" one.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/vesa_bracket-2/project/out/vesa_shelf_mount-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/vesa_bracket-2/project/out/vesa_shelf_mount-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/vesa_bracket-2/project/out/vesa_shelf_mount-right-section-yz-50mm.png` (through the VESA holes and the monitor's tapped holes)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/vesa_bracket-2/project/out/vesa_shelf_mount-right-section-yz-30mm.png` (through the wood-screw holes and the shelf joint)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/vesa_bracket-2/project/out/bracket-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/vesa_bracket-2/project/out/bracket-back.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/vesa_bracket-2/project/out/bracket-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/vesa_bracket-2/project/out/bracket-front-section-xz-m22mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/vesa_bracket-2/project/out/bracket-bottom-section-xz-7mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/vesa_bracket-2/project/out/compare/compare.png`

Project files are in `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/vesa_bracket-2/project`: `parts/vesa_bracket.py`, `options/plain_l.py`, `project.toml` and `.gitignore`.