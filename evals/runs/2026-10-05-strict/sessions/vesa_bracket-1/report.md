# VESA bracket (session vesa_bracket-1): CNC, aluminium 6061

## Result

- **Builds:** yes. `parts/vesa_bracket.py` builds the `Hung` assembly (shelf, bracket, monitor) with no error and no `deprecated` diagnostic.
- **Checks passing:** 18/18. They cover:
  - the stock;
  - the VESA pattern's edge distances;
  - the shelf-screw edge distance;
  - thread depth in the plywood;
  - screw pull-out;
  - leg bending stress;
  - gusset geometry and corner radii;
  - pocket and hole depth;
  - ISO 273 hole sizes;
  - the leg-to-flange corner round;
  - `min_wall(0.8mm)`;
  - the assembly's `gap()` and `no_interference` checks.
- **Warnings:** one, `load-on-brace` on `hung.bracket.shelf`.
  - It is allowed on that port only, with a reason: `self.allow("load-on-brace", on=self.shelf, reason=...)`.
  - Reason: the bracket hangs from its four wood screws under the shelf, so the shelf's force runs away from the flange's top face.
  - That is the case the lint's own message names ("it would hang from the fixings"). Nothing can rest on a face under a shelf.
  - There is no `load-unsupported` warning.
- **Edit->build cycles:** about 26.
  - Failures:
    - One `bad-feature-args`: `Chamfer(edges_of=[list of faces])` takes one face only. I found the fix from the error text.
    - About eight `feature-failed` chamfers. I found the fix by trial.
      - `Chamfer(edges_of=profile.start/end)` fails once other chamfers exist, and in every order I tried.
      - Chamfers on a face merged with a rib fail.
      - The fix: `edges_between=(faceA, faceB)` for each edge pair, applied after the two side-face chamfers.
    - A forwarding port I added in the assembly re-raised `load-on-brace`. I removed it.
    - A 12mm-flange option failed its own thread-in-ply check. I made `screw_len` a param.
  - Other cycles: ribs, rib fillet, density fix, the option file, check rewrites after `--strict`, and the hole-mouth chamfers.
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts, mounting-and-bracing. working-to-a-standard is not listed, but I read it by name because the VESA FDMI MIS-D pattern is a published standard.
- **Matches the conventional design:** partially.
  - What matches: a milled L with an 8mm leg and 8mm flange, two gusset webs, four M4 holes on the VESA 100 x 100 square, and four wood-screw holes up through the flange into the plywood.
  - Short of yes, the guidance: mounting-and-bracing and the lints assume a bracket that carries a load on a face or hangs from a wall. A flange hanging from a shelf's underside has no "loaded face" in that sense, so I needed an `allow()`. The skill also never says what `load=` to give a ceiling or underside mount.
  - Short of yes, the author: I could not chamfer the two gusset tips' ends or every fillet edge. The "edges" item holds with exceptions (see Check items).
  - Short of yes, my choice: a one-piece L cut from a 150 x 75 x 260mm block is very wasteful. I chose it because a two-plate bracket would carry the whole load through screws.

## Design

Pieces:
- `VesaBracket`: cnc, aluminium_6061. One piece, with the leg, flange and two gussets from one `Extrude` plus two rib `Extrude`s. It joins the shelf by four wood-screw holes in the flange's top face, and the monitor by four M4 clearance holes in the leg's front face.
- `Shelf`: process none, plywood, 700 x 300 x 18mm. A context piece, jointed to the bracket's flange top with `joint(shelf.underside, bracket.shelf)`.
- `Monitor`: process none, material `monitor_24in`. A 540 x 50 x 325mm block with density set in `project.toml`, so its mass is 4kg. It is jointed to the leg's front face by `joint(bracket.monitor, monitor.back)`, with the offset computed from the VESA centre.

How it hangs:
- The monitor's weight goes down the leg's front face, round the corner into the flange, and up through four wood screws in tension.
- The 50mm offset of the monitor's centre of gravity bends the leg at its root. The gussets stiffen that corner, and the rear screw row takes extra tension.
- Design load is 4 times the weight (assumed, because it hangs over a desk every day).

Options (a compare run of the two options produced `out/compare/compare.png` and `compare.md`):
1. A gusseted L: 8mm leg and flange, two 8mm gussets, 941g bracket, 18 checks. Chosen.
2. A plain 12mm L with no gussets and 24mm screws, in `options/plain_l.py` (kept out of `parts/`): 1329g bracket (41% heavier), 15 checks, same lints. Not chosen.
3. A bent steel angle (not modelled): the user asked for machined aluminium.

Chosen because the gusseted L is the conventional shape, 29% lighter, and stiffens the corner in 8mm instead of 12mm. It costs two more features and two fillets.

