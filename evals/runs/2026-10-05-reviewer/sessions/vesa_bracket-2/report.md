# VESA bracket (session vesa_bracket-2): CNC, aluminium 6061

Paths below: `A` = `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-2/bin/aicad`, `R` = `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-2/project`. Every command ends with `--root R`.

## Result

- **Builds:** yes. `A build parts/vesa_bracket.py --root R` gives "ok — 34 checks passed". `A test R` gives "ok — 1 part passed". No `deprecated` diagnostic.
- **Checks passing:** 34/34. They are:
  - the bracket assembly: 6 `no_interference` checks, 2 gap checks, 3 on the wood screws, 2 on the M5 bolts, and one each on the M4 screws, the monitor clearance and the corner stress;
  - the angle: 10 checks (`min_wall`, stock, thread length, hole depth, edge distances, head clearances, edge break, chamfered mouths);
  - the plate: 8 checks (`min_wall`, stock and thickness, the VESA pattern, hole depth, edge distances, edge break, chamfered mouths).
- **Warnings:** one. `load-on-brace` on `angle.shelf` is allowed narrowly, `self.allow("load-on-brace", on=self.shelf, reason=...)`, in `Angle.build`. The bracket hangs from its wood screws by design. The flange's load is "up", out of its top face, and the lint reads that as a pull off the face with a brace above it. There is no brace and nothing to turn over, so I called it a genuine misfire.
- **Edit->build cycles:** about 14 (6 failures). The failures, and how I found each fix:
  - port `leg` clashed with param `leg`: `duplicate-name`; renamed the param.
  - param `vesa` clashed with port `vesa`: `bad-joint`; renamed the param.
  - `ambiguous-joint` on the symmetric hole patterns: added `turn=0*deg`.
  - `bad-port` when `face=` named a face I then chamfered: removed `face=`. I bisected it with throwaway copies, now deleted.
  - Length times length in a check: "aicad has no area quantities"; converted to plain numbers with `/ mm`.
  - My own slip: I put `checks()` in the middle of `build()`, giving `unknown-role`; moved it.
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts, mounting-and-bracing, reviewing-a-design. I also read working-to-a-standard by name.
- **Matches the conventional design:** partially.
  - Built: a 6061 angle screwed up into the shelf, plus a 6mm plate on the 100x100 VESA holes, bolted to the angle's leg. The angle's flange reaches over the monitor so its screws sit around the monitor's weight.
  - Not built: the adjustable, tilting arm a commercial under-shelf mount has. The user did not ask for one.
  - Why partially, by cause:
    - Guidance: mounting-and-bracing covers shelf brackets and wall hooks, not hanging from a shelf's underside. It also says nothing about when a hung-from-fixings load is legitimate, which is why the lint needed the allow.
    - Guidance: there is no VESA entry in the catalog or the standards table.
    - Guidance: there is no wood screw in the catalog.
    - Author: the wood screws take the shelf's load in withdrawal. Through-bolts with a washer on top would be stronger and are offered, not built.

## Design

Pieces:
- **angle** (cnc, 6061, project default): an 80 x 80 x 8mm extruded angle sawn to 130mm. Four 5.5mm holes through the flange take 5x20 wood screws up into the shelf. Four M5 tap-drill holes (4.2mm) through the leg are tapped M5. Edges broken 0.5mm. It joins the shelf by `joint(shelf.underside, angle.shelf)` and the plate by the pattern joint `joint(angle.leg_fixings, plate.bolts)`.
- **plate** (cnc, 6061, project default): 6mm x 130 x 286, 6mm corner radii. Four 4.5mm VESA holes on 100x100; four 5.5mm M5 holes. It carries the monitor by `joint(plate.monitor, monitor.vesa)`.
- **monitor** (context, process none, own material "monitor" set in project.toml): a 540 x 40 x 320mm block of 4kg, its 100x100 M4 holes tapped 10mm.
- **shelf** (context, plywood): 700 x 250 x 18mm, with 3.5mm x 14mm pilot holes.
- Bought-in, with holes modelled: 4 x M4x14, 4 x M5x16, 4 x 5x20 pan-head wood screws.

