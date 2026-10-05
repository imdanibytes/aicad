# Arca-Swiss camera plate (session arca_plate-1): CNC, aluminium 6061

## Result

- **Builds:** yes. 0 errors, 0 warnings, no `deprecated` diagnostic.
- **Checks passing:** 20/20.
  - The 20 checks cover: `min_wall(0.8mm)`; length 90 and rail width 38 read off the model with `gap()`; the dovetail land (30) and bevel start (7); stock fit in a 40 x 15 x 92 bar; counterbore depth, head clearance and the screw's reach; wall from counterbore to the rail's side; the 6.6mm hole; the dowel's H7 hole and its depth, proud height, floor and lever arm; and the edge breaks.
  - `aicad test` passes. `aicad test --strict` (final run) leaves 3 of 19 checks that never fail, each justified below.
- **Warnings:** none. The three strict `check-never-fails` notes are not fixed, because each guards something `--strict` cannot vary:
  - `gap(counterbore.wall, plate.side[foot_a])`: the wall is 13.5mm against a 3mm minimum, so a 10% change in any length param cannot break it.
  - "the screw hole is the 6.6mm drill (ISO 273 medium, M6)": it guards the `Bolt` constant, which `--strict` does not perturb. Overriding `screw=M5` would fail it.
  - "the dowel's hole is H7: 0 to +21um": it guards the project's `[fits] close`, which `--strict` does not perturb.
- **Edit->build cycles:** about 12.
  - Failures and how each was found:
    - `NameError: gap` in `checks()`: I forgot the import. The build message named it.
    - A `no-effect` error in the cork option (`Chamfer` between the top face and the screw hole): the recess floor, not the top face, holds that hole's edge. `aicad compare` named it.
    - Five `check-never-fails` strict warnings, in three rounds: literal bounds instead of params, tighter bounds, and params turned into constants.
    - A `feature-failed` chamfer, only when I broke `pin_pos` to 5mm on purpose.
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts, reviewing-a-design.
- **Matches the conventional design:** partially.
  - **What is conventional:** an Arca-Swiss dovetail rail, a 1/4-20 screw in a counterbore, and a dowel pin as the anti-twist feature.
  - **What is from memory:** the rail's numbers (38mm wide at the base, 45deg bevel, bevel height, which side is wide). No skill, example or catalog entry gives them. The public sources hold no Arca-Swiss or camera-plate guidance, so this is the guidance gap.
  - **What is assumed:** a camera with an anti-rotation hole 20mm from its socket. A camera without one needs the cork-pad option.
  - **What is missing:** a slot for the screw, or a second 3/8-16 hole.

## Design

The part is one piece, `ArcaPlate`, in 6061 aluminium, process cnc, declared in `project.toml`.
- **Joins:** the camera takes a 1/4-20 cap screw (bought in) through the 6.6mm hole into the camera's tripod socket, with its head in an 11mm counterbore on the clamp side. A 3 x 8mm dowel pin (bought in) goes in an H7 hole on the camera face and stands 2mm proud into the camera's anti-rotation hole. The dovetail rail is held by the clamp's jaws, which overhang the bevel from above, with the clamp's floor under the plate.
- **Section:** the rail is a keyed `Sketch.path` extruded along y. It is 38mm wide at the base, with a 3mm vertical band, then a 45deg bevel 4mm tall, then a 30mm land up to 12mm.
- **Stock and setups:** 40 x 15 x 92mm flat bar.
  - Setup 1 (bottom up, vice on the long edges): counterbore, through hole, ends faced to 90mm.
  - Setup 2 (camera face up, soft jaws on the ends): skim the top, cut the dovetail bevels with a 45deg chamfer cutter (the bevel faces up and out, so there is no undercut), then the pin hole.

Options (the docstring lists both):
1. **Dowel pin** (chosen). It is a positive stop. `aicad compare` gives 94.66g and 20/20 checks.
2. **Cork pad in a 0.8mm recess** (`options/cork_pad.py`, a subclass). It is camera-agnostic but friction only. It weighs 91.27g and passes 15/16 checks. The failing check is the screw's reach: the recess lowers the seat by 0.8mm, so a 3/8in screw would stand about 5.1mm into a 5mm socket.
- A lip or ridge cannot be the stop. The plate is as long as the camera's base, so a lip would sit under the camera's body, not beside it.

