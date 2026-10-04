# Shaft collar (session shaft_collar-2): cnc, aluminium_6061

## Result

- **Builds:** yes. `aicad build parts/shaft_collar.py` reports `ok — 15 checks passed`. `--json` gives `diagnostics: []`, so there is no error, no warning and no `deprecated` diagnostic. `aicad test` on the project gives `ok — 1 part passed`.
- **Checks passing:** 15/15, all in `checks()`:
  - `min_wall(0.8mm)`.
  - Three radial walls computed from the model's numbers: counterbore to bore, counterbore's far edge to outside, tapped hole's blind end to outside, each 0.8mm or more.
  - Stock: 30mm outside from 32mm bar.
  - Hub proportions: outside 2 to 2.6 times the bore, width 0.6 to 1.2 times it.
  - Bore H7 band, 12.000 to 18µm.
  - Slit stays open when clamped.
  - DIN 974-1 counterbore of 8mm.
  - 3mm or more of material under the counterbore.
  - Tap drill is the diameter less the pitch.
  - Usable thread 1.5 to 2 times the diameter.
  - Screw tip stays inside the thread.
  - Tap drill depth at most 10 times its diameter.
  - Clamp hole at least 2.5mm.
- **Warnings:** none.
- **Edit->build cycles:** 9. Each failure and how I found the fix:
  1. A clearance hole `no-effect`: the hole was not offset to the screw's axis. The diagnostic printed the tool and body bounds, which showed it.
  2. `unassigned-feature`: a datum made inline. The message gave the fix.
  3. `bad-feature-args`: Chamfer takes one face, not a list. I made two Chamfers.
  4. Chamfer `result is not a valid solid`: my slit's saw path stopped at x=14.2, short of the 15mm outside, leaving a 0.8mm web. A 0.4mm chamfer gave "adjacent face side[+u] is only 0.4mm wide", which pointed at the slit's end face. I lengthened the slit.
  5. `TypeError: must be real number, not Quantity`: `math.hypot` does not take lengths. I added a small helper.
  6. The flat's first size was a redesign, not a failure. A tiny breakout showed in the render, and my own hand check showed the walls were too thin. I moved from OD 28 to 30mm, flat 9mm and screw axis 9.2mm.
  7. Draft, holes, flats and ports were three more ordinary edit-and-builds.
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts, mounting-and-bracing
- **Matches the conventional design:** yes. It is a one-piece split-ring clamp collar. It is turned from bar, with an H7 bore and a sawn slit. An M4 ISO 4762 screw crosses the slit, its head counterbored below the surface. It grips by friction round the bore, so it does not mark the shaft. Departures I chose (the author's, not the language's or the guidance's):
  - The outside is 30mm, 2.5 times the bore, a little over the skill's 2 to 2.4 hub range. At 28mm an M4 counterbore (DIN 974-1, 8mm) leaves less than 0.8mm of wall against the bore or the outside, which I checked by hand.
  - No shaft or pulley context part is modelled, so the bore fit is measured on the collar itself.
  - The two-piece collar option is described but not modelled.

## Design

**Pieces**
- One Part, `ShaftCollar`: aluminium_6061, process cnc, from `project.toml`. It joins its neighbours by friction on the 12mm shaft when the M4 screw closes the slit, and by the pulley hub bearing on its top face.
- Bought in and named in the docstring's bill of materials, not modelled as parts:
  - one M4 x 12 ISO 4762 screw, grade 12.9, about 3Nm (assumed);
  - the shaft and the pulley (context).

**Geometry** (axis z)
- A Revolve of the half-section, with the 0.5mm rim and bore-mouth chamfers drawn in the profile.
- Bore: `fit(12mm, "close")`, 12.010mm. H7 is stated; `[fits] close = 0.01mm`.
- Outside 30mm, width 11mm (assumed).
- Slit: 0.8mm, sawn at +x through the full width.
- One milled flat on the -y side at y = -9mm. The tap drill (3.3mm) goes 17.5mm from the flat, blind into the tail half. The clearance hole (4.5mm) goes to the slit, and the DIN 974-1 counterbore (8mm, 4.4mm deep) sits at the same `at=`.
- Edges: the flat, the counterbore mouth and both slit faces are chamfered 0.3mm. The tapped hole's entry is one of the slit-face edges.

**Options considered**
- Chosen: a one-piece split-ring clamp collar.
- Set-screw collar: modelled in `options/shaft_collar_setscrew.py` and compared with `aicad compare parts/shaft_collar.py --option "setscrew options/shaft_collar_setscrew.py"`. The sheet is `out/compare/compare.md`.
  - Both options are one part and build clean.
  - The clamp is 30 x 24 x 11mm, 13.4g, 15/15 checks.
  - The set-screw ring is 26.5 x 28 x 11mm, 14.3g, 2/2 checks. The size column is the bounding box, so the set-screw ring's 26.5 includes its flat.
  - The clamp has 3 Holes, 3 Chamfers and a slit; the set-screw ring has 1 Hole and 1 Chamfer.
  - The set-screw collar is rejected because its screw point marks the shaft and grips at one point, and the user said it must not chew up the shaft.
- Two-piece clamp collar: considered, not modelled. It needs a second part and screw for a job the one-piece collar does, and the shaft's end is free.

**Departures from a skill's convention**
- The outside is 2.5 times the bore, against the hub rule's 2 to 2.4, for the counterbore's room (above).
- The tapped hole is 5.3 times its diameter deep, over machining-parts' recommended 4 times and under its 10 times. The docstring and a `check()` say why: one drill holds both halves in line, and it is blind in the tail half.
- The `loads` item is answered with the thrust port only. The bore is a curved face and has no single direction to state, so it is unported (the docstring says so).

## Check items

designing-an-object
- `designing-an-object/intake`: **holds**. The docstring's Intake block gives purpose, load, plain or fancy, and constraints, each marked given or assumed. Line of code: `parts/shaft_collar.py` docstring, "Intake:".
- `designing-an-object/options`: **holds**. Three options are listed with the chosen one and why. The set-screw option is modelled, and `aicad compare` numbers are cited (13.4g vs 14.3g, 15 vs 2 checks, Holes 3 vs 1, Chamfers 3 vs 1) in the docstring and in Design above.
- `designing-an-object/pieces`: **holds**. One physical piece, one Part, process `cnc` and material `aluminium_6061` from `project.toml`. `aicad inspect` prints "process cnc (project default) material aluminium_6061". The screw, shaft and pulley are named in the bill of materials.
- `designing-an-object/loads`: **holds**. `aicad inspect` prints `port shaft_collar.thrust -> shaft_collar.body.side[4]  load -z (down)`. It is the top end face, and the pulley's force points into it. The hole-pattern port `clamp` has `hardware=M4` and no `load=`. There is no load-unsupported or other lint warning, because `diagnostics` is empty.
- `designing-an-object/skills-answered`: **holds**. Every item of the four skills is answered below.
- `designing-an-object/checks-pass`: **holds**. `aicad build` reports `ok — 15 checks passed`, with `diagnostics: []` in `--json`.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The departures are in the docstring and under Design above.

fitting-parts
- `fitting-parts/from-mating-part`: **holds**. The clearance hole is `clearance(self.screw)` and measures 4.5mm. The tap drill is `self.screw.d - self.pitch`, 3.3mm. The bore is `fit(self.shaft, "close")`, 12.010mm. The counterbore is DIN 974-1's 8mm for ISO 4762 M4 (`cbore_d`, with a check()). The slit is a saw's width.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector or plug.
- `fitting-parts/reach`: **not applicable**. No Plug, so no opening-too-small. The build has no warnings.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no heat-set insert or self-tapping boss. The screw is tapped directly into aluminium.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit. The bore is a slide-on H7 fit, stated in the check "the bore is H7 on the shaft: 12.000 to 12.018mm (ISO 286)".
- `fitting-parts/sliding-fit`: **not applicable** as written. The collar slides onto the shaft, and its clearance is the H7 `close` allowance, `[fits] close = "0.01mm"` (bore 12.010mm). There is no second modelled part, so no `gap()` or `no_interference` is possible. The bore is measured instead: `aicad measure parts/shaft_collar.py "shaft_collar.body.side[6].diameter"` gives 12.01mm.

machining-parts
- `machining-parts/stock`: **holds**. The docstring names 32mm round bar. The check "the collar fits its stock: 30mm turned from 32mm round bar, 1mm a side to clean up (typical)" passes.
- `machining-parts/setups`: **holds**. The docstring's "setups" paragraph names three setups, each with its clamped faces and datum:
  - Setup 1, a lathe with a sub-spindle: chuck on the 32mm outside, datum the faced end z=0.
  - Setup 2, a mill: end faces gripped in a vise, datum the z=0 face, cutter from the head side; features are the flat, tap drill, clearance hole and counterbore.
  - Setup 3, a mill with a slitting saw: collar on its flat, datum the flat, strap on the outside's apex; the saw comes in from +x.
  - No cut goes through a clamped face, and nothing is cut under an overhang.
- `machining-parts/inside-corners`: **not applicable**. The part is turned, and the milled cuts are a flat (one pass, no corner), round holes and a sawn slit. There is no pocket and no cutter radius.
- `machining-parts/pocket-depth`: **holds**. There is no pocket. The check "tap drill depth at most 10 times its diameter (5.3 times: one drill holds both halves in line)" passes, and the docstring says why it must be. The clearance hole is 9mm at 4.5mm (2 times). The counterbore is 4.4mm deep and 8mm across.
- `machining-parts/walls`: **holds**. `min_wall(0.8*mm)` is in `checks()`. The three radial-wall checks pass too.
- `machining-parts/holes`: **holds**.
  - The clearance hole is 4.5mm (ISO 273 via `clearance()`), measured by `aicad measure parts/shaft_collar.py "shaft_collar.clear.wall.diameter"`.
  - The tap drill is 3.3mm, measured by `shaft_collar.tapped.wall.diameter`.
  - The thread, M4 x 0.7, is named on `port("clamp", self.tapped, hardware=self.screw)` and in the docstring.
  - Usable thread is 8.5 - 0.4 - 0.7 = 7.4mm of drilled depth, less runout, 1.5 to 2 times the diameter (a check passes).
- `machining-parts/heads`: **holds**. The 8mm counterbore is DIN 974-1 for M4, two Holes at one `at=`. Material under it is 4.6 - 0.4 = 4.2mm, and the check "at least 3mm of material under the counterbore, to the slit" passes. Render: `out/shaft_collar-top-section-xy-5.5mm.png`.
- `machining-parts/tolerances`: **holds**. The only fit is the bore, H7 12.010mm, in a check() and the docstring, with `[fits] close = "0.01mm"` and `press = "-0.015mm"` set in `project.toml`. Everything else is at the shop default, ±0.1mm.
- `machining-parts/edges`: **holds**. The rims and bore mouths have 0.5mm chamfers in the turned profile. The flat edge and both slit-face edges have 0.3mm Chamfers, `flat_edge`, `slit_edge_head` and `slit_edge_tail`. The slit-face chamfer covers the tapped hole's entry at the slit. Render: `out/shaft_collar-right-section-yz-9.2mm.png` shows the chamfers at the slit.
- `machining-parts/turned`: **holds**. The body is a Revolve of the half-section, `self.body = Revolve(section.on(self.axial))`. The off-axis holes are drilled after, in setup 2. There is no bolt circle.
- `machining-parts/standard`: **holds** for the bore. The bore follows ISO 286 H7 on the given shaft, stated in the docstring and a check. No published standard fixes the collar's outside.

mounting-and-bracing
- `mounting-and-bracing/load-stated`: **holds**. The `thrust` port states `load -z (down)` on the top end face, which is where the pulley bears. The hole-pattern port has no `load=`. There is no load-unsupported or load-on-brace warning.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. There is no bracket, hook, arm or shelf.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no brace.
- `mounting-and-bracing/arm-length`: **not applicable**. There is no shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. It is not wall-mounted. Its clamp screw is the fixing, and its holes are covered by the machining-parts items above.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. There is no shelf.
- `mounting-and-bracing/hanging`: **not applicable**. It does not hang on a wall.
- `mounting-and-bracing/print-orientation`: **not applicable**. It is CNC machined, not printed.

## Measurements

- 12mm shaft (the only size the user gave): `aicad measure parts/shaft_collar.py "shaft_collar.body.side[6].diameter"` gives 12.01mm. That is H7 on 12mm, `[fits] close = 0.01mm`, inside the 12.000 to 12.018mm band.
- Outside (assumed 30mm): `"shaft_collar.body.side[2].diameter"` gives 30mm.
- Width (assumed 11mm): `"bbox(shaft_collar)"` gives size (29.9837 x 24 x 11)mm, min (-15, -9, 0), max (14.98, 15, 11)mm, so 11mm along z. The 29.98 is the slit removing the +x edge, and y runs from -9 (the flat) to +15.
- Slit: `"shaft_collar.cut_slit.side[+v].center"` gives y=+0.4mm and `side[-v]` gives y=-0.4mm, so 0.8mm wide.
- Clamp hole: tap drill 3.3mm (`tapped.wall.diameter`), clearance 4.5mm (`clear.wall.diameter`), counterbore 8mm (`cbore.wall.diameter`). The counterbore floor is at y = -4.6mm (`cbore.bottom.center` = (9.2, -4.6, 5.5)mm).
- Mass: `"mass(shaft_collar)"` gives 13.3793g.

## Friction

- Wanted: a radial hole straight through a turned cylinder's side (a set screw), or the clamp hole, drilled from a point on the outside. Had to write: first mill a flat (an Extrude cut from a Datum.frame) and drill from that flat's `.end`. Fix: `Holes.through()` could take a Datum.frame, or a cylindrical face with a stated axis, and a guide line could say "a hole in a round part needs a flat to start from".
- Wanted: `min_wall()` to catch a thin wall between a counterbore and the bore, or between a hole and the outside. Had to write: three radial-wall checks by hand with `hypot`. In my first geometry (OD 28) `min_wall` passed while an aicad render showed a breakout. The measures and the lint reference do not say what `min_wall(t)` measures for a cnc part. Fix: say so, and have it read the minimum distance between a hole wall and a curved outside face (the skill's `walls` item is about flat faces).
- Wanted: the diagnostic for a failing Chamfer to say what is wrong. Had to write: I tried d=0.2, 0.25, 0.4 and 0.5 and read each message. `result is not a valid solid` hid the cause, a slit that did not reach the outside. Only the 0.4 attempt, "adjacent face side[+u] is only 0.4mm wide", pointed at it. Fix: when a Chamfer's adjacent face is a leftover sliver, the error should name that face for every distance.
- Wanted: `math.hypot(a, b)` on two lengths. Had to write: `hypot(x / mm, y / mm) * mm`. The error was `TypeError: must be real number, not Quantity`, raised inside a `checks()` run (shown as `FAIL checks`). Fix: a length-aware `hypot` or `sqrt` in aicad, or one line in the README saying lengths are not floats.
- Wanted: a slit or saw cut as a feature (a Cut with a thin kerf and a through-edge). Had to write: an Extrude cut of a thin rectangle that must overshoot the outside by hand. Nothing says an Extrude cut that stops short leaves a web. Fix: a "slit" idiom in the machining skill, or a `Sketch.rect` hint that the cut must be longer than the body.
- Wanted: the `Datum.frame` to be usable inline in `.on(...)`. Had to write: `self.top_plane = Datum.frame(...)` first. The error and the `help features` idiom already say so, and it was easy to hit three times.
- Wanted: to check the bore fit against the shaft with `gap()` or `no_interference`, and show the pulley's load on a real mate. Had to write: a single Part with the shaft only as context, and the load stated on the top face. Fix: the `designing-an-object` example could show a collar-on-shaft assembly, or say a context part is welcome.
- Wanted: the build output without its full checklist each time. Had to write: `| grep -v "^  \[ \]"`. The build prints every Check item of every listed skill, 40 lines, on every build.
- Wanted: mounting-and-bracing not to be listed. Had to write: seven "not applicable" lines. It was listed ("load across shaft_collar.clamp" and, for one build, `thrust`) for a collar with no bracket. Fix: make the match narrower, so a hole-pattern hardware port is not a load across a face.
- Wanted: `aicad test` or `aicad compare` to say where option files go. Had to write: `options/` outside `parts/`. The compare help gives the rule only in passing. It worked.
- Wanted: the surviving renders folder to stay clean after a geometry change. A stale `out/...yz-10mm.png` from an earlier geometry stayed. I removed it with a single-file `rm`, because a glob `rm` was blocked by the harness. Fix: a `--clean` for `aicad render`, or section file names that include the build's hash.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/shaft_collar-2/project/out/shaft_collar-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/shaft_collar-2/project/out/shaft_collar-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/shaft_collar-2/project/out/shaft_collar-from+x-y+z.png` (the flat, the counterbore's mouth and the slit seen from the head side)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/shaft_collar-2/project/out/shaft_collar-top-section-xy-5.5mm.png` (the section through the screw's axis at mid-width: counterbore, clearance hole, slit, blind tapped hole)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/shaft_collar-2/project/out/shaft_collar-right-section-yz-9.2mm.png` (the section along the screw's axis)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/shaft_collar-2/project/out/compare/compare.png` and `compare.md` (clamp collar vs set-screw collar)

The option file is `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/shaft_collar-2/project/options/shaft_collar_setscrew.py`.