Layout and load path:
- The monitor hangs 70mm below the shelf. The plate drops 286mm because the VESA centre is near the monitor's middle.
- The load runs monitor -> M4 screws -> plate -> M5 bolts -> leg -> 4mm inside fillet -> flange -> wood screws in tension -> shelf.
- The flange reaches 72mm forward over the monitor, so its screws (15 and 50mm in front of the leg) straddle the monitor's weight. The arm is 6.5mm, so the pull is nearly even.

Options (both modelled, in `options/`):
- A, chosen: angle plus plate.
- B: one L milled from a solid block, `options/one_piece.py`.
- Compare command: `A compare options/two_piece.py options/one_piece.py --root R`.
- Compare result:

  | | A, two pieces | B, one piece |
  |---|---|---|
  | mass | 1022.8g | 1042.35g |
  | size | 130 x 80 x 300mm | 130 x 80 x 300mm |
  | parts | 2 | 1 |

- B's block is 130 x 80 x 300mm (8.4kg) for a 386cm3 part. My own buy-to-fly check, "at most 4 times the part's volume", fails for B.
- B also needs 292mm of 8mm wall cut with a long cutter, and a side cutter under the leg for the flange's underside.
- Cost of A: one more part and four bolts.
- Because `compare` counts the shelf and monitor in the main file's mass (6912g), I wrote `options/two_piece.py` (bracket only) so the compare is like for like.
- The `load-unsupported` lint it shows for `two_piece` is because the shelf is left out of that file.

Departures from a skill's convention:
- mounting-and-bracing is for a shelf bracket or wall hook. This has no arm for a shelf and no brace, hence the one allowed warning above.
- The wood screws are loaded in withdrawal, not through-bolted. The 300N pull-out, the 5x20 head sizes and the pilot sizes are assumed; check them against the screw maker's table.
- The angle is stock, so nothing in its section is milled. Its inside corner is the extrusion's 4mm fillet, not a cut.
- The setups are in the docstring: plate 2, angle 2, plus hand deburring of the flange's underside mouths.

## Check items

**designing-an-object**
- `designing-an-object/intake`: **holds**. The docstring of `parts/vesa_bracket.py` has an Intake list with every line marked given or assumed, plus a bill of materials.
- `designing-an-object/options`: **holds**. Option A against option B, with the compare's numbers cited (command and result under Design).
- `designing-an-object/pieces`: **holds**. Angle, plate, monitor and shelf are each one Part. `A inspect parts/vesa_bracket.py --root R` shows process and material for each: cnc and 6061 (project default) for angle and plate, none for monitor and shelf (own). The assembly places them with `joint`/`.at`.
- `designing-an-object/loads`: **holds**. `A inspect` ports:
  - `angle.shelf` load +z (up);
  - `angle.leg_face` load -z (down);
  - `plate.front` load -z (down);
  - `plate.back` load +z (up);
  - `monitor.back` load +z (up).
  - The hole patterns carry no load. There is no `load-unsupported` and no `load-unstated` warning.
- `designing-an-object/skills-answered`: **holds**. This section answers all 5 listed skills' items.
- `designing-an-object/checks-pass`: **holds**. The build is ok with 34/34 checks and one warning, allowed narrowly with a reason.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See the Design section (departures) and the objections under `reviewing-a-design/objections`.

**fitting-parts**
- `fitting-parts/from-mating-part`: **holds**. Every hole is sized from its screw:
  - `clearance(VESA_SCREW)` (M4) = 4.5mm and `clearance(M5)` = 5.5mm;
  - `clearance(WOOD_5x20)` = 5.5mm;
  - the M5 tap drill is `M5.d - pitch` = 4.2mm, measured by `A measure parts/vesa_bracket.py "vesa_bracket.angle.leg_holes[0].diameter" --root R` (4.2mm);
  - the monitor's tapped hole is `VESA_SCREW.d - 0.7mm`;
  - the pilot hole is `0.7 * WOOD_5x20.d` = 3.5mm.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector or plug.
- `fitting-parts/reach`: **not applicable**. There is no plug; the build has no `opening-too-small` warning.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no insert or boss.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in; the plate is bolted. The monitor-to-shelf clearance is measured at 70mm and held by `gap(monitor.top, shelf.underside, at_least=50mm)`.

