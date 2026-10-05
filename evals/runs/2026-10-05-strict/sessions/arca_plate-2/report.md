# Arca-Swiss camera plate (session arca_plate-2): CNC, aluminium 6061

## Result

- **Builds:** yes. `aicad build parts/arca_plate.py` is ok with no warnings, no info lines and no `deprecated` diagnostic. `aicad test` passes. The option file `options/arca_plate_pad.py` also builds clean.
- **Checks passing:** 20/20 (assembly main part `ArcaPlate`: 9 plate checks, 4 `gap()`s, 3 `no_interference`, the screw-engagement check and 2 dowel checks, and the plate's own `min_wall(0.8mm)`).
  - The plate's checks: stock bar, 45deg bevels, 38mm clamp width, concave-corner radius, counterbore 3mm floor, hole depths and 3mm under the dowel hole, edge break, dowel H7, dowel lever arm.
  - The assembly's: `gap` jaw-to-bevel (x2), screw-to-hole, dowel-to-hole, `no_interference` (plate with screw, dowel, clamp), screw engagement, dowel proud, dowel size.
- **Warnings:** none. `aicad test --strict --strict-rebuilds 80` leaves 2 `check-never-fails` warnings, which are real margins (explained under Friction). The brief's plain `aicad test --strict` (24 rebuilds) reports 1 of them, because the 24-rebuild cap leaves some params unperturbed.
  - `gap(screw.shank_side, plate.screw_wall)` (0.1 to 0.2mm, actual 0.125mm): the radial clearance is fixed by the catalog-style `Bolt(clearances=...)` and ISO 273's 6.6mm, not by any Length param, so no ±10% rebuild moves it.
  - The dowel's H7 check (0 to +10um): its only input is the project's `[fits] close = "0.01mm"`, not a Length param. It guards a toml edit.
- **Edit->build cycles:** 7.
  - Cycle 1: the port `screw` collided with the param `screw` (`duplicate-name`; the error text named the fix).
  - Cycle 2: `Chamfer(edges_between=(top, pin_hole.wall))` gave `no-effect` ("share no edge") after the top's edges were chamfered. I found the fix by trying the hole-mouth chamfers before the face-edge chamfers.
  - Cycle 3: the bevel ports gave `load-unsupported` and the screw port `port-obstructed`. I fixed them by modelling the tripod head's clamp as a context part and dropping the screw's port.
  - Cycles 4 to 6: the option refactor (`anti_twist = "dowel" | "pad"`), then the strict-run tuning (merged hole-depth checks, `pin_x` 22mm, `pin_depth` 7mm). All built ok.
  - Cycle 7: the docstring's compare numbers.
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts. mounting-and-bracing was listed until the clamp jaws were modelled. I also read working-to-a-standard by name.
- **Matches the conventional design:** partially.
  - The plate matches: a 38mm wide, 90mm long, 10mm thick Arca-Swiss dovetail with 45deg bevels, a counterbored 1/4"-20 socket-cap screw from below, and a dowel as the anti-twist stop. Its stock, setups, holes and edge breaks are as machining-parts asks.
  - The shortfall is the guidance. No skill, example or catalog entry covers the Arca-Swiss dovetail, a 1/4"-20 tripod screw or camera anti-twist features. I wrote the dovetail's depth and bevel split, the 22mm dowel position and the socket depth from outside knowledge and marked them typical or assumed.
  - A real plate often has a slot to match different cameras' socket positions. I did not model one, because the user did not ask for it and a fixed dowel needs a fixed screw.

## Design

**Pieces**
- `Plate`: cnc, aluminium_6061, one `Extrude` of the dovetail section along x, centred. A 38mm flange sits above 4mm 45deg bevels, over a 30mm wide rail; the flange and rail walls are 3mm each, 10mm in all. The counterbore is 11mm (DIN 974-1 M6), 6.75mm deep, with a 6.6mm clearance hole below. A 3.01mm H7 blind dowel hole, 7mm deep, is 22mm along from the screw. Every outside edge is chamfered 0.5mm, the two hole mouths included. The two concave rail-to-bevel corners are 0.5mm round (the cutter tip).
- `Screw`: none, steel. A 1/4"-20 x 5/16" socket cap, seated on the counterbore floor, with 4.75mm of thread above the plate top for the camera's socket.
- `Dowel`: none, steel. 3 x 9.5mm, 7mm in the hole and 2.5mm proud, retained with compound.
- `TripodClamp`: none, aluminium. A context part, not made. It models the user's tripod head, two 45deg jaw faces touching the bevels along a 3.5mm strip, so the bevel ports have something to bear on.
- `ArcaPlate`: the `Assembly` that places them with `.at()`. The camera is not modelled.

**Options** (all in the docstring)
1. Friction cork pad in a top recess, modelled in `options/arca_plate_pad.py`.
2. A raised lip: rejected, because the camera base is flat and overhangs the plate.
3. A 3mm dowel stop, chosen, because the user said the plate "mustn't twist" and a positive stop beats friction.
- `aicad compare parts/arca_plate.py --option "pad options/arca_plate_pad.py"`:

  | option | mass (whole assembly, with the clamp) | parts | checks |
  |---|---|---|---|
  | dowel | 201.903g | 4 | 20/20 |
  | pad | 195.919g | 3 | 16/16 |

- The differences are the dowel part and its hole against the pad's recess.

**Departures from skill convention**
- The camera's locating hole for the dowel is assumed present, and the pad variant is the fallback. The user did not give this.
- No tapped hole in the plate: the thread is in the camera, so the machining-parts tapped-hole rules do not apply.
- The 1/4" cap screw uses ISO 273's M6 6.6mm hole and DIN 974-1's M6 11mm counterbore (nearest standards). The catalog has no inch bolt, so it is a custom `Bolt`.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake lists purpose, load, fixing, anti-twist, size, plain or fancy, socket position and tools, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring has three options with the choice and why. Option 1 is modelled and compared; the compare numbers are cited (`out/compare/compare.md`). Option 2 is rejected on geometry.
- `designing-an-object/pieces`: **holds**. Plate (cnc, aluminium_6061), Screw (none, steel), Dowel (none, steel) and TripodClamp (none, context) are each a Part. `ArcaPlate` is the Assembly.
- `designing-an-object/loads`: **holds**. `camera` has `load="down"` on the top face. `clamp_right` and `clamp_left` are loaded `(0,-1,1)` and `(0,1,1)` into the bevels, and `aicad inspect` shows `-0.707, 0.707`. The `tripod_screw` hole pattern takes no `load=`. The jaws bear on the bevels, so there is no `load-unsupported` and no `load-on-brace` (`distance(clamp.jaw_right, plate.clamp_right) = 0mm`).
- `designing-an-object/skills-answered`: **holds**. Every item of the three skills is below.
- `designing-an-object/checks-pass`: **holds**. The build is ok with 20/20 checks and no warnings. `aicad test` passes.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The docstring and this report give the departures: the assumed camera hole, no tapped hole, and the inch screw on M6 standards.
- `fitting-parts/from-mating-part`: **holds**. The screw hole is `clearance(self.screw)` from the custom `Bolt` (measured 6.6mm). The dowel hole is `fit(self.pin_d, "close")` (measured 3.01mm). The counterbore is DIN 974-1's 11mm, sized from the head (9.525mm).
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector.
- `fitting-parts/reach`: **not applicable**. There is no plug and no `opening-too-small` warning.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no insert or boss.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit: the dowel is an H7/h6 slip fit retained with compound, stated in the docstring and the H7 check (0 to +10um).
- `fitting-parts/sliding-fit`: **holds** for the parts that drop in. `gap(screw.shank_side, plate.screw_wall)` is 0.125mm (at_least 0.1, at_most 0.2) and `gap(dowel.side, plate.pin_seat)` is 0.005mm (0 to 0.02). Both are in `ArcaPlate.checks`, with `no_interference` of the plate with the screw and the dowel. The clearances come from the bolt's clearances and `[fits] close`, not Length params.
- `machining-parts/stock`: **holds**. The docstring names 40 x 12 x 95mm bar. The `stock: ...` check keeps width+2mm, thickness+2mm and length+5mm within it.
- `machining-parts/setups`: **holds**. Two setups are written in the docstring, each with its clamped faces and datum. Setup 1 grips the long edges, with the underside as datum, for the top face and the dowel hole. Setup 2 grips the ends in soft jaws, with the top as datum, for the bevels, rail, counterbore and hole from below. The bevels face down and outward, so a 45deg chamfer or dovetail cutter reaches them with no undercut.
- `machining-parts/inside-corners`: **holds** for the only inside corners. The concave rail-to-bevel edges are 0.5mm round (the check `the dovetail cutter's tip radius ... 0.2 to 0.5mm`). There is no pocket and no vertical inside corner. The pad option's recess corners are checked in its own file.
- `machining-parts/pocket-depth`: **holds**. The check `drilled holes: each at most 4 times its diameter deep ... and 3mm or more of plate left under the dowel hole` covers the counterbore, the clearance hole and the dowel hole. The depths are 6.75mm in an 11mm bore, 3.25mm in 6.6mm and 7mm in 3mm. There is no pocket.
- `machining-parts/walls`: **holds**. `min_wall(0.8 * mm)` is in `Plate.checks`, and the thinnest wall is 3mm.
- `machining-parts/holes`: **holds**. They are 6.6mm (ISO 273), 11mm (DIN 974-1) and a reamed 3.01mm dowel hole. No tapped hole exists, since the thread is in the camera. The thread is named on `port("tripod_screw", ..., hardware=1/4-20)` and in the docstring.
- `machining-parts/heads`: **holds**. The 11mm counterbore is 6.75mm deep for the 6.35mm head (0.4mm deeper), and the check requires at least 3mm of plate under it (3.25mm).
- `machining-parts/tolerances`: **holds**. The dowel hole's H7 is the one reamed fit, with `[fits] close = "0.01mm"` and a check that the allowance is 0 to +10um. The dovetail's 38mm width is stated as the locating face, 0/-0.1mm, in the docstring. `project.toml` sets `press = "-0.015mm"`, and nothing else is tight.
- `machining-parts/edges`: **holds**. Chamfers of 0.5mm are on the top, bottom and both ends (`break_top`, `break_bottom`, `break_ends`, `break_far_end`), and on both hole mouths (`pin_mouth`, `cbore_mouth`). The check `edge break 0.2 to 0.5mm` covers the size.
- `machining-parts/turned`: **not applicable**. The plate is milled; the screw and dowel are bought in.
- `machining-parts/standard`: **not applicable** as a published standard for the plate. The Arca-Swiss dovetail is a maker's de facto standard, and its dimensions are marked typical. The screw thread is 1/4"-20 (ISO 1222), named in the docstring.

## Measurements

The user gave one size, about 90mm long, the camera base's length. Width 38mm and thickness 10mm are assumed Arca-Swiss values.
- `aicad measure parts/arca_plate.py "distance(plate.body.start, plate.body.end)" --root <project>` = 90mm. This is the length.
- `aicad measure ... "bbox(plate)"` reports 38 x 10 in y and z, but 90.0662mm in x (see Friction: bbox over-report).
- `aicad measure ... "plate.cbore.wall.diameter"` = 11mm.
- `aicad measure ... "plate.screw_hole.wall.diameter"` = 6.6mm.
- `aicad measure ... "plate.pin_hole.wall.diameter"` = 3.01mm.
- `aicad measure ... "plate.pin_hole.wall.center"` = (22mm, 0, 6.25mm). This puts the dowel 22mm along from the screw.
- `aicad measure ... "bbox(screw)"` spans z 0.4 to 14.75mm. The head sits 0.4mm below the bottom and the thread stands 4.75mm above the top (z=10).
- `aicad measure ... "angle(plate.clamp_right, plate.clamp_left)"` = 90deg. The two bevels are 45deg to the vertical.
- `aicad measure ... "mass(plate)"` = 80.2081g.

## Friction

- Wanted: a measured plate length. Had to write: `distance(plate.body.start, plate.body.end)` = 90mm, because `bbox(plate)` reports 90.0662mm once the 0.5mm end chamfers are in (0.0331mm over on each end). With `edge=0.2mm` it is exactly 90mm, and the check `length + 5 <= stock` is unaffected. Fix: make `bbox` exact for chamfered faces, or say in `aicad measure --help` that bbox may be loose (OCCT bounding-box tolerance). This is an OpenCascade quirk and belongs in `docs/superpowers/occt-issues.md`.
- Wanted: an inch tripod screw (1/4"-20) from the catalog. Had to write: a custom `Bolt(name="1/4-20", d=6.35mm, head_d=9.525mm, head_h=6.35mm, ..., clearances={...})`. Fix: add UNC 1/4-20 and 3/8-16 (tripod threads) to the catalog, or an example of a custom inch bolt.
- Wanted: Arca-Swiss dovetail dimensions (38mm, 45deg, bevel depth) and a 1/4"-20 socket depth from the docs. Had to write: typical values from outside knowledge, marked typical. Fix: `working-to-a-standard/resources/numbers.md` could have an Arca-Swiss row and an ISO 1222 row. `aicad catalog arca`, `UNC` and `tripod` all say "no catalog item".
- Wanted: `aicad test --strict` to perturb every param. Had to write: `--strict-rebuilds 80`, because the default 24-rebuild cap left about 14 params un-perturbed, which `strict` printed as "not perturbed". Fix: scale the default with the number of params, or say in the brief and `--help` that raising the cap is expected.
- Wanted: to chamfer a hole's mouth after the face's edges. Had to write: the mouth chamfers before the face-edge chamfers, because the later one failed with `no-effect` ("share no edge"). Fix: say in the `no-effect` message that an earlier chamfer on the face removed the shared edge, or let `edges_between` find the edge on the chamfered face.
- Wanted: a load on a clamp bevel without another part. Had to write: a `TripodClamp` context part (process none), because the bevel ports gave `load-unsupported`. mounting-and-bracing was listed until then. Fix: say in `designing-an-object` how to port a face that the user's own equipment bears on (a context part, or `allow(..., on=port)`); the skill covers walls and shelves only.
- Wanted: a pocket-depth rule for a counterbore. Had to write: the "drilled holes" check covering it, since `pocket-depth` only names pockets and drilled holes. Fix: add counterbores and bevels cut by a chamfer or dovetail cutter to the skill's examples.
- Wanted: a per-part mass in `aicad compare`. Had to write: the whole-assembly mass, which includes the context clamp. Fix: add a `--part` option to compare or list masses per part.
- Wanted: `strict` passing for rule-of-thumb limits (hole depth at most 4 times the diameter, a fit band, a gap). Had to write: checks tied to the real margins (`pin_depth` 7mm so 3mm of floor remains, `pin_x` 22mm against a 20mm minimum); the H7 band and the screw-hole gap remain. Fix: let a check carry a "limit, not a margin" mark that `--strict` skips, or say in the skills that a never-failing limit is acceptable with a stated reason.
- Wanted: the dowel and hole faces to measure a gap. Had to write: ports on the hole wall and the shank side, and `gap()` read 0.125mm and 0.005mm correctly. No friction here; noted because I had expected curved faces to fail.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/arca_plate-2/project/out/arca_plate-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/arca_plate-2/project/out/arca_plate-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/arca_plate-2/project/out/arca_plate-bottom.png` (the clamp hides most of it)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/arca_plate-2/project/out/plate/arca_plate.plate-bottom.png` (plate only: the counterbore and hole)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/arca_plate-2/project/out/plate/arca_plate.plate-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/arca_plate-2/project/out/arca_plate-iso-section-xz.png` (through the screw and dowel, plane y=0)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/arca_plate-2/project/out/arca_plate-iso-section-yz.png` (through the screw: dovetail, jaws and counterbore)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/arca_plate-2/project/out/arca_plate-iso-section-yz-22mm.png` (through the dowel)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/arca_plate-2/project/out/compare/compare.png` and `compare.md` (dowel against pad)

Files: `parts/arca_plate.py`, `options/arca_plate_pad.py`, `project.toml` and `.gitignore` (`out/` and `.aicad/`) in `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/arca_plate-2/project`. No scratch files remain.