Departures from a skill's convention:
- **Counterbore size:** 11mm is DIN 974-1's M6 value, used for a 1/4in screw whose head is 9.525mm. `fitting-parts` says head plus 0.4mm; the head plus a bare number is the printing rule, and `machining-parts` says DIN 974-1.
- **Bolt as a constant:** the 1/4-20 `Bolt` is declared in the file because the catalog has none. Its `clearance()` gives 6.6mm with `[fits] clearance = "0mm"`.
- **Stock and hardware as constants:** stock sizes, screw length, socket depth, pin length and minimum lever arm are module constants, not params. The design does not vary them, and `--strict` only perturbs 12 params.
- **Edge breaks:** the dovetail's bevel edges get 0.3mm, not 0.5mm, so the jaws' contact is kept.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake block marks every line given or assumed (purpose, load, twist, plain or fancy, constraints), and the assumed socket and rail numbers are flagged.
- `designing-an-object/options`: **holds**. Pin chosen against cork pad. The docstring cites `aicad compare parts/arca_plate.py --option "cork options/cork_pad.py"`: 94.66g vs 91.27g, 20/20 vs 15/16 checks, and the 0.8mm seat difference. Both options were built.
- `designing-an-object/pieces`: **holds**. One physical piece, `ArcaPlate`, process cnc and aluminium_6061 (the project default). `aicad inspect` shows it. The screw and pin are bought in, named in the bill of materials.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows:
  - `camera_seat` on `plate.side[top]`, load -z (down);
  - `clamp_seat` on `plate.side[bottom]`, load +z (up);
  - `camera_screw` as a hole-pattern port with `hardware=UNC_1_4`, no `load=`.
  - The load sits on the top face at the same interface as the screw. There is no `load-unsupported` or `load-unstated` warning.
- `designing-an-object/skills-answered`: **holds**. All four skills' items are answered in this section.
- `designing-an-object/checks-pass`: **holds**. `aicad build` gives "ok — 20 checks passed", with no warnings and no `deprecated` diagnostic. `aicad review` reports `holds checks-pass: the build is ok; 20 of 20 checks pass; no unallowed warning`.
- `designing-an-object/measured`: **holds**. All sizes are measured below: length 90, width 38, thickness 12.
- `designing-an-object/explained`: **holds**. Departures are listed under Design. The review's screw rule also holds: screw length 9.525 ≤ 5.25 (plate under the head, measured) + 5 (socket depth).
- `fitting-parts/from-mating-part`: **holds, with one departure**.
  - The screw hole is `clearance(self.screw)`, measured 6.6mm.
  - The pin hole is `fit(self.pin_d, "close")`, measured 3.01mm.
  - The counterbore is DIN 974-1's 11mm, not head plus a number (see Design). A check requires it to clear the head by 1mm or more.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector or plug.
- `fitting-parts/reach`: **holds**. There is no `opening-too-small` warning (`aicad review`: `holds reach`).
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no insert or self-tapping boss.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit. The pin hole is H7, a transition fit for an m6 dowel, stated in the "dowel's hole is H7" check.
- `fitting-parts/sliding-fit`: **not applicable, with a caveat**.
  - The rail slides into the user's tripod clamp, which is not modelled; its jaws adjust.
  - The 38mm width and the 30mm land are measured by `gap()`, so the rail can be fitted to a clamp.
  - Nothing else slides or drops in.
- `machining-parts/stock`: **holds**. The docstring names the 40 x 15 x 92mm bar. Three `gap()` checks keep the sizes within it: length 89–91, width 36–39, thickness 11.5–14.
- `machining-parts/setups`: **holds**. Two setups are named in the docstring. Setup 1 grips the long edges, with datum the bottom stock face. Setup 2 grips the end faces, with datum the bottom. No feature is cut through a clamped face. The bevels face up and out, so there is no undercut.
- `machining-parts/inside-corners`: **not applicable**. There is no pocket, slot or step in the final design, so no vertical inside corner exists. The only inside corners are the floor corners of the counterbore, which the end mill leaves.
- `machining-parts/pocket-depth`: **holds**.
  - Counterbore: 6.75mm deep × 11mm across, about 0.6 diameters.
  - Screw hole: 12mm through at 6.6mm, about 1.8 diameters.
  - Pin hole: `gap(pin_hole.bottom, top)` is held to 1.5–2.1 diameters; measured 6mm = 2 diameters.
  - All are well under 4 diameters.
- `machining-parts/walls`: **holds**.
  - `min_wall(0.8mm)` passes, and `aicad review` shows the thinnest web at 3.225mm.
  - Measured:
    - `distance(arca_plate.counterbore.wall, arca_plate.plate.side[foot_a])` = 13.5mm
    - `distance(arca_plate.counterbore.bottom, arca_plate.plate.side[top])` = 5.25mm
    - `distance(arca_plate.pin_hole.wall, arca_plate.plate.side[land_b])` = 13.495mm
    - `distance(arca_plate.pin_hole.bottom, arca_plate.plate.side[bottom])` = 6mm
    - `distance(arca_plate.counterbore.wall, arca_plate.pin_hole.wall)` = 12.995mm
    - `distance(arca_plate.screw_hole.wall, arca_plate.pin_hole.wall)` = 15.195mm