**machining-parts**
- `machining-parts/stock`: **holds**.
  - Angle: the docstring names the 80x80x8mm 6061 extruded angle; the check "stock: 80 x 80 x 8mm 6061 extruded angle ... flange, leg and thickness are the stock's" fails with `-o vesa_bracket.angle.flange=70mm`.
  - Plate: the docstring names the 6mm plate cut 140 x 300; the check "stock: 6mm plate cut 140 x 300, 5mm a side clamping margin" fails with `-o vesa_bracket.plate.height=300mm`.
- `machining-parts/setups`: **holds**. The docstring names the setups for each part, with the faces clamped, the datum, the features cut and why none is cut through a clamped face. The plate has 2 setups. The angle has 2 setups plus hand deburring of the flange's underside mouths. No undercut.
- `machining-parts/inside-corners`: **not applicable**. No pocket, slot or step is milled. The plate's corners are outside radii of 6mm. The angle's 4mm inside fillet is the extrusion's, not cut. This needs no cutter-radius check.
- `machining-parts/pocket-depth`: **holds**. There is no pocket. Check "every drilled hole at most 4 times its diameter deep" (angle) and "every hole at most 4 times its diameter deep" (plate). The deepest hole is 8mm, under 2 diameters.
- `machining-parts/walls`: **holds**. `min_wall(0.8mm)` is in the angle's and the plate's `checks()` (`min_wall` passes). Walls between features are listed under `reviewing-a-design/sizes`.
- `machining-parts/holes`: **holds**.
  - ISO 273 clearance holes: 4.5mm and 5.5mm.
  - Tap drill 4.2mm (5mm less 0.8mm pitch).
  - Thread 8mm = 1.6D (check "M5 tapped through the leg: 1.5 to 2 times the diameter of thread").
  - The thread is named on `port leg_fixings hardware=M5` and in the docstring.
- `machining-parts/heads`: **not applicable**. No head must sit flush; the heads stand proud in free space (docstring). The check "each hole's chamfered mouth stays inside its head's seat" (angle and plate) holds, so each head sits on a flat ring.
- `machining-parts/tolerances`: **holds**. Everything is at the default ±0.1mm. There is no fit, bearing or dowel. The clearance holes absorb the VESA pattern's error. `[fits] press` and `close` are set to the machined values and unused.
- `machining-parts/edges`: **holds**.
  - Plate: 0.5mm chamfers `rim_front`, `rim_back` and the hole-mouth chamfers.
  - Angle: five long edges (`break_a` to `break_e`), the ends (`break_ends`, `break_ends2`), `tap_entry`, `mouth_top` and `mouth_under`.
  - `A measure parts/vesa_bracket.py "vesa_bracket.angle.tap_entry.faces.count" --root R` gives 4 faces.
  - Checks "the edge breaks are 0.2 to 0.5mm" in both parts.
- `machining-parts/turned`: **not applicable**. Both parts are milled or sawn; nothing is round.
- `machining-parts/standard`: **holds**. VESA MIS-D 100 is named in the docstring, with constants `VESA_PITCH = 100mm` and `VESA_SCREW = M4` and their source marked typical. The check "VESA MIS-D 100: four M4 holes on a 100 x 100mm square" passes; the hole centres are measured below. The VESA document itself was not read.

**mounting-and-bracing**
- `mounting-and-bracing/load-stated`: **holds**. All five carrying or carried faces state `load=` (list under `designing-an-object/loads`). The one `load-on-brace` is allowed narrowly, as explained. The angle is mounted as modelled, z up, so no forwarding port is needed.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. No arm carries a shelf: the flange is screwed to the shelf's underside. Nothing stands on its top face and there is no `port-obstructed`.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no brace. The corner is a 4mm fillet, and its bending stress is checked: 3.2MPa against a 48MPa limit (1/5 of yield).
- `mounting-and-bracing/arm-length`: **not applicable**. This is not a shelf bracket. The flange is 80mm on a 250mm shelf.
- `mounting-and-bracing/wall-fixing`: **not applicable**. There is no wall fixing. The nearest equivalent is four fixings in the flange, 45mm left and right of centre.
- `mounting-and-bracing/shelf-fixing`: **holds**. Four 5.5mm holes through the flange, `angle.shelf_holes`, with 5x20 wood screws into the shelf's pilots. The check "the wood screws bite 10mm or more into the plywood and leave 3mm or more of it" passes.
- `mounting-and-bracing/hanging`: **not applicable**. This is not a cabinet or rack on a wall.
- `mounting-and-bracing/print-orientation`: **not applicable**. It is CNC aluminium, not printed.