Departures from a skill's convention:
- mounting-and-bracing assumes the shelf rests on the arm. Here the flange hangs under the shelf, so `arm-length`, `wall-fixing`, `hanging` and `print-orientation` do not apply. `shelf-fixing` is answered the other way round (the bracket is screwed to the shelf).
- The `shelf` port is loaded `"up"` and the lint is allowed, as above.
- The VESA centre sits 175mm below the flange (15mm of clearance plus 160mm of monitor top). That makes the leg tall, 250mm, so the stock is a heavy block.
- The shelf's own supports are not modelled; the shelf must carry the monitor, the bracket and itself.

## Check items

designing-an-object
- `designing-an-object/intake`: **holds**. The docstring has an "Intake:" list, each line marked given or assumed (purpose, 4kg load, VESA 100 x 100 M4, 18mm ply, CNC aluminium 6061, 24-inch monitor).
- `designing-an-object/options`: **holds**. The docstring lists three options and the choice. Option 2 is modelled in `options/plain_l.py`, and the why cites compare's numbers (1329g against 941g, 15 against 18 checks).
- `designing-an-object/pieces`: **holds**. Bracket, shelf and monitor are three Parts, each with process and material (see `aicad inspect parts/vesa_bracket.py`). The `Hung` assembly places them with `joint()`.
- `designing-an-object/loads`: **holds**.
  - `bracket.monitor` is `load="down"`, `bracket.shelf` is `load="up"` (allowed as above), and `monitor.back` is `load="up"`.
  - The hole-pattern ports (`vesa`, `shelf_screws`) carry no `load=`; the loads sit on face ports at the same interfaces.
  - The shelf's underside states none, because it is a context part.
  - The build shows no `load-unsupported` warning.
- `designing-an-object/skills-answered`: **holds**. Every item of the four listed skills is answered here.
- `designing-an-object/checks-pass`: **holds**. `aicad test project` gives "ok — 1 part passed" and the build shows "ok — 18 checks passed". The one warning is allowed narrowly (see Result).
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See Design and the part file's docstring.

fitting-parts
- `fitting-parts/from-mating-part`: **holds**. The VESA holes use `clearance(VESA_SCREW)` (M4) and the flange holes use `clearance(WOOD_SCREW)`, a custom `Bolt("WOOD_4x20", d=4mm, ...)`. Measured: `hung.bracket.vesa_holes[0].diameter` = 4.5mm and `hung.bracket.shelf_holes[0].diameter` = 4.5mm. The check "holes are ISO 273 medium clearances, M4 4.5mm" passes.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector.
- `fitting-parts/reach`: **holds**. There is no Tool or Plug, and the build shows no `opening-too-small` warning.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There are no heat-set inserts or self-tapping bosses. The bracket is aluminium with clearance holes.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit. The project's `[fits] press`/`close` are set to the machined bands but unused.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in. For the contacts, the assembly has `gap(shelf.underside, bracket.shelf, at_most=0.01mm)` (measured 0mm). It also has `no_interference` for monitor/bracket, monitor/shelf and bracket/shelf, and `gap(shelf.underside, monitor.top)` between 10 and 20mm (measured 15mm).

machining-parts
- `machining-parts/stock`: **holds**. The docstring names 6061 bar 150 x 75mm, sawn 260mm. The check "stock 150 x 75 x 260mm: the part's width keeps 5mm a side for the vice, its depth and height are inside with 5mm to face" passes.
- `machining-parts/setups`: **holds**. Two setups are written in the docstring, each with clamped faces and datum.
  - Setup 1 cuts from the back (+y): gussets, pocket, step and the VESA holes. The datum is the stock's front face.
  - Setup 2 stands on its end, gripped across the 150mm faces, and drills the flange holes and cuts the flange end.
  - There are no undercuts.