- `machining-parts/holes`: **holds**.
  - 6.6mm is the ISO 273 drill, 11mm is DIN 974-1, and 3mm is a whole millimetre.
  - Nothing is tapped: the thread is in the camera. The thread (1/4-20 UNC) is named on the port `camera_screw` (`hardware=UNC_1_4`) and in the docstring.
- `machining-parts/heads`: **holds**. `gap(counterbore.bottom, plate.side[bottom])` is held to 6.35–6.95, measured 6.75, so the 6.35mm head sits below the face. 5.25mm of plate is left under it, against 3mm or more. The `cbore_d >= head_d + 1mm` check also holds.
- `machining-parts/tolerances`: **holds**. Only the pin hole (H7) carries a fit, in the "dowel's hole is H7" check and the docstring. `[fits] close = 0.01mm` and `press = -0.015mm` are machined values, and `clearance = 0mm`. The 38mm rail width is held at the shop default.
- `machining-parts/edges`: **holds**. Every outside edge is chamfered 0.5mm (both ends, long edges, hole mouths), except the dovetail's four bevel edges at 0.3mm (a check holds that to 0.2–0.32). Checks hold the 0.5mm edge to 0.2–0.5. Seen in `arca_plate-iso.png`. There is no tapped hole.
- `machining-parts/turned`: **not applicable**. The part is milled.
- `machining-parts/standard`: **holds with a caveat**. The 38mm and 45deg dovetail are literal in the checks, from memory of Arca-Swiss (the public sources hold nothing). The 1/4-20 head size and the clearance drill follow ASME B18.3 and ISO 273.
- `reviewing-a-design/intake`: **holds**. The docstring was re-read against the user's words: 90mm long, 6061 machined, an Arca-Swiss rail, screws into the socket, does not twist. The alternative compared (cork pad) is one the words leave open. The bought parts' sizes are named: ASME B18.3 for the screw, ISO 8734 for the pin, ISO 1222 for the socket (assumed).
- `reviewing-a-design/views`: **holds**.
  - `arca_plate-iso.png`: the plate and its two holes.
  - `arca_plate-front.png`: the dovetail profile.
  - `arca_plate-front-section-xz.png`: through the counterbore and screw hole.
  - `arca_plate-front-section-xz-20mm.png`: through the pin hole.
  - `arca_plate-right-section-yz.png` and `arca_plate-iso-section-yz.png`: the screw and pin holes in one section.
  - `arca_plate-bottom.png`: the clamp side.
- `reviewing-a-design/sizes`: **holds**. Every size is measured on the model (see Measurements), with the walls between features listed under `walls` above.
- `reviewing-a-design/evidence`: **holds**.
  - Each Check item above names its evidence.
  - The screw is followed end to end: head in the 11mm counterbore (6.75 deep, below the face), through the 6.6mm hole, its tip standing 4.275mm proud (9.525 − 5.25) into the assumed 5mm socket. Nothing else is in its path.
  - The remaining check that compares params with params is the head clearance (`cbore_d >= head_d + 1mm`), but it is backed by the measured counterbore diameter.
- `reviewing-a-design/break-checks`: **holds**. `aicad build -o ...` broke each check and it failed:
  - `length=99mm`: the length checks fail.
  - `width=34mm`: the width and land checks fail.
  - `thick=10mm`: the thickness, screw-reach and pin-floor checks fail.
  - `cbore_depth=5mm`: the counterbore-depth and screw-reach checks fail.
  - `pin_hole_depth=7mm`: three pin-hole checks fail.
  - `pin_d=3.6mm`: the lever arm fails (14.895 vs 15mm).
  - `pin_pos=10mm`: the lever arm fails (5.195 vs 15mm).
  - `foot=3.5mm`: the bevel-start check fails.
  - `edge=0.8mm`, `bevel_edge=0.4mm`, `cbore_d=9.5mm`: the matching edge and head checks fail.
  - Only the three justified margins (see Warnings) cannot fail under `--strict`.