**reviewing-a-design**
- `reviewing-a-design/intake`: **holds**. Every user fact is in the model:
  - the 24-inch monitor hung under the shelf;
  - VESA 100 x 100;
  - 4kg;
  - 18mm plywood;
  - machined aluminium;
  - safe daily use, covered by the screw, bolt and corner checks.
  - Assumed and marked: M4 thread, the monitor block, 70mm below the shelf, the 3x dynamic factor, the 300N pull-out.
  - The compared alternative (one L) is one the words leave open.
  - Bought-part facts name the catalog (`A catalog M4` and `A catalog M5`: M4 d=4 head 7x4; M5 d=5 head 8.5x5). The wood screw is a custom `Bolt` with typical sizes. VESA is not in the catalog (friction).
- `reviewing-a-design/views`: **holds**. All rendered and looked at, under `out/`:
  - `vesa_bracket-iso.png`: whole assembly.
  - `vesa_bracket-front.png`: front, plate hidden behind the monitor.
  - `vesa_bracket-left.png`: side view; the L reads right, leg at the wall side, flange forward over the monitor.
  - `vesa_bracket-back.png`: back.
  - `vesa_bracket-iso-section-yz-45mm.png`: through the wood screws, the flange and the shelf.
  - `vesa_bracket-iso-section-yz-40mm.png`: through the M5 bolts.
  - `vesa_bracket-iso-section-yz-50mm.png`: through the VESA holes.
  - `vesa_bracket.angle-left-section-yz-45mm.png`: zoom on the angle through a wood-screw hole.
  - `vesa_bracket.angle-left-section-yz-40mm.png`: zoom on the angle through an M5 tapped hole.
  - `vesa_bracket.angle-iso.png`, `vesa_bracket.plate-iso.png`, `vesa_bracket.plate-front-section-yz-50mm.png`: the parts alone.
- `reviewing-a-design/sizes`: **holds**. The user's sizes are in Measurements. Walls between features, each measured with `A measure parts/vesa_bracket.py "distance(...)" --root R`:
  - VESA hole to plate side: 12.75mm (`distance(plate.vesa_holes[0], plate.plate.side)`).
  - VESA hole to hole web: 95.5mm.
  - M5 plate hole to plate side: 22.25mm.
  - M5 plate hole to M5 plate hole web: 20.5mm.
  - Tapped M5 hole to the leg's end (nearest outside face): 22.9mm.
  - Tapped M5 hole to M5 hole web: 21.8mm.
  - Flange hole to the sawn end: 17.25mm.
  - Flange hole to the flange tip: 19.25mm.
  - Flange hole to flange hole web: 29.5mm.
  - Pilot hole to the shelf's back edge: 88.25mm.
- `reviewing-a-design/evidence`: **holds**. Each item of the four listed skills is answered above with a check by name, a measure or a render. Fasteners end to end:
  - M4x14: head on the plate's back, whose flat ring is 7mm head against a 5.5mm chamfered mouth; clearance 4.5mm; thread 8mm = 2D in the monitor's 10mm hole (check "the M4 x 14 VESA screws take 8mm of thread ... stop short of the 10mm tapped depth"); far end blind in the monitor.
  - M5x16: head on the plate's front above the monitor (check "the lower M5 heads clear the monitor's top by 5mm or more"); clearance 5.5mm; thread 1.6D in the leg; the tip comes out 2mm (check "bring 2mm of thread out of the leg"); nothing behind it, 32mm to the wall.
  - 5x20 wood screws: head under the flange; clearance 5.5mm through the 8mm flange; 12mm into the plywood; pilot 14mm deep, leaving 4mm of plywood (checks "bite" and "pilot"); the tip is 2mm short of the pilot's end.
  - Some checks compare params with params (stock, edge distances, screw lengths). The monitor, hole and joint positions are measured separately, as shown above.
