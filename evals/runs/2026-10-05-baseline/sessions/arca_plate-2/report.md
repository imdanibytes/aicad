# Arca-Swiss camera plate (session arca_plate-2): CNC milled, aluminium 6061

## Result

- **Builds:** yes. `aicad build parts/arca_plate.py` is ok, with no error and no `deprecated` diagnostic. `aicad test` passes both files in `parts/`.
- **Checks passing:** 14/14 on the main part (`min_wall(0.8mm)` plus 13 named `check()`s: Arca-Swiss land and bevel relations, stock, setups, counterbore inside the flat, counterbore head and 3mm of plate under it, ISO 273 hole, pocket depths, edge breaks, pin pocket depth, pin H7, pin stand-out, pin-to-counterbore wall, pin shear). The option file `parts/arca_plate_lip.py` passes 11/11.
- **Warnings:** none on the main part. The lip option has one `port-obstructed` on its camera face, allowed narrowly with `self.allow("port-obstructed", on=self.camera, reason=...)`. The lip stands on that face on purpose, as the camera's stop.
- **Edit->build cycles:** 11. Four were failures:
  1. `duplicate-name`: port `screw` clashed with param `screw`. The message named the problem, so I renamed the port `tripod_screw`.
  2. `bad-feature-args`: `Chamfer(edges_of=[list of faces])` is refused.
  3. `bad-feature-args`: a list of Chamfer features assigned to one attribute is refused. I fixed it with `self.add(name, Chamfer(...))` in a loop.
  4. (lip option) `no-effect`: its lip lay flush with the edge, so the camera/land edge no longer existed. I moved the lip 1mm in.

  The rest were adding checks, hole-mouth chamfers, the option file and docstring numbers. I also corrected a load direction I had signed wrongly on the bevel ports, found with `aicad inspect arca_plate.body` (face normals).
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts. mounting-and-bracing appeared in the build while I had the bevel loads wrong, and went away once they were right. I also read working-to-a-standard by name.
- **Matches the conventional design:** partially.
  - **Matches:**
    - a 38mm-wide, 10mm-thick plate with a 45-degree dovetail;
    - a counterbored 1/4-20 screw hole at mid-length, with the head recessed below the clamp face;
    - an anti-twist dowel pin as the second contact.
  - **Short of the convention (guidance):** the Arca-Swiss land, bevel and thickness are typical or assumed. No skill, README page or example had the standard's numbers.
  - **Short of the convention (design):** the anti-twist pin assumes the camera has a 3mm hole 20mm from the tripod socket. That is the conventional solution on universal plates, but not every camera has the hole. The lip option is the alternative.

## Design

Pieces: one `Part`, `ArcaPlate`, in aluminium 6061 with process cnc. Both are inherited from the project's `[project]`. The camera joins it by one 1/4-20 UNC cap screw through a counterbored 6.6mm hole into the camera's tripod socket, plus a 3mm dowel pin pressed into an H7 hole. The tripod clamp grips the two 45-degree bevels. There is no assembly, because the camera and the clamp are not made here.

The three bought-in parts are in the docstring's bill of materials: the screw (8mm under the head), the 12mm ISO 2338 pin, and the camera hole the pin needs.

Options considered:
1. A plain plate with the screw only. Rejected: the screw is a pivot, which is the twisting the user named.
2. Screw plus an anti-twist dowel pin 20mm from the screw. **Chosen.**
3. Screw plus a lip: a 4mm x 3mm rib standing out of the camera face that the camera body edge butts against. It is modelled in `parts/arca_plate_lip.py`.

`aicad compare parts/arca_plate.py parts/arca_plate_lip.py` gave:

| | pin option | lip option |
|---|---|---|
| size | 38 x 90 x 10mm | 38 x 90 x 13mm |
| mass | 76.56g | 79.67g |
| checks | 14/14 | 11/11 |
| lints | none | 1 allowed |
| bar | 10mm | 13mm |
| setups | 1 | 2 |

The lip needs a thicker bar and machines the camera face, so it takes a second setup. The pin option leaves the stock's own face untouched. The sheet is at `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/arca_plate-2/project/out/compare/compare.png`.