- `reviewing-a-design/objections`: **holds**, with these objections and answers:
  - **Made:** two setups, in the docstring.
  - **Installed:** the screw goes in from the clamp side through the counterbore; the pin is pressed in from the top.
  - **Used:** the clamp floor holds the plate up, the jaws hold the bevel, and the pin keys to the camera.
  - **Taken apart:** unscrew from the clamp side; the jaws release.
  - **"The camera may have no anti-rotation hole":** the pin is assumed and flagged in the docstring. The cork-pad option is the stated fallback.
  - **"The rail's wide side and numbers are from memory":** stated in the docstring and in the friction list below.
  - **"The clamp is not modelled":** the rail's width and land are measured, and the `sliding-fit` item is marked not applicable for that reason.

## Measurements

- Length (given, about 90mm): `aicad measure parts/arca_plate.py "distance(arca_plate.plate.start, arca_plate.plate.end)" --root <project>` = 90mm.
- `bbox(arca_plate)` = min (-19, -45, 0), max (19, 45, 12), size 38 x 90 x 12mm.
- Rail width (Arca standard, assumed): `distance(arca_plate.plate.side[foot_a], arca_plate.plate.side[foot_b])` = 38mm.
- Thickness: `distance(arca_plate.plate.side[bottom], arca_plate.plate.side[top])` = 12mm.
- Screw hole: `arca_plate.screw_hole.wall.diameter` = 6.6mm.
- Counterbore: `arca_plate.counterbore.wall.diameter` = 11mm, `arca_plate.counterbore.bottom.center` z = 6.75mm.
- Pin hole: `arca_plate.pin_hole.wall.diameter` = 3.01mm, floor at z = 6mm, centre at y = 20mm.
- `mass(arca_plate)` = 94.661g.

## Friction

- Wanted: `--strict` to perturb every length param. Had to write: constants instead of params for stock, hardware and the lever arm. `--strict` perturbs only 12 params and says "not perturbed: ...". Params that checks reference are favoured, so switching to literal bounds silently dropped `length` and `width` out of the perturbed set. Fix: perturb every param (or say how they are chosen), or give a `strict_params` list.
- Wanted: to compute with a measured value inside `checks()` (counterbore depth + screw length ≤ socket depth). Had to write: `gap(a, b, at_least=, at_most=)` bounds that fold the other number into the bound. `gap()` returns a check, not a number, and there is no `bbox()` or `diameter` inside checks. Fix: expose `measure(...)` values inside `checks()`.
- Wanted: readable check names. Had to write: auto-names like `gap(plate.start, plate.end)`, so two different checks share one name. Fix: a `name=` argument on `gap()` and `no_interference()`.
- Wanted: `gap()` as a clean distance. Had to write: bounds that allow for the chamfers. It is the nearest distance, so a chamfered face reads 7.018mm for a 7mm-deep hole. Fix: a note in the docs that `gap` is nearest-point.
- Wanted: a chamfer on the screw hole's mouth to survive a recess in the face. Had to write: a `screw_exit()` hook for the subclass. `Chamfer(edges_between=(top, hole.wall))` is `no-effect` when a recess takes the hole's edge. Fix: a hint in the diagnostic ("the hole now opens in recess.end").
- Wanted: an Arca-Swiss rail and a 1/4-20 screw in the catalog, or a skill or example for a camera plate or a dovetail. Had to write: a custom `Bolt` and the rail's numbers from memory. The sources are silent, and I may not use the web. Fix: a catalog entry or a `working-to-a-standard` example for the Arca-Swiss rail, a UNC bolt, and an anti-rotation pin convention.
- Wanted: to know whether `Bolt(clearances=...)` values are absolute or get `[fits] clearance` added. Had to write: a probe build and a measure (it gives 6.6mm with allowance 0). Fix: one line in `aicad catalog bolt`.
- Wanted: one counterbore rule. Had to write: DIN 974-1 from `machining-parts`. `fitting-parts` says head plus about 0.4mm, and DIN has no 1/4in entry. Fix: say which rule wins for a machined part, or a 1/4in row.
- Wanted: `aicad review` to carry evidence. It reports 30 of 32 items as "no machine form: answer it from the model". Fix: machine forms for `stock`, `edges`, `heads` and `holes` (the checks already exist).
- Wanted: the pin to be a port or a part. Had to write: a pin named in the bill of materials only. A pin hole has no `hardware=` kind. Fix: `hardware=` for a dowel size.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/arca_plate-1/project/out/arca_plate-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/arca_plate-1/project/out/arca_plate-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/arca_plate-1/project/out/arca_plate-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/arca_plate-1/project/out/arca_plate-front-section-xz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/arca_plate-1/project/out/arca_plate-front-section-xz-20mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/arca_plate-1/project/out/arca_plate-iso-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/arca_plate-1/project/out/arca_plate-right-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/arca_plate-1/project/out/compare/compare.png` (the pin against the cork-pad option)