- `machining-parts/inside-corners`: **holds**. The check "gusset corners: at least 1.3 times the 20mm cutter's radius and a third of the 47mm pocket's depth" passes: `rib_corner` is 16mm, against 13mm (1.3 times the cutter's radius) and 15.7mm (a third of the depth). The leg-to-flange corner is an 8mm floor round (a bull-nose cutter leaves it); a check keeps it at 8mm or more.
- `machining-parts/pocket-depth`: **holds**. Two checks:
  - "the pocket between the gussets is no deeper than 4 times its width": 47mm against 124mm.
  - "each hole is under 4 times its diameter deep": 8mm against 18mm.
- `machining-parts/walls`: **holds**. `min_wall(0.8mm)` passes; the thinnest wall is the 8mm leg or flange.
- `machining-parts/holes`: **holds**. All holes are 4.5mm (ISO 273). No holes are tapped; the M4 thread is in the monitor. The thread is named on the port `hardware=VESA_SCREW` (M4) and in the docstring.
- `machining-parts/heads`: **not applicable**. No head must sit flush. The M4 heads sit on the leg's back and the wood-screw heads under the flange, both in free air. Hole mouths on both faces are chamfered 0.3mm.
- `machining-parts/tolerances`: **holds**. Nothing is tighter than the shop's default. The docstring states it. `[fits]` is set to the machined values (clearance 0mm, press -0.015mm, close 0.01mm) and none is used.
- `machining-parts/edges`: **holds, with exceptions**. Outside edges carry 0.5mm chamfers:
  - the front-foot, front-shelf, shelf-end, end-under and foot-back edges;
  - all edges of both side faces (`break_start`, `break_end_`);
  - both sides of each gusset's sloping edge;
  - hole mouths on both faces, at 0.3mm.
  Not chamfered: the two ends of each gusset's sloping edge, and the fillet edges. A chamfer on the face-wide edges failed in aicad (see Friction). There are no tapped holes.
- `machining-parts/turned`: **not applicable**. It is a milled part.
- `machining-parts/standard`: **holds**. The VESA FDMI MIS-D 100mm pitch with M4 screws is named in `VESA_PITCH` and `VESA_SCREW` in the part file, with the user's "100 by 100" as the source. Its measured centres are in Measurements.

mounting-and-bracing
- `mounting-and-bracing/load-stated`: **holds**. `bracket.monitor` is loaded "down" on the front face (along it, as a wall holds a bracket up). `bracket.shelf` is loaded "up" on the flange top, allowed narrowly for `load-on-brace` as above. The bracket is mounted unrotated, so its own axes are the assembly's.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. The flange hangs under the shelf; it does not carry the shelf. Its top face is screwed to the underside. There is no `port-obstructed` warning.
- `mounting-and-bracing/brace-below`: **holds**. The gussets sit below the flange. The check "the gussets are below the flange and meet it at half its length or more from the leg" holds: `t + rib_run` is 44mm, against an arm of 47mm (half is 23.5mm).
- `mounting-and-bracing/arm-length`: **not applicable**. This is not a shelf bracket. The 55mm flange is screwed flat to the shelf's underside, and the shelf is 300mm deep and carried by its own supports.
- `mounting-and-bracing/wall-fixing`: **not applicable**. It is shelf-mounted, not wall-mounted, with four screws in the flange (two or more).
- `mounting-and-bracing/shelf-fixing`: **holds**, read the other way round. The bracket is fixed to the shelf by four wood-screw holes up through the flange (`shelf_holes`, port `shelf_screws`, hardware WOOD_4x20).
- `mounting-and-bracing/hanging`: **not applicable**. It is not a cabinet or rack on a wall.
- `mounting-and-bracing/print-orientation`: **not applicable**. It is CNC machined aluminium, not printed.

## Measurements

All measures use `aicad measure parts/vesa_bracket.py ... --root project`.

- VESA pattern is 100 x 100mm:
  - `hung.bracket.vesa_holes[0].center` = (-50, -115.85, -225)mm
  - `[1]` = (-50, -115.85, -125)mm
  - `[2]` = (50, -115.85, -225)mm
  - `[3]` = (50, -115.85, -125)mm
  - Pitch is 100mm in x and 100mm in z.
  - `hung.bracket.vesa_holes[0].diameter` = 4.5mm.
- Monitor weight is 4kg: `mass(hung.monitor)` = 4001.4g.
- Plywood is 18mm: `bbox(hung.shelf)` size (700, 300, 18)mm.
- Leg thickness is 8mm: `distance(hung.bracket.monitor, hung.bracket.profile.side[back])` = 8mm.
- Flange thickness is 8mm: `distance(hung.bracket.shelf, hung.bracket.profile.side[under])` = 8mm.
- Flange screw centres: `hung.bracket.shelf_holes[0..3].center` are (±38, -96 or -76, -4.15)mm, which is 24mm and 44mm from the leg's front face.
- Bracket sits flush under the shelf: `distance(hung.shelf.underside, hung.bracket.shelf)` = 0mm.
- Monitor top is 15mm under the shelf: `distance(hung.shelf.underside, hung.monitor.top)` = 15mm.
- Monitor's back is on the leg's face: `distance(hung.bracket.monitor, hung.monitor.back)` = 0mm.
- Bracket mass: `mass(hung.bracket)` = 940.7g. Envelope 140 x 55 x 250mm: `bbox(hung.bracket)` = (-70..70, -120..-65, -250..0)mm.

`aicad test project --strict` (run to the end after the last edit) warns `check-never-fails` on 7 of 14 checks. I left the checks as written. Each has its margin, and strict perturbs only some params; it listed `width`, `thick`, `flange`, `depth`, `height` and `screw_len` as "not perturbed".
- Thread in plywood and screw pull-out: I tightened both so they can fail. By hand, `-o hung.bracket.flange=7.2mm` fails the thread check and `-o hung.bracket.screw_len=18mm` fails the pull-out check; strict never perturbed those two params.
- Leg stress: about 6 MPa against 240 MPa at 4 times the weight. The margin is by design. An 8mm leg is set by stiffness and handling, not stress.
- Gussets meet at half the arm: 44mm against 23.5mm needed, a margin of about 20mm.
- Pocket 4 times its width: 47mm against 496mm.
- Hole depth 4 times its diameter: 8mm against 18mm.
- The ISO 4.5mm hole check guards the project's `[fits]` clearance of 0mm and the catalog, not a length. It cannot fail from a length param.

Other checks fail when I perturb their params by hand: `width=154mm`, `height=275mm` and `height=225mm` fail the stock or VESA-edge checks; `depth=60.5mm` fails the gusset-corner check; `depth=49.5mm` fails the screw-edge check; `vesa_drop=157.5mm` fails the monitor-clearance check.

## Friction

- Wanted: a stable hang convention for the loaded `shelf` port on a flange screwed to a shelf's underside. Had to write: `load="up"` plus a narrow `allow("load-on-brace")`. Fix: mounting-and-bracing's `load-stated` and `resources/decisions.md` should state what `load=` a ceiling, shelf-underside or hanging flange takes, and that the lint fires for it by design.
- Wanted: chamfer every outside edge of a face, one `Chamfer` per face (`edges_of=face`). Had to write: `edges_between=(a, b)` per edge pair, after the two side-face chamfers. A whole-face chamfer failed with `feature-failed chamfer d=0.5mm failed` once adjacent chamfers existed, and a chamfer on a merged rib face failed. The failure gives no cause. Fix: say in the features reference that `Chamfer(edges_of=...)` takes one face, and make `feature-failed` name the edge or the neighbouring chamfer that conflicts.
- Wanted: chamfer the ends of the gusset's sloping edge, and a fillet whose edge runs out on a tapering rib. Had to write: left both unchamfered, and used a 16mm fillet that builds. Fix: the machining-parts skill's edges item should say which edge sets aicad can chamfer.
- Wanted: `aicad test --strict` to say why a param was "not perturbed". It lists `hung.bracket.width`, `thick`, `flange`, `depth`, `height` and `screw_len` as not perturbed, yet `-o hung.bracket.thick=8.8mm` and the others build and run checks by hand. Had to write: manual `-o` builds to show the checks can fail. Fix: the strict report should state the reason (build failed, no effect, or a check already failed).
- Wanted: run `test` and `test --strict` in one foreground call. It exceeds 120s and is backgrounded. Had to write: separate background runs and polling. Fix: a progress line per rebuild, or an estimate of the rebuild count in `--help`.
- Wanted: a catalog entry for wood screws, a VESA pattern and a plywood material hint. Had to write: a custom `Bolt(name="WOOD_4x20", ...)` with clearances by hand, a `VESA_PITCH` constant, and `[materials.monitor_24in]` for the monitor's mass. Fix: wood screws in `aicad catalog`, and a VESA/FDMI table in working-to-a-standard's `resources/numbers.md`.
- Wanted: a one-line way to place a part from a *hole-pattern* (the monitor's VESA holes) rather than a face. Had to write: a face-port joint with a hand-computed `offset=(0, (H - vesa_drop - H/2) + (m.vesa_drop - m.height/2), 0)`. Fix: let a hole-pattern port take `joint()` directly, or document the offset recipe in `aicad help frames`.
- Wanted: a structure-comparison where the swapped part is passed to `compare`. Had to write: a `bracket_kind` class attribute on the assembly so a subclass in `options/plain_l.py` swaps the bracket. Fix: show in `designing-an-object` how an Assembly's child is swapped for a `compare` option.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/vesa_bracket-1/project/out/hung-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/vesa_bracket-1/project/out/hung-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/vesa_bracket-1/project/out/hung-from+x-y-z.png` (the monitor's underside)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/vesa_bracket-1/project/out/hung.bracket-from+x+y-z.png` (the bracket alone, from the back)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/vesa_bracket-1/project/out/hung.bracket-left.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/vesa_bracket-1/project/out/hung-front-section-xz-m116mm.png` (section through the leg and the four VESA holes)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/vesa_bracket-1/project/out/hung-right-section-yz-38mm.png` (section through the flange screws)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/vesa_bracket-1/project/out/hung-right-section-yz-m66mm.png` (section through the left gusset)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/vesa_bracket-1/project/out/hung-top-section-xy-m4mm.png` (section through the flange's four screw holes)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/vesa_bracket-1/project/out/compare/compare.png` (and `compare.md`, `plain-iso.png`, `vesa_bracket-iso.png`)