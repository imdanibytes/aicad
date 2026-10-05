# Arca-Swiss camera plate (session arca_plate-1): cnc, aluminium 6061

## Result

- **Builds:** yes. `bin/aicad build parts/arca_plate.py --root .../project` reports "ok — 20 checks passed", no error, no `deprecated`, no lint warning. `aicad test .../project` passes ("ok — 1 part passed").
- **Checks passing:** 20/20. They are the plate's `min_wall`, the dovetail (38mm, 45deg, 4mm bevel), the stock, the counterbore and screw hole (depths, 3mm under the head, standard drill), the H7 dowel hole and its webs, and the pin's locating position. The assembly adds `no_interference`, two `gap()` checks on the pin (its H7 fit, and its protrusion) and the bearing check.
- **Warnings:** none in the build. `aicad test --strict` gives 8 `check-never-fails` warnings (8 of 18 checks never fail, 24 rebuilds). Each is a limit the design clears by a wide margin, or a value built from the project:
  - Rule limits with headroom:
    - the counterbore sits on a 30mm flat with 9.5mm each side, against the 3mm rule;
    - the counterbore is 6.75mm deep against a limit of 44mm;
    - the screw hole is 3.25mm long against a limit of 26mm;
    - the pin hole is 10mm deep against a limit of 12mm (3.3 times its diameter, limit 4; a ±10% change alone never breaks it);
    - the webs around the pin hole are 18mm against 3mm.
  - Built from the project's own numbers:
    - the 6.6mm screw hole is the project's `[fits] clearance = "0mm"` on the ISO 273 value;
    - the H7 dowel hole is `fit(pin_d, "close")` from `[fits] close = "0.01mm"`, so it is H7 for any pin diameter. These checks guard an edit to project.toml, which `--strict` does not perturb.
  - Assumed load:
    - the pin's bearing check is 13N/mm2 against 100N/mm2 for an assumed 2kg camera twisting at 100mm. It fails only if the pin protrudes under about 0.3mm.
  - I did not tighten these, because the limit is the rule. Tightening them would invent a limit the sources do not give.
  - I did tighten two checks `--strict` showed were loose: the bevel check (now 3.7 to 4.3mm) and the pin position (now equal to the camera's 25mm hole, which fails at ±10%).
- **Edit->build cycles:** 9 (2 failures).
  - Failure 1: `Chamfer(edges_of=[list of faces])` gave `bad-feature-args`, since it takes one face. I fixed it by drawing the long edges' chamfers into the profile with a helper and chamfering each end face and hole mouth separately.
  - Failure 2: `TypeError: Quantity ** int` in my helper. I fixed it by dividing by `mm` to get plain numbers.
  - One mistake no build reported: the two clamp-bevel ports had their loads swapped, because the profile's u runs along -x. I found it by measuring a bevel's normal (`...side[bevel_plus_x].normal = (0.707, 0, -0.707)`). The load then ran across the face (90deg), which is a gap in the load-on-brace lint's 10-80 / 100+ deg bands. The build also listed `mounting-and-bracing` because of it, and that listing disappeared once the loads were right.
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts. I also read `working-to-a-standard` and `mounting-and-bracing`; the build does not list `mounting-and-bracing` now.
- **Matches the conventional design:** partially.
  - Matches: a 38mm dovetail with 45deg bevels, 10mm thick, 90mm long, a counterbored 1/4-20 hole at the centre, and an anti-twist pin. Every outside edge is broken.
  - Differs, author: real plates usually have a slotted screw hole so the camera can be balanced, and a captive D-ring screw. I chose a fixed hole and a cap screw.
  - Differs, author: the pin only works if the camera has a locating hole 25mm from its socket. I assumed that, marked it assumed in the docstring, and kept a friction-pad option for cameras without one.
  - Differs, guidance: the skills hold no Arca-Swiss numbers (38mm, 45deg, bevel height, plate thickness). I typed them as typical values, from memory of the makers' drawings.
  - Differs, language: aicad has no threads or tolerances (named, not modelled), and no way to put a camera or a clamp in as a context part to check the dovetail by `gap()`.

## Design

- **Plate** (cnc, aluminium_6061): one `Extrude` of a dovetail profile along y, 38 x 90 x 10mm.
  - It narrows by 45deg bevels, 4mm high, to a 30mm underside.
  - The underside has an 11mm counterbore, 6.75mm deep, and a 6.6mm screw hole through, at the plate's centre.
  - It has an H7 dowel hole (3.010mm) 25mm along.
  - Every edge has a 0.5mm break.
  - It joins the camera on its top face (port `camera`, load down), and the clamp on its two bevels (ports `clamp_plus_x` and `clamp_minus_x`, loads square into the bevels).
- **Pin** (process none, material steel, defined in project.toml): a 3 x 12mm dowel, ISO 2338 m6, pressed into the plate from below (hole 3.010mm, pin 3mm) until flush with the underside. It stands 2mm above the top face, in the camera's locating hole.
- **Assembly `ArcaPlate`:** places the pin with `.at(0, 25, 0)`.
- **Bought in, named in the docstring:** a 1/4-20 UNC cap screw, and the 100 x 40 x 10mm flat bar. The screw is modelled by its holes from a custom `Bolt` (`UNC_1_4`).
- **Options (`aicad compare parts/arca_plate.py options/arca_plate_slot.py`):**

| | Option 1 (chosen) | Option 2 (`options/arca_plate_slot.py`) |
|---|---|---|
| structure | fixed hole + steel dowel pin | 20mm screw slot + 1.5mm cork pad, no pin |
| parts | 2 | 2 |
| size | 38 x 90 x 12mm | 38 x 90 x 11.5mm |
| mass | 86.7g | 82.3g |
| checks | 20/20 | 8/8 |
| lints | none | 2 `unused-port` infos |

  - Option 1 is chosen because the pin bears on the camera hole's wall and not on friction. The user said the camera must not twist.
  - Option 2 holds by friction alone, but it needs no hole in the camera and lets the camera slide to balance.
  - An L-plate with a lip was considered and not modelled: it is camera-specific, and the user asked for the length of the base.
- **Departures from skills:**
  - The Arca values are typical and not from a table, as above.
  - The counterbore is DIN 974-1's M6 size (11mm) for a 1/4" head, the nearest to 9.5mm.
  - `fit(3mm, "close")` is used for the dowel hole, which is H7.
  - Machining: one setup, with the top face on parallels as datum and the vice on the 5mm bar margins. The bevels are cut from the underside with a chamfer cutter, which is not an undercut.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's "Intake:" lists purpose, load, twist, length, finish, process, dovetail, thickness, fixings and camera base, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists 3 options and the chosen one with its why, and cites `aicad compare` (86.7g/12mm/20 checks vs 82.3g/11.5mm/8 checks; pin and pad differ). Both structures are modelled, the second in `options/arca_plate_slot.py`.
- `designing-an-object/pieces`: **holds**. Plate (cnc, aluminium_6061) and Pin (process "none", steel) are one Part each; `ArcaPlate(Assembly)` places the pin. `inspect` shows the processes and materials.
- `designing-an-object/loads`: **holds**.
  - `inspect`: `camera -> side[top] load -z (down)`, `clamp_plus_x load (-0.707, 0, 0.707)`, `clamp_minus_x load (0.707, 0, 0.707)`.
  - The build shows no `load-unsupported` and no `load-on-brace`.
  - The screw hole is a hardware pattern port with no load; the load at that interface is on the `camera` face port beside it.
- `designing-an-object/skills-answered`: **holds**. Every item of the three listed skills is answered below.
- `designing-an-object/checks-pass`: **holds**. The build is ok, 20 of 20 checks pass, and there is no warning.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See Design and the docstring's options and machining paragraphs.
- `fitting-parts/from-mating-part`: **holds**. The screw hole is `clearance(self.bolt)` (6.6mm), the dowel hole is `fit(self.pin_d, "close")` (3.01mm), and the counterbore is sized from the head (11mm for 9.5mm across). No bare round number sizes a hole. See `Plate.fixings`.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector or plug.
- `fitting-parts/reach`: **not applicable**. No plug, so no `opening-too-small` can arise (none in the build).
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no heat-set insert or self-tapping boss.
- `fitting-parts/press-stated`: **holds**. The pin's fit is stated in the check "the dowel hole is H7: 0 to +12um over the pin's 3mm". The docstring gives H7/m6 as a transition to light-press fit (hole 3.000 to 3.010mm, pin 3.002 to 3.008mm). `measure distance(arca_plate.plate.pin_wall, arca_plate.pin.side) = 0.005mm`.
- `fitting-parts/sliding-fit`: **holds**, for the one part that drops in, the pin.
  - Its clearance is a param (`pin_d`, with `[fits] close`).
  - The assembly's `gap(self.plate.pin_wall, self.pin.side, at_least=0, at_most=12um)` gives 0.005mm.
  - `no_interference(self.plate, self.pin)` passes.
- `machining-parts/stock`: **holds**. The docstring names the 100 x 40 x 10mm 6061 bar. The check "the part is cut from 100 x 40 x 10mm bar: 5mm vice margins..." keeps the sizes within it, and "the thickness is a stock flat-bar size" passes.
- `machining-parts/setups`: **holds**. One setup, in the docstring: top face down on parallels as datum, vice on the bar's 100mm ends, everything cut from the underside. The bevels are a chamfer cutter's open slope, so there is no undercut (section render `out/arca_plate-front-section-xz.png`).
- `machining-parts/inside-corners`: **not applicable**. There is no pocket, slot or step with a vertical inside corner. The counterbore is round and the dovetail is a chamfer.
- `machining-parts/pocket-depth`: **holds**. The checks "the counterbore is at most 4 times its width deep", "the screw hole is at most 4 times its diameter long" and "the dowel hole is at most 4 times its diameter deep" pass. Counterbore: `measure counterbore.bottom.center` gives z = 6.75mm, in an 11mm bore. Screw hole: 3.25mm long. Pin hole: 10mm through, 3.3 times its diameter.
- `machining-parts/walls`: **holds**. `min_wall(0.8 * mm)` is in `Plate.checks`, and it passes.
- `machining-parts/holes`: **holds**. 6.6mm is the ISO 273 medium clearance (`measure screw_hole.wall.diameter = 6.6mm`, checked in "the screw hole clears the 1/4 screw..."), and 11mm and 3mm are whole millimetres. There is no tapped hole, because the thread is in the camera. The thread is named as 1/4-20 UNC on the port `screw` (`hardware=UNC_1_4`) and in the docstring.
- `machining-parts/heads`: **holds**. The counterbore is 11mm (DIN 974-1's M6) for the 9.5mm head, 0.4mm deeper than the 6.35mm head, leaving 3.25mm under it. The check "3mm or more of plate stays under the screw head" passes. Render: `out/arca_plate-front-section-xz.png`.
- `machining-parts/tolerances`: **holds**. The only fit is the H7 dowel hole (check "the dowel hole is H7...", docstring). `[fits]` in project.toml is `clearance = "0mm"`, `press = "-0.015mm"`, `close = "0.01mm"`. Everything else is at the shop default.
- `machining-parts/edges`: **holds**. A 0.5mm break is on every longitudinal edge, drawn into the profile by `broken()` (top, underside, both bevels' creases). `Chamfer(edge, edges_of=self.plate.start)` and `.end` break the end faces' edges and vertical corners, and four mouth chamfers break the holes' edges. There is no tapped hole. Render: `out/arca_plate-from+x-y-z`-style views were checked before the final render; the final set is `out/arca_plate-bottom.png` and `out/arca_plate-iso.png`.
- `machining-parts/turned`: **not applicable**. The plate is a milled prismatic part.
- `machining-parts/standard`: **holds**, with a caveat. The Arca-Swiss dovetail is a trade standard, not a published one. The docstring names it. The 38mm and 45deg are constants (`ARCA_WIDTH`, `ARCA_ANGLE`) marked typical with their source, and the skills' sources hold no table for it. The 4mm bevel is the plate's own typical value. `measure` confirms the sizes.

## Measurements

- Length 90mm and width 38mm, thickness 10mm: `bin/aicad measure parts/arca_plate.py "bbox(arca_plate.plate)" --root .../project` gives size (38mm, 90mm, 10mm).
- The user's "about 90mm, the length of the base" is met exactly: 90mm.
- Dovetail:
  - `angle(arca_plate.plate.plate.side[bevel_plus_x], arca_plate.plate.plate.side[bottom])` = 45deg.
  - `distance(...side[flank_minus_x], ...side[flank_plus_x])` = 38mm.
  - The bevels meet at 90deg: `angle(...side[bevel_minus_x], ...side[bevel_plus_x])` = 90deg.
- Screw hole: `arca_plate.plate.screw_hole.wall.diameter` = 6.6mm; counterbore `...counterbore.wall.diameter` = 11mm; both centred (`wall.center` x = 0, y = 0).
- Pin hole: `...pin_hole.wall.diameter` = 3.01mm, centre (0, 25, 5)mm. The pin: `bbox(arca_plate.pin)` is 3 x 3 x 12mm at y = 25.
- Pin fit and protrusion: `distance(arca_plate.plate.pin_wall, arca_plate.pin.side)` = 0.005mm. `distance(arca_plate.pin.tip, arca_plate.plate.camera)` = 2.06mm, which is the 2mm protrusion plus the top mouth chamfer.
- Mass: `mass(arca_plate.plate)` = 85.99g, `mass(arca_plate.pin)` = 0.67g.

## Friction

- Wanted: a 1/4-20 UNC bolt from the catalog. Had to write: a custom `Bolt(name="UNC_1_4", ...)` with `clearances=`. Fix: inch sizes (1/4-20, 3/8-16) in the catalog. This matters for camera and tripod work, and `aicad catalog "1/4"` and `aicad catalog UNC` found nothing.
- Wanted: `aicad catalog QUERY` to list only matches. Had to write: nothing; every query, matching or not, also prints "your own: Bolt(name="M2"...)" and "your own: Insert(name="M2_HEATSET"...)" lines. Fix: drop those stray example lines. Also `catalog M6` says "no match" although M6 clearances appear in the skills' text, so the catalog stops at M5.
- Wanted: the Arca-Swiss dovetail's sizes (38mm, 45deg, bevel height, plate thickness, jaw lip). Had to write: typical values from memory, marked typical. Fix: `working-to-a-standard`'s `resources/numbers.md` has no table for camera-trade or trade standards. A line on how to mark an unpublished de facto standard would help.
- Wanted: a chamfered corner in a `Sketch.path` (only `.fillet(r)` exists). Had to write: a 20-line helper `broken()`. Fix: a `.chamfer(d)` step on the path.
- Wanted: one `Chamfer` on several faces' edges (every outside edge of a part). Had to write: a chamfer in the profile plus separate `Chamfer` features per face, 6 in all. `edges_of=[faces]` gives `bad-feature-args`. Fix: accept a list, or add an "all outside edges" selector.
- Wanted: arithmetic on lengths, such as a hypotenuse or a tangent of an `Angle`. Had to write: `/ mm` and `/ deg` to get plain floats, because `Quantity ** 2` raises a `TypeError`. Fix: document this in the README, or support `**`, `math.tan` and `hypot` on quantities.
- Wanted: a profile on a datum whose side keys match world sides. Had to write: names by `plus_x`/`minus_x`, because `Datum.frame(normal="+y")` has u = -x, so a key "right" lay at -x. I only found my swapped load directions by measuring a normal. Fix: `load-on-brace` could also warn at 80 to 100deg when the load runs along a face that is the only bearing face (a wall plate excepted), or the build could say which axis a keyed face faces. No lint caught my swapped load (it ran exactly 90deg across the face); only the extra skill listing hinted at it.
- Wanted: a camera and a tripod clamp as context parts, to check the dovetail by `gap()` against the jaw's lip. Had to write: a check against the 38mm and 45deg constants only. Fix: a documented pattern for a context part that is not made (no process or material needed), or a dovetail helper.
- Wanted: to know which materials are built in. Had to write: `[materials.steel]` and `[materials.cork]` in project.toml. Fix: list the built-in materials in `aicad --help` or the README (I did not find a list, and `aicad catalog` does not show them).
- Wanted: `.diameter` on a `Holes` feature (`screw_hole.diameter`). Had to write: `screw_hole.wall.diameter`. The error message named the right faces, so this was cheap; the skills show `plate.mount_holes.wall.diameter`.
- Wanted: `check-never-fails` to know which numbers come from `[fits]`. Had to write: no change; 2 of the 8 warnings are checks on `[fits]` values (clearance, close) that `--strict` does not perturb. Fix: `--strict` could also perturb `[fits]` values, or exempt checks built from them.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/arca_plate-1/project/out/arca_plate-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/arca_plate-1/project/out/arca_plate-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/arca_plate-1/project/out/arca_plate-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/arca_plate-1/project/out/arca_plate-front-section-xz.png` (section through the screw: counterbore, hole and bevels)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/arca_plate-1/project/out/arca_plate-front-section-xz-25mm.png` (section through the pin and its H7 hole)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/arca_plate-1/project/out/arca_plate-right-section-yz.png` (lengthwise section: screw and pin)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/arca_plate-1/project/out/compare/compare.png` and `compare.md` (the two options)

Files: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/arca_plate-1/project/parts/arca_plate.py`, `.../project/options/arca_plate_slot.py`, `.../project/project.toml`, `.../project/.gitignore`.