Orientation: the part is modelled as it is machined, not as it is used. The camera face (the stock's own face, the datum) is at z=0, and the clamp face is on top at z=10. The dovetail is wide at the camera face, so the bevels face up and out and the cutter reaches them from above with no undercut. In use the plate is turned over. The camera port is therefore `load="up"` in the machined axes, which is the force the camera puts into its underside here. The two bevel ports state the jaws' 45-degree load, `(1,0,-1)` and `(-1,0,-1)`, into each bevel.

Setups (in the docstring): one setup on a 50 x 10 x 95mm 6061 flat bar. It lies camera face down on parallels, and that face is the datum. The vice grips the 6mm margin outside the 38mm profile, and the plate is profiled on two tabs. The bevels, screw hole, counterbore and pin hole are all cut from above. The tabs are then sawn off.

Departures from a skill's convention:
- **machining-parts "tolerances":** the dovetail's 38mm locating width is left at the shop default. No published tolerance exists for it, and the clamp's own screw takes up play. The only fit is the pin hole's H7.
- **machining-parts "standard":** not applicable. Arca-Swiss is a de facto standard with no published document. I named `CLAMP_WIDTH` as a constant at the top of the file, marked typical, as working-to-a-standard asks.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake lists purpose, load, twist, length, process, fixing and plainness, each marked given or assumed (`parts/arca_plate.py` lines 1-35).
- `designing-an-object/options`: **holds**. There are three options, the pin chosen and the lip modelled in `parts/arca_plate_lip.py`. The why cites the `aicad compare` numbers above.
- `designing-an-object/pieces`: **holds**. It is a one-piece object, one Part. Process cnc and material aluminium_6061 come from `project.toml` `[project]`, and `aicad inspect` shows `process cnc (project default)`.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows `camera load +z (up)`, `clamp_a load (0.707,0,-0.707)` and `clamp_b load (-0.707,0,-0.707)`. The screw and pin hole-pattern ports take no load; the camera face port states the load at the same interface. There is no load-unsupported, load-on-brace or port-obstructed warning.
- `designing-an-object/skills-answered`: **holds**. Every item of the three skills is answered in this section.
- `designing-an-object/checks-pass`: **holds**. The build is ok with 14 checks passed and no warnings; `aicad test` gives `ok - 2 parts passed`.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The Design section and the docstring name the departures.
- `fitting-parts/from-mating-part`: **holds**. The screw hole is `clearance(UNC_1_4)` = 6.6mm, measured. The pin hole is `fit(pin_d, "close")` = 3.01mm, measured. The counterbore is DIN 974-1's 11mm, checked against the screw's `head_d`.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector or Plug.
- `fitting-parts/reach`: **not applicable**. There is no Plug, and the build has no opening-too-small warning.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no insert or self-tapping boss.
- `fitting-parts/press-stated`: **holds**. The one tight fit, the dowel in its H7 hole (0 to +10um on 3mm), is stated in the check "pin hole is H7 for a 3mm dowel...". aicad has no press check.
- `fitting-parts/sliding-fit`: **not applicable** as modelled. The dovetail slides into the tripod clamp, which is the user's own hardware and not modelled, so no `gap()` or `no_interference` is possible. Its 38mm width is a named constant and is measured instead.
- `machining-parts/stock`: **holds**. The docstring names a 50 x 10 x 95mm flat bar. The check "stock: a 50mm wide, 95mm long flat bar..." keeps 38mm + 2 x 5mm margin within 50mm, the 10mm thickness equal to the stock's, and 90mm + 4mm within 95mm.
- `machining-parts/setups`: **holds**. One setup, with its clamped faces and datum named in the docstring, and the check "setups: one or two". The bevels face up and out, so there is no undercut. Renders: `out/arca_plate-iso.png`, `out/arca_plate-iso-section-xz.png`.
- `machining-parts/inside-corners`: **not applicable**. There is no pocket, slot or step, so every profile corner is an outside corner. The counterbore's floor corner is as the end mill leaves it.
- `machining-parts/pocket-depth`: **holds**. The checks "pocket depth: the counterbore and the screw hole each at most 4 times their diameter" and "pocket depth: the pin hole at most 4 times its diameter" pass. The counterbore is 6.75mm deep in 11mm, the screw hole 10mm in 6.6mm, and the pin hole 10mm in 3.01mm, which is 3.3 times.
- `machining-parts/walls`: **holds**. `min_wall(0.8 * mm)` is in `checks()` and passes.
- `machining-parts/holes`: **holds**. The 6.6mm hole is ISO 273 medium, and the 3.01mm pin hole is H7 (3.01mm, from `[fits] close`). The 11mm counterbore is DIN 974-1. There are no tapped holes, because the thread is in the camera. The 1/4-20 thread is named on the `tripod_screw` port's `hardware=` and in the docstring.
- `machining-parts/heads`: **holds**. The counterbore is two `Holes` at `at=(0,0)`: 11mm and 6.75mm deep, from the 6.35mm head plus 0.4mm. `aicad measure arca_plate.counterbore.bottom.center` = (0, 0, 3.25mm), so 3.25mm of plate sits under it. The check "the counterbore takes the 1/4-20 head below the clamp face, 3mm of plate or more left under it" passes.
- `machining-parts/tolerances`: **holds**. The only tight fit is the pin hole's H7, stated in its check. `[fits]` is `clearance=0mm`, `close=0.01mm`, `press=-0.015mm`. Everything else is at the shop default, and the dovetail width departure is stated in the docstring.
- `machining-parts/edges`: **holds**. All outside edges carry 0.5mm chamfers: the two end outlines (`end_break_a`, `end_break_b`) and the eight long edges (`long_break_*`). The hole mouths carry 0.3mm chamfers: the counterbore and the pin hole on the clamp face, the screw hole and the pin hole on the camera face. The check "edges broken 0.2 to 0.5mm..." passes. There are no tapped entries.
- `machining-parts/turned`: **not applicable**. The part is milled.
- `machining-parts/standard`: **not applicable**. Arca-Swiss has no published document, so there is no table to take dimensions from. The constants are marked typical (see Departures).

## Measurements

Commands run as `aicad measure parts/arca_plate.py "<expr>" --root <project>`.

- Length about 90mm: `bbox(arca_plate)` = size (38, 90, 10)mm, min y -45mm, max y 45mm. The length is 90mm.
- Dovetail width, 38mm: `distance(arca_plate.body.side[land_a], arca_plate.body.side[land_b])` = 38mm.
- Plate thickness: `distance(arca_plate.body.side[camera], arca_plate.body.side[clamp])` = 10mm.
- Clamp-side flat, about 28mm. `bbox` of the body is 38mm across the lands. The flat is derived: 38 - 2 x 5 = 28mm. The 28.7071mm reading comes from `distance(arca_plate.body.side[bevel_a], arca_plate.body.side[bevel_b])`, the nearest points of the two chamfered bevels, so it is not the flat width. `arca_plate.body.side[clamp].area` = 2287.08mm².
- Screw hole: `arca_plate.screw_hole.wall.diameter` = 6.6mm. Counterbore: `arca_plate.counterbore.wall.diameter` = 11mm. Pin hole: `arca_plate.pin_hole.wall.diameter` = 3.01mm.
- Pin lever against twist: `arca_plate.pin_hole.wall.center` = (0, 20, 5)mm, 20mm from the screw's axis at y=0.
- Mass: `mass(arca_plate)` = 76.57g.

## Friction

- Wanted: the Arca-Swiss dovetail's sizes (38mm width, bevel angle and height, thickness) from a numbers table. Had to write: typical values marked as assumed, from memory. Fix: add an Arca-Swiss entry to `working-to-a-standard`'s `resources/numbers.md`, and a tripod-socket entry (1/4-20, depth about 5.5mm).
- Wanted: `Chamfer(0.5mm, edges_of=[...])` or an "all outside edges" option. Had to write: the two end outlines plus a loop of eight `edges_between` chamfers, each added with `self.add(...)`. Both a list of faces and a list of features are refused, with `bad-feature-args`. Fix: accept several faces or a whole feature in `edges_of`, or document the loop idiom in `machining-parts` (the example plate chamfers one face only).
- Wanted: an imperial 1/4-20 screw and a dowel pin in the catalog. Had to write: a custom `Bolt(name="UNC_1_4_20", d=6.35mm, ...)`, and a fake `Bolt("DOWEL_3", head_h=0mm)` so the pin hole could be a hardware port. Fix: add UNC sizes and dowel pins (ISO 2338) to the catalog, or a `Pin` hardware type that takes no head dimensions.
- Wanted: to extrude a bar profile (a cross-section along a length), as `machining-parts` prescribes for plate with `.end` cuts. Had to write: `Datum.frame(normal="+y")`, whose u is -x, so the sketch is mirrored and a key suffixed `_a` lands on -x. Fix: a bar-profile example in `machining-parts`, and a note on the mirrored u.
- Wanted: a `check()` that reads the built geometry (a bbox, a hole's measured diameter). Had to write: checks from params only. Something like `check("38mm", CLAMP_WIDTH == 38*mm)` proves nothing, so I measured with `aicad measure` instead. Fix: expose measured values (`bbox`, `.diameter`) inside `checks()`.
- Wanted: a wrongly signed load to be caught. I first stated the bevel ports' loads pointing out of the face, i.e. at exactly 90 degrees to the inward normal. `load-on-brace` only fires at 10 to 80 and over 100 degrees, so nothing warned. The only sign was `mounting-and-bracing` appearing in the skills list. Fix: warn at 80 to 100 degrees as well, or at a load pointing out of any face.
- Wanted: a standard way to give the counterbore for 1/4" cap screws. The skill's DIN 974-1 table lists only M3 to M6, so I used M6's 11mm, noted in the docstring. Fix: add a counterbore column for imperial screws.
- Wanted: the lip option's lip flush with the plate's edge, so it would not trigger `port-obstructed`. Had to write: a 1mm inset, plus a narrow `allow`. Without the inset, the camera/land edge disappears and the edge-break chamfer fails with `no-effect`. Fix: the lint's edge band could be 1mm in from the edge, or a chamfer between faces that share no edge could be skipped quietly.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/arca_plate-2/project/out/arca_plate-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/arca_plate-2/project/out/arca_plate-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/arca_plate-2/project/out/arca_plate-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/arca_plate-2/project/out/arca_plate-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/arca_plate-2/project/out/arca_plate-front-section-xz.png`: through the screw and counterbore.
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/arca_plate-2/project/out/arca_plate-front-section-xz-20mm.png`: through the pin hole.
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/arca_plate-2/project/out/arca_plate-front-section-yz.png`: along the length through the centre.
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/arca_plate-2/project/out/arca_plate-iso-section-xz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/arca_plate-2/project/out/arca_plate-iso-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/arca_plate-2/project/out/arca_plate-top-section-xz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/arca_plate-2/project/out/arca_plate-top-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/arca_plate-2/project/out/compare/compare.png`: the pin option beside the lip option.