# Gridfinity drawer baseplates (session gridfinity_baseplate-1): FDM, PLA

## Result

- **Builds:** yes. `aicad build parts/gridfinity_baseplate.py`: "ok — 50 checks passed"; `aicad test` on the project: "ok — 1 part passed".
- **Checks passing:** 50/50. They are:
  - min_wall and a fits-the-220mm-bed check on each printed piece;
  - the card's `grid` and `sockets` rules on the four baseplates (`follows`);
  - 1.0mm to the left and right wall, and 0.3mm from each strip to the front and back wall (`gap`);
  - the seams touching (`gap`, 0mm) and `no_interference` against the drawer;
  - "a 7u bin with its lip stands under the drawer's 60mm depth".
- **Warnings:** 8 x `load-across-layers`, one on the `seat` port of each plate and strip. Each is allowed on that port (`self.allow(..., on=self.seat, reason=...)`). The seat port is the underside, which lies on the bed and carries `load="up"`, the floor's reaction. That is a compression column through the layers, not a pull, so the lint misfires (see Friction). Nothing else: no thin-wall, no potential-overhang, no exceeds-build-volume, no unused-port.
- **Edit->build cycles:** 6.
  1. The first file built, but my `-o units_x=2` test was refused (`unknown-param`). Only Length and Angle params can be overridden, and the error said so.
  2. I added the assembly. `units_x: int` was refused as a plain attribute, not a param. The error text gave the fix: a subclass.
  3. With padding cast into the baseplate, the card's `grid` and `sockets` rules failed (measured 144.7mm against 126mm), and a class attribute holding types made the assembly `uncacheable-part`. I fixed it by making the padding separate parts, with a `PLATES` dict at module level.
  4. The rewrite built clean, but `load-across-layers` fired and `mounting-and-bracing` was listed. I allowed it on each seat port.
  5. I added the seam and strip-contact checks.
  6. I made the wall-gap checks cover every piece, which removed the last `unused-port` infos, and wrote the compare numbers into the docstring.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, mounting-and-bracing, working-to-a-standard (and the `gridfinity` card's conventions).
- **Matches the conventional design:** partially.
  - **What is conventional:** the 9 x 6 unit grid split 5 + 4 by 3 + 3, padding to the walls, and a flat-floored baseplate with the card's socket profile and corner radii.
  - **Padding is separate (guidance and language):** the usual design casts the padding into the baseplate. Here the card's `grid` rule holds a baseplate to exactly its units of 42mm. A baseplate with its padding failed that rule, and its sockets measured off-centre, so I made the padding its own printed strips. That is eight printed pieces instead of four, held together by the liner.
  - **No magnets, screw holes or connectors (author):** I assumed none, since the user did not ask.

## Design

The drawer inside is 380 x 290 x 60mm. 380/42 = 9.05 units and 290/42 = 6.9 units, so the grid is 9 x 6 units (378 x 252mm), centred. The slack is 1mm each side in x. In y it is 19mm each side, taken up by a padding strip along the front and one along the back, each stopping 0.3mm (assumed) from the wall. The bed takes 5 units (210mm) but not 6 (252mm), so the 9 columns split 5 + 4 and the 6 rows 3 + 3. Every seam falls on a unit boundary, never inside a bin's foot.

Pieces (`parts/gridfinity_baseplate.py`):
- **4 x baseplate** (`Plate5x3` twice, `Plate4x3` twice), PLA, FDM.
  - Each is a 7mm slab (2mm floor + 5mm sockets).
  - Sockets are ruled `Loft` cuts of the card's `socket_profile(floor)` on `Datum.offsets` levels, one per `unit_centres()`.
  - It follows `gridfinity.baseplate(units_x, units_y)`.
  - It joins its neighbours by butting exactly at the 42mm pitch, held by the liner. It has a 0.5mm bed-face chamfer.
  - Ports: `seat` (underside, load up) and `bin_k` per socket floor (load down).
- **4 x Padding strip** (210 and 168mm long x 18.7mm x 7mm), PLA, FDM, level with the baseplate top. Each butts its baseplate's front or back edge (tacked with a drop of CA glue, held by the liner).
- **1 x GripLiner**, `process = "none"`, material `silicone`, declared in `project.toml` (1.15 g/cm3 assumed). It is a bought-in 1mm adhesive silicone sheet, 378 x 289.4mm, under all eight pieces. The pieces stick to it and it grips the drawer floor, which is what stops sliding in x and holds the seams closed.
- **1 x Drawer**, `process = "none"`, steel, a context part only (not made), used for the gap and interference checks.

Options considered:
1. Four baseplates and four strips (chosen).
2. Six baseplates and six strips (`options/thirds.py`, kept out of `parts/`).
   - `aicad compare`: 10 parts against 14 (drawer and liner included), so 8 printed pieces against 12. 46 checks against 65. Mass 20375.9g against 20375.8g (mostly the steel drawer).
   - It only adds four pieces and four seams: the 210mm piece already fits the 220mm bed.
3. One baseplate with padding cast in. It fails the card's `grid` rule (144.7mm against 126mm), so no.

Not sliding, three things together:
- (a) The padding closes y to 0.3mm each side, measured.
- (b) The liner takes up the 1mm each side in x and grips.
- (c) No screws or magnets: the user did not ask, and the drawer is not ours to drill. Screws and magnets are the card's optional conventions.

Departures from convention:
- Padding is separate parts (see Result).
- Seat loads on printed parts are allowed past the `load-across-layers` lint (see Friction).
- A bin's 7u + lip height fits: 1 (liner) + 2 (floor) + 53.4 (card `total`) = 56.4mm, against the 60mm drawer.

Printing: each piece prints on its underside, flat on the bed, sockets up. The sockets' 45deg steps narrow downward, so there is no overhang.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake block lists purpose, what it holds, plain or fancy and constraints, each marked given or assumed (lines 4-12 of `parts/gridfinity_baseplate.py`).
- `designing-an-object/options`: **holds**. The docstring lists three options, the chosen one and why. Both structures are modelled (`parts/gridfinity_baseplate.py` and `options/thirds.py`). The why cites `aicad compare parts/gridfinity_baseplate.py --option "thirds options/thirds.py"`: 10 against 14 parts, 46 against 65 checks, mass 20375.9g against 20375.8g. Its sheet is `out/compare/compare.md`.
- `designing-an-object/pieces`: **holds**. One Part per physical piece: `Plate5x3`, `Plate4x3`, `Padding`, `GripLiner`, `Drawer`. Each has a process and material (fdm/pla from the project; liner none/silicone; drawer none/steel). The `DrawerBaseplates` Assembly places them with `joint()`.
- `designing-an-object/loads`: **holds**.
  - Plate and strip `seat` ports: load up. Plate `bin_k` ports: load down. Liner `top` down and `bottom` up. Drawer `floor` down.
  - `aicad inspect parts/gridfinity_baseplate.py plate_0_0` shows `seat ... load +z (up)` and `bin_0 ... load -z (down)`.
  - There is no `load-unsupported` warning.
  - The only load lint is `load-across-layers` on the seats, allowed with a reason (see Friction).
- `designing-an-object/skills-answered`: **holds**. This section answers every item of every skill the build lists.
- `designing-an-object/checks-pass`: **holds**. 50/50 pass, and the build is ok. The only warnings are the 8 `load-across-layers`, each allowed narrowly on its seat port with a reason.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See Design: departures from convention.
- `designing-for-fdm/orientation`: **holds**. The docstring's Orientation paragraph says the underside is on the bed (flat face, no support), and the parts are modelled that way up, sockets up.
- `designing-for-fdm/layers`: **holds, with 8 allowed warnings**. The pieces do not bend, hook or flex. The loads are compression onto the bed face. The build shows 8 `load-across-layers` warnings, each allowed on its seat port because it is a compression column (docstring and Friction).
- `designing-for-fdm/bed-face`: **holds**. The underside is one flat rectangle (a plate 210 x 126mm; a strip 210 x 18.7mm) and no feature reaches below it. `bbox(plate_0_0)` starts at the underside's z (13mm in the assembly) and `plate_0_0.body.start.center` is (-84, -63, 13). The sockets are cut only from the top, with a 2mm floor.
- `designing-for-fdm/overhangs`: **holds**. There is no `potential-overhang` warning and no `allow()` for it. The socket profile's steps are 45deg and narrow downward (card `print` convention).
- `designing-for-fdm/round-tops`: **not applicable**. There are no holes or round undersides; the sockets are open to the top.
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof anywhere.
- `designing-for-fdm/walls`: **holds**. `min_wall` passes on every piece and there is no thin-wall warning. The edge ridge is 2.15mm and the ridge between sockets 4.3mm at the upright. The `check` "the ridge between two sockets (2 x the card's socket_top) is at least 1.2mm" passes.
- `designing-for-fdm/hollow`: **holds**. The sockets are cuts from the top (ruled Loft `cut=True`) over a solid 2mm floor, not a Shell. The socket floor is 5mm below the top: `plate_0_0.bin_0.center` z = 15, top z = 20 (`body.end.center`).
- `designing-for-fdm/corners`: **holds**. Socket corners are the card's radii: 4mm at the top, 1.85mm on the upright, 1.15mm at the bottom. The floor area is 1316.55mm2 (the 36.3mm square with 1.15mm radii, as computed).
- `designing-for-fdm/flex`: **not applicable**. There is no flexing feature.
- `designing-for-fdm/bed-chamfer`: **holds**. `Chamfer(0.5*mm, edges_of=self.body.start)` on every plate and strip (line `self.bed_edge`); the 0.5mm bevel shows in `out/drawer_baseplates.plate_1_0-front-section-xz-m63mm.png`.
- `designing-for-fdm/standard`: **holds**. Every socket dimension comes from the `gridfinity` card, and its `grid` and `sockets` rules pass on all four plates (see `working-to-a-standard`).
- `mounting-and-bracing/load-stated`: **holds**. The ports named above state their loads in the part's own axes, pointing into the face. A bin's weight is `down` on the socket floor, and the floor and liner push `up` into the underside. No `load-unsupported`. The `inspect` output lists each.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. There is no bracket, hook or arm.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no brace.
- `mounting-and-bracing/arm-length`: **not applicable**. There is no shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. Nothing is wall-mounted; the pieces stand in a drawer, on a liner.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. There is no shelf.
- `mounting-and-bracing/hanging`: **not applicable**. Nothing is hung on a wall.
- `mounting-and-bracing/print-orientation`: **holds, with 8 allowed warnings**. The parts print flat on their loaded underside; the load is compression onto the bed face. The lint fires 8 times anyway and is allowed per seat with that reason.
- `working-to-a-standard/named`: **holds**. The docstring's "The standard" paragraph names Gridfinity, a baseplate of units x 42mm with no gap and sockets 5mm deep (drawing Baseplate Profile), followed through `gridfinity.baseplate(units_x, units_y)`, 5 x 3 and 4 x 3 units.
- `working-to-a-standard/constants`: **holds**. `GRID = 42 * mm  # Gridfinity: the pitch of the grid (card gridfinity, grid)`. The socket values are read from the card with their sources (`spec.socket_profile`, `spec.socket_depth`, `spec.socket_top`). My own numbers are marked assumed in the docstring and on their lines: `FLOOR`, `LINER`, `SIDE_GAP`, `BIN_UNITS`.
- `working-to-a-standard/every-dimension`: **holds**. The profile, the corner radii (R4, R1.85, R1.15), the 0.35mm seat, the steps and the pitch all come from `spec.socket_profile(FLOOR)`. The `sockets` rule passes: "15 sockets, each on its profile, on a floor 2mm thick" (5 x 3) and 12 for 4 x 3. `plate_0_0.bin_0.area = 1316.55mm2` equals the card's section: 36.3mm square, R1.15, = 1316.55.
- `working-to-a-standard/type`: **not applicable**. Gridfinity baseplates have no types or classes (the plain, floor-ed baseplate is named in Intake).
- `working-to-a-standard/mating-side`: **holds**. The bin's 0.5mm gap to the socket is already in the standard, and none is added. The printer allowance goes on the drawer side: the strips stop 0.3mm short of the walls (`SIDE_GAP`), and the grid's x slack is 1mm each side.
- `working-to-a-standard/pattern`: **not applicable**. There is no hole pattern. The sockets sit on the 42mm grid: `plate_0_0.bin_0.center = (-168, -105, 15)` and `bin_1.center = (-168, -63, 15)`, a 42mm pitch.
- `working-to-a-standard/measured`: **holds**. See Measurements: socket depth 5mm, pitch 42mm, floor area 1316.55mm2, plates 210 x 126 and 168 x 126.
- `working-to-a-standard/thin-feature`: **not applicable**. A baseplate has no thin feature. The stacking lip belongs to bins. The ridge is 2.15mm at the edge and 4.3mm between sockets at the upright (>= min_wall, with a `check`). Only the 45deg lead-in meets at a point at the very top, and the build reports no thin-wall.
- `gridfinity/magnets` (card convention): **not applicable, by choice**. Magnets are optional. None are used, as the user did not ask and the plates are held by the liner. The 2mm floor is thick enough to take pockets later: they would sit under each socket on a 26mm square, `spec.magnet_points()`.
- `gridfinity/print` (card convention): **holds**. The pieces print on their underside with no supports. The socket's 45deg steps are within the overhang limit (no `potential-overhang`), and the section render `out/drawer_baseplates.plate_1_0-front-section-xz-m63mm.png` shows it.

## Measurements

Run from the project root with `aicad measure parts/gridfinity_baseplate.py "<expr>"`.
- **Drawer inside 380 x 290 x 60:** `bbox(drawer.inside)` gives size (380, 290, 60)mm.
- **Fills the drawer:** `bbox(liner)` gives 378 x 289.4mm. The grid is 9 x 6 units = 378 x 252mm, so 99.5% of the width and 100% of the depth (less the 0.6mm of side gap).
- **Piece sizes, all under the 220mm bed:**
  - `bbox(plate_0_0)` 210 x 126 x 7mm; `bbox(plate_1_0)` 168 x 126 x 7mm; `bbox(plate_0_1)` 210 x 126 x 7mm.
  - `bbox(strip_front_0)` 210 x 18.7 x 7mm; `bbox(strip_front_1)` 168 x 18.7 x 7mm; `bbox(strip_back_0)` 210 x 18.7 x 7mm.
  - The largest footprint is 210mm (x) by 126mm (y) for a plate, or 210 x 18.7mm for a strip.
- **Non-slip, snug fit:**
  - `distance(strip_front_0.edge_front, drawer.wall_front)` = 0.3mm.
  - `distance(strip_back_1.edge_back, drawer.wall_back)` = 0.3mm.
  - `distance(plate_0_0.edge_left, drawer.wall_left)` = 1mm.
  - `distance(plate_1_0.edge_right, drawer.wall_right)` = 1mm.
  - The 1mm each side in x is held by the liner. The 0.3mm in y is the padding.
- **Seams:** `distance(plate_0_0.edge_right, plate_1_0.edge_left)` = 0mm. The seam checks pass for every neighbour and every strip.
- **Socket:**
  - Depth: `bbox(plate_0_0.socket_0)` is 42 x 42 x 5mm; `plate_0_0.bin_0.center` z = 15 and the top z = 20, so 5mm deep.
  - Floor area: `plate_0_0.bin_0.area` = 1316.55mm2.
  - Pitch: 42mm.
- **Height:** liner 1 + floor 2 + 7u bin with lip 53.4 = 56.4mm, against the 60mm depth (check "a 7u bin with its stacking lip stands under the drawer's 60mm depth (given)").
- **Mass:** `mass(plate_0_0)` 92.45g, `mass(plate_1_0)` 73.95g, `mass(strip_front_0)` 34.02g, `mass(strip_front_1)` 27.21g, `mass(liner)` 125.8g.

## Friction

- Wanted: pad a baseplate with solid margin where the grid does not fill the space, the usual way, in one printed piece that still follows `gridfinity.baseplate`. Had to write: a pure baseplate for each piece and a separate printed `Padding` strip beside it (8 printed pieces instead of 4), held by the liner. Fix: let `follows()` take a padded baseplate, for example a `padding=` on the spec or a `grid` rule that allows extra material outside the units, with the unit centres still placed correctly. The `sockets` rule also reads unit centres from the plate's own centre and failed for off-centre sockets.
- Wanted: state `load="up"` on the underside of a plate that rests on a liner and prints on that face (the `decisions.md` rule), with no lint. Had to write: 8 x `allow("load-across-layers", on=self.seat, reason=...)`. Fix: let `load-across-layers` treat an "up" load on the bed face as a compression column, which it already does for loads pressing toward the bed. This lint also puts `mounting-and-bracing` in the build's list for a baseplate, where all of its items are not applicable.
- Wanted: a drawer as a context part in a wood material. Had to write: steel, because pine with `process = "none"` made the build list `making-joints`, all of whose items are not applicable. Fix: a way to mark a part as context so it adds no skills.
- Wanted: to read the card's helpers from `aicad card gridfinity`. The card output names `socket_profile()` and `unit_centres()` only in prose (README and the skill's resources), with no signatures and no `floor` argument. Had to write: a short probe script in my project that called `dir()`, `help()` and `print()` on the spec (public API only; I deleted it). Fix: list each helper's signature and return shape in `aicad card NAME`. One more gap: the 0.5mm overshoot sections are in the returned profile and are not described.
- Wanted: `units_x`/`units_y` as params, or a class factory. Had to write: `Plate5x3`, `Plate4x3` and `Plate3x3` subclasses with plain class attributes, and a module-level dict, since a class attribute holding types made the assembly `uncacheable-part`. Fix: allow an int param, or say in the README that `-o` overrides only Length/Angle params and structural choices are subclasses (the error text did say it, once).
- Wanted: a faster build. 15 ruled-loft cuts per plate take about 40 to 57s a build, and 33 to 37s a render. Fix: a repeated cut pattern (one `Loft` with `at_each`; the README says a Loft takes none), or a cached cut.
- Minor: `aicad measure` of `plate_0_0.spec.width` gave `unknown-path`, and `bin_0.bbox` gave `not-measurable` for a face set; the message correctly pointed to `.area` and `.center`. `aicad compare`'s size column reports the drawer's outer size (404 x 314 x 72), not the printed pieces'.
- Process note: I wrote one JSON file to `/tmp` while parsing a build reply (`/tmp/x.json`) and deleted it straight away. It is not in my session directory, but it was outside the brief's write scope.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/gridfinity_baseplate-1/project/out/drawer_baseplates-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/gridfinity_baseplate-1/project/out/drawer_baseplates-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/gridfinity_baseplate-1/project/out/drawer_baseplates-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/gridfinity_baseplate-1/project/out/drawer_baseplates-front-section-xz-m63mm.png` (through the x seam, the walls' gaps and the socket profile)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/gridfinity_baseplate-1/project/out/drawer_baseplates-right-section-yz.png` (through the strips, the 0.3mm wall gaps and the row seam)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/gridfinity_baseplate-1/project/out/drawer_baseplates.plate_1_0-front-section-xz-m63mm.png` (one 4 x 3 plate's sockets, zoomed)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-06-cards/sessions/gridfinity_baseplate-1/project/out/compare/compare.png` and `compare.md` (the two options)