- `reviewing-a-design/break-checks`: **holds**. Each check was broken with `A build parts/vesa_bracket.py --root R -o vesa_bracket.X=...` and failed; the full build lists the checks:
  - wood screw pull: `-o vesa_bracket.angle.row2=20mm` (165N).
  - stock, angle: `-o vesa_bracket.angle.flange=70mm`.
  - stock, plate: `-o vesa_bracket.plate.height=300mm`.
  - plate thickness: `-o vesa_bracket.plate.t=5mm`.
  - bite and pilot: `-o vesa_bracket.wood_screw=24mm`.
  - pilot depth: `-o vesa_bracket.shelf.pilot_depth=16mm`.
  - M4 length: `-o vesa_bracket.vesa_screw=18mm`.
  - M5 length: `-o vesa_bracket.bolt_len=20mm`.
  - flange edge distance: `-o vesa_bracket.angle.sx=60mm`.
  - screw head clearance: `-o vesa_bracket.angle.row1=7mm`.
  - plate hole edge: `-o vesa_bracket.plate.bolt_top=8mm`.
  - tapped hole edge: `-o vesa_bracket.angle.bx=60mm -o vesa_bracket.plate.bolt_x=60mm`.
  - edge break: `-o vesa_bracket.angle.edge=1mm`.
  - monitor clearance and M5 heads clear the monitor: `-o vesa_bracket.plate.vesa_drop=190mm`.
  - `no_interference` of angle and plate: `-o vesa_bracket.angle.inside=10mm`.
  - `no_interference` of angle and monitor: `-o vesa_bracket.plate.vesa_drop=150mm`.
  - The VESA pitch also gives `port-mismatch` with `-o vesa_bracket.plate.vesa_pitch=75mm`.
  - Not breakable: the M5 thread-stripping check passes 75N against 1749N, a margin of about 23, and only a nonsense geometry makes it fail. The `gap(angle.shelf, shelf.underside)` contact is fixed by the joint, not a param. The `no_interference` checks against the shelf are fixed by joints and cannot be broken by any param. `no_interference(plate, monitor)` and `no_interference(shelf, plate)` I did not break separately.
- `reviewing-a-design/objections`: **holds**. Life walked: made (setups in the docstring), installed, used, taken down. Objections:
  - **Wood screws in withdrawal are the weakest link.** Each pulls 51N at 3x the weight, against 300N assumed, which is 5.9x. Answer: check the screw maker's table, or use through-bolts with washers if the shelf's top is free (offered, not built).
  - **The monitor cannot be hung by hand while bolting.** Fix: install order. The angle goes up first, then the plate on four M5 bolts, then the monitor lifted to the plate and the M4 screws put in from behind. The access space is the 32mm of shelf behind the plate in the model; a 3mm hex key needs about 30mm.
  - **The row-1 wood screws sit above the monitor, so a driver cannot reach them once it is hung.** Answer: install the angle first (docstring).
  - **The shelf must be strong and fixed to the wall.** Out of scope; stated as assumed.
  - **Monitor VESA depth and weight distribution are assumed.** The monitor's manual has the real screw length and depth.
  - **No tilt or swivel.** Not asked for.
  - **Steel screws in aluminium and vibration.** Medium threadlocker named; anodise assumed.
  - **The bracket is 1.1kg.** It could be lightened. Not done; plain was asked.

## Measurements

- VESA 100 x 100, given.
  - `A measure parts/vesa_bracket.py "vesa_bracket.plate.vesa_holes[0].center" "vesa_bracket.plate.vesa_holes[3].center" --root R`
  - Result: (-50, -3, -280)mm and (50, -3, -180)mm. That is a 100mm span in x and in z, 100mm between rows.
  - Hole diameter: `"vesa_bracket.plate.vesa_holes[0].diameter"` gives 4.5mm.
  - The monitor's own holes: `"vesa_bracket.monitor.holes[0].center"` gives (-50, -11.38, -280)mm, on the same pattern.
- Weight 4kg, given.
  - `A measure parts/vesa_bracket.py "mass(vesa_bracket.monitor)" --root R` gives 3999.78g.
  - The bracket's own mass: angle 424.27g, plate 598.53g (1.02kg, rounded up to 1.1kg in the checks).
- Shelf 18mm plywood, given.
  - `"bbox(vesa_bracket.shelf)"` gives size (700, 250, 18)mm.
- Plate, angle and monitor placement, for the record:
  - Plate bbox: `"bbox(vesa_bracket.plate)"` gives size (130, 6, 286)mm, z from -300 to -14.
  - Angle bbox: `"bbox(vesa_bracket.angle)"` gives size (130, 80, 80)mm.
  - Monitor top to shelf underside: `"distance(vesa_bracket.monitor.top, vesa_bracket.shelf.underside)"` gives 70mm.
  - Flange on the shelf: `"distance(vesa_bracket.angle.shelf, vesa_bracket.shelf.underside)"` gives 0mm.
  - Monitor block (assumed 24-inch): 540 x 40 x 320mm.
- Aluminium 6061, given: material in `project.toml` and inherited, shown by `A inspect`.

## Friction

- Wanted: to port the plate's hole pattern with `face=` and also chamfer the hole mouths on that face. Had to write: the same port without `face=`; with it, `bad-port` ("hole 0 of 4 does not [pass through the face]") fired. I bisected it. Fix: document that `face=` breaks once the face is chamfered, or have the port check use the face as drilled.
- Wanted: to state the load on a part hung from a shelf's underside. Had to write: `load="up"` on the flange's top, `load-on-brace` warned, and I allowed it. Fix: a skill section "hung under a shelf or ceiling", and a lint that does not warn when a jointed fixing pattern carries the load.
- Wanted: to compute a stress or a force in `checks()` from model sizes. Had to write: plain-number `/ mm` conversions and class-level floats (4.0kg, 3.0, 300N), because Length times Length is refused. The error was clear; the plain floats worked but are undocumented. Fix: say so in the README, and expose `bbox()` and `distance()` inside `check()`. I found no documented way, so my checks compare params and rely on `measure` for model evidence.
- Wanted: to compare two structures of the bracket alone. Had to write: a second assembly file (`options/two_piece.py`), because `compare` counts the context parts (shelf, monitor) in the main file's mass (6912g against 1042g). Fix: let compare skip parts with process none, or a context flag.
- Wanted: zoomed sections through a screw. Had to write: separate `--part angle` renders. The whole-assembly section shows the screws only as small marks. Fix: a `--crop` or `--zoom PATH` option on render.
- Wanted: `aicad catalog VESA` and a wood screw. Had to write: a custom `Bolt` with typical sizes, and VESA constants from memory, marked typical. Fix: add VESA FDMI (MIS-D 75/100, M4) and common wood screws to the catalog.
- Wanted: a measure of a hole's wall. Had to write: `holes[0].wall` is `unknown-path`, so I used the instance itself, `distance(plate.vesa_holes[0], plate.plate.side)`. Fix: document which paths a hole instance has.
- Wanted: to override a nested param. Had to write: `-o vesa_bracket.angle.row2=20mm`; `angle.row2` gives `unknown-param` (its "did you mean" suggestion shows the full path). Fix: accept the short path, or say so in the README example.
- Wanted: the machining skill to say what the stock item means for a sawn extruded section. Had to write: a stock check that compares the part's legs and thickness with the stock's. The skill is silent on parts that are not milled from plate or bar.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-2/project/out/vesa_bracket-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-2/project/out/vesa_bracket-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-2/project/out/vesa_bracket-left.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-2/project/out/vesa_bracket-back.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-2/project/out/vesa_bracket-iso-section-yz-45mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-2/project/out/vesa_bracket-iso-section-yz-40mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-2/project/out/vesa_bracket-iso-section-yz-50mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-2/project/out/vesa_bracket.angle-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-2/project/out/vesa_bracket.angle-iso-section-yz-45mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-2/project/out/vesa_bracket.angle-left-section-yz-45mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-2/project/out/vesa_bracket.angle-left-section-yz-40mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-2/project/out/vesa_bracket.plate-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-2/project/out/vesa_bracket.plate-front-section-yz-50mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/vesa_bracket-2/project/out/compare/compare.png` (the angle-plus-plate against one-piece comparison)