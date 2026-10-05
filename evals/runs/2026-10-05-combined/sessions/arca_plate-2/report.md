# Arca-Swiss camera plate (session arca_plate-2): CNC, aluminium 6061

## Result

- **Builds:** yes. No errors and no deprecated diagnostic. `aicad test` passes.
- **Checks passing:** 15/15 (`min_wall(0.8mm)` plus 14 `gap()` and `check()` items on stock, dovetail, screw reach, counterbore, pocket and hole depths, and the stop lip).
- **Warnings:** none in the build or in `aicad test`. `aicad test --strict` gives 4 `check-never-fails` warnings, kept on purpose:
  - `face pocket: depth at most 4 times its width (typical)`: 3mm against a 124mm limit. The rule is stated because the skill asks for it. The 15mm bar means no edit of the sizes can reach it. It does fail at `-o lip_h=130mm`.
  - `counterbore: depth at most 4 times its diameter (typical)`: 4.4mm against 44mm. Same reason.
  - `gap(lip.top, plate.side[top])` (the stop is 2 to 4mm proud): the lip is 3mm, mid-band, so ±10% stays inside it. It fails at `-o lip_h=5mm`.
  - `gap(lip.back, lip.front)` (lip width equals neck width): a construction guard. Lip and neck come from the same width and bevel, so no `-o` can break it.
  
  These reasons are also in the part's docstring.
- **Edit->build cycles:** about 18 part-file edits. The failures and their fixes:
  - A `bad-port` error: a slot (an `Extrude`) cannot take `hardware=`. Found from the build error. I switched to a round counterbored hole (`Holes`).
  - `port-obstructed` on the camera face, because of the lip. I moved the camera port to a `Datum.offset` at the plate's top.
  - `Chamfer(edges_of=[list])` raised `bad-feature-args`. I used one `Chamfer` per face.
  - A `load-on-brace` warning from an overhang under the lip. Found by reading the warning. I built the lip before the end chamfers.
  - `gap` needs `at_least` or `at_most`. Found from the build error.
  - The screw hole came out 3mm off centre, because the bottom face's `u` runs -x. Found with `measure hole.wall.center`.
  - `measure` cannot parse `side[land+]`. I renamed the keys to `land_r` and so on.
  - Strict-test warnings, reduced from 8 to 4 by adding a `cbore_h` param and a fixed-constant neck check, and dropping tautological checks.
  - `-o length=100mm` fails with a `feature-failed` chamfer instead of the check. I used `length=95mm` to see the stock check fail.
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts, mounting-and-bracing, reviewing-a-design.
- **Matches the conventional design:** partially.
  - **Language:** a slot cannot carry `hardware=` (only a `Holes` feature can). So the common adjustable slot became a hole, and the lip fixes the plate's position instead. There is also no threads or clamp-jaw part, so the jaws are not modelled and their loads sit on the bevel faces.
  - **Guidance:** nothing in the sources gives Arca-Swiss numbers. The catalog has no entry, no skill has a table, and there is no 1/4-20 bolt. The 38mm width, 45° bevels, 3.5mm bevel height, 1.5mm land, 12mm thickness and 1/4-20 head size are my typical values, marked assumed. The wide side of the dovetail faces the clamp, from my own reasoning about the jaws.
  - **Author:** the anti-twist stop is a lip against the camera base's end face. A scorer may expect an anti-twist pin or a slot. The camera face is exactly 90mm, so the plate is 93mm over all.

## Design

- **Pieces:** one `Part`, `ArcaPlate`, in 6061 aluminium and process cnc, both from `project.toml`. It joins the camera by the 1/4-20 screw through the hole into the camera's socket. It joins the tripod clamp by its two 45° bevels. The camera, screw and clamp are not parts.
  - The dovetail is one extruded section: a 38mm-wide base, a 1.5mm land, 45° bevels 3.5mm deep, and a 31mm neck up to 12mm thick.
  - The stop lip is a 3 x 31 x 3mm upstand at the +x end, beyond the 90mm camera face.
  - The screw hole is Ø6.6mm through, with an Ø11 x 4.4mm counterbore from the underside.
  - Every outside edge is chamfered 0.4mm, including the lip and the hole mouths.
- **Ports:** the camera port is a `Datum.offset` at the top, `load="down"`. `jaw_right` and `jaw_left` are the bevels, each loaded square into its face. `tripod_screw` is the hole with `hardware=` the 1/4-20.
- **Options:**
  1. Stop lip (chosen): works on any camera and uses only the base's flat end.
  2. Anti-twist dowel pin, in `options/arca_plate_pin.py` (a subclass). It needs a camera with a matching hole, and the user named no camera.
  3. A slot instead of a hole: rejected, because the lip fixes the plate's place.
  
  `aicad compare parts/arca_plate.py --option "pin options/arca_plate_pin.py"` gives the lip plate 93 x 38 x 15mm, 97.9g, 15/15 checks, no lints. The pin plate is 90 x 38 x 12mm, 93.9g, 15/15, no lints. The sheet is in `out/compare/`.
- **Departures from skill convention:**
  - The counterbore is 11mm (DIN 974-1's M6 value, typical) for a 9.5mm low-head 1/4" screw. The skill's table lists only M3 to M6.
  - There is no `working-to-a-standard` listing. Arca-Swiss is a maker's de facto standard. I named it in the docstring with named constants, but the values are typical.
  - `mounting-and-bracing` was listed because of the loaded bevels. Its wall, brace and shelf items do not apply.

## Check items

Answers in the build's order. Measure commands use `P=arca_plate.plate.side` and `--root` the project.

**designing-an-object**
- `designing-an-object/intake`: **holds**. The docstring's Intake block marks every line given or assumed.
- `designing-an-object/options`: **holds**. Three options are listed with the chosen one and why. The lip and pin structures are both modelled. The `aicad compare` numbers are in the docstring (93g against 94g, 15 against 15 checks, 93 against 90mm).
- `designing-an-object/pieces`: **holds**. One physical piece, one `Part`. `aicad inspect` shows process cnc and aluminium_6061 from the project default.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows `camera` -z (down), `jaw_right` (0,-0.707,-0.707), `jaw_left` (0,0.707,-0.707), and `tripod_screw` as a hardware pattern with no load. No `load-unsupported`, `load-on-brace` or `port-obstructed` warning. The load on the hole-pattern port is stated on the camera face at the same interface.
- `designing-an-object/skills-answered`: **holds**. Every item of every listed skill is answered below.
- `designing-an-object/checks-pass`: **holds**. 15/15 checks pass, no warnings, and `aicad review` reports this item as holds.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The Design section and docstring name each departure. The screw reaches 5.1mm into the camera (12.7 - 7.6), under the assumed 5.5mm socket. The thinnest web is 2.63mm, the lip, from `aicad review`.

**fitting-parts**
- `fitting-parts/from-mating-part`: **holds**. The hole is `clearance(UNC_QUARTER)`, which measures 6.6mm (`arca_plate.hole.wall.diameter = 6.6mm`). The counterbore is the head's 9.5mm plus DIN 974-1. The dowel hole in the option is `fit(pin_d, "close")`.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector or plug.
- `fitting-parts/reach`: **holds**. `aicad review` reports no `opening-too-small` (there is no plug).
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no insert or boss.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in. The camera sits on the face and the screw clamps it. The clamp's sliding fit is in the head, and the 37.9 to 38.0mm width is in a check.

**machining-parts**
- `machining-parts/stock`: **holds**. The docstring names 15 x 40mm 6061 flat bar, sawn 103mm. Three checks keep the sizes inside it:
  - `gap(plate.side[bottom], lip.top)` is between 12mm and 15.01mm.
  - `gap(land_r, land_l)` is at most 38mm.
  - `gap(plate.start, plate.end)` is at most 93mm.
  
  Breaking checks: `-o thick=14mm` (gap 17mm), `-o width=40mm` and `-o length=95mm` each fail.
- `machining-parts/setups`: **holds**. Two setups are written out in the docstring with clamped faces and datum.
  - Setup 1: camera face up, gripped by the end faces, datum the bar's underside. It cuts the face pocket, the bevels (45° chamfer mill from above, no undercut) and the top edge breaks.
  - Setup 2: turned over in soft jaws cut to the dovetail, which grip the bevels and lands. It cuts the counterbore, the hole, the end trim and the edge breaks.
  - Nothing is cut through a clamped face.
- `machining-parts/inside-corners`: **holds** (none exist). The face pocket runs out through both sides. The lip meets the pocket floor at a floor corner, and the counterbore and hole are round. The check is `gap(lip.side[+v], lip.side[-v])` equal to the neck width. It is a construction guard that no `-o` can break (see the warnings).
- `machining-parts/pocket-depth`: **holds**. `face pocket: depth at most 4 times its width` (3mm against 124mm), `counterbore: depth at most 4 times its diameter` (4.4mm against 44mm), and `hole: depth at most 4 times its diameter` (7.6mm against 26.4mm). The last fails at `-o thick=40mm`. Their margins are wide, as explained in the warnings.
- `machining-parts/walls`: **holds**. `min_wall(0.8*mm)` passes with no `thin-wall`. Measured walls:
  - `distance(arca_plate.hole.wall, ${P}[neck_r])` = 12.2mm.
  - `distance(arca_plate.cbore.wall, ${P}[land_r])` = 13.5mm.
  - `distance(arca_plate.cbore.wall, arca_plate.lip.left)` = 40.3mm.
  - Thinnest web is 2.631mm, the lip, from `aicad review`.
- `machining-parts/holes`: **holds**. The hole is 6.6mm, ISO 273 medium clearance and a standard drill. It is not tapped, because the thread is in the camera. The 1/4-20 UNC is named on the `tripod_screw` port and in the docstring. The through hole is 7.6mm deep (about 1.15 times its diameter).
- `machining-parts/heads`: **holds**. The Ø11 counterbore measures 11mm. `distance(arca_plate.cbore.bottom, ${P}[bottom])` = 4.418mm (nearest-point distance, which includes the 0.4mm mouth chamfer; the check holds the floor at 4.3 to 4.5mm). `distance(arca_plate.cbore.bottom, ${P}[top])` = 7.6mm left under it. The check band `gap(cbore.bottom, plate.side[top])` (7.2 to 8.2mm) implies the 3mm minimum. `-o cbore_h=3.5mm` fails the check.
- `machining-parts/tolerances`: **holds**. Only the dovetail width carries a tolerance: 37.9 to 38.0mm, stated in `gap(land_r, land_l, at_least=37.9mm, at_most=38.001mm)`. `-o width=36mm` fails it. `[fits] press` and `close` are set to the machined values and unused in the lip plate.
- `machining-parts/edges`: **holds**. 0.4mm chamfers on the end, start, top and bottom faces, the lip top, the counterbore mouth and the top mouth of the hole (the `break_*` features). The section renders show them. The land is 1.5mm, so 1.1mm stays flat.
- `machining-parts/turned`: **not applicable**. The plate is milled.
- `machining-parts/standard`: **not applicable**. No published standard. Arca-Swiss is a maker's de facto standard, with typical values named in the docstring.

**mounting-and-bracing**
- `mounting-and-bracing/load-stated`: **holds**. Ports and loads are as listed above, with no `load-unsupported`.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. There is no arm or shelf. No `port-obstructed` and no `load-on-brace`.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no brace.
- `mounting-and-bracing/arm-length`: **not applicable**. There is no shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. It is not wall-mounted.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. There is no shelf.
- `mounting-and-bracing/hanging`: **not applicable**. It is not a hung cabinet.
- `mounting-and-bracing/print-orientation`: **not applicable**. It is machined, not printed. No `load-across-layers`.

**reviewing-a-design**
- `reviewing-a-design/intake`: **holds**. The docstring was re-read against the user's words.
  - Every size and constraint is in the model: tripod socket, no twist, aluminium, 90mm.
  - The one departure is stated: 93mm over all, with a 90mm camera face.
  - The alternative compared (a dowel pin) is one the user's words leave open.
  - Bought parts name their source as typical or assumed (screw, 5.5mm socket, Arca dimensions), because no catalog or datasheet was available.
- `reviewing-a-design/views`: **holds**. Renders were looked at, and are listed under Renders: iso and front (overall), the xz section through the screw hole and counterbore, and the yz sections through the dovetail (x=0) and through the lip (x=46).
- `reviewing-a-design/sizes`: **holds**. See Measurements. Walls were measured between features (12.2mm, 13.5mm, 40.3mm, lip web 2.63mm).
- `reviewing-a-design/evidence`: **holds**. The screw is followed end to end:
  - Head: Ø9.5 x 4mm on a floor 4.4mm up (`bbox(arca_plate.cbore)` z 0.4 to 4.4mm).
  - Clearance: 6.6mm hole through the 7.2mm above the floor (`bbox(arca_plate.hole)`).
  - Thread: the camera's 1/4-20 socket.
  - Length: 12.7mm, minus 7.6mm plate, leaves 5.1mm into the socket, within the 4.5 to 5.5mm check band.
  - Far end: it sits in the camera and meets nothing of the plate.
  
  The weak point is that the socket depth (5.5mm) and the screw head size are assumed.
- `reviewing-a-design/break-checks`: **holds**. Each check was broken with `-o` and failed:
  - `thick=14mm` fails the stock top.
  - `width=40mm` and `width=36mm` fail the width.
  - `bevel=2mm` fails the neck.
  - `length=95mm` fails the stock length.
  - `cbore_h=3.5mm` fails the head depth.
  - `screw_len=15mm` fails the reach.
  - `lip_h=5mm` fails the stop height.
  - `cbore_d=10mm` fails the counterbore clearance.
  - `lip_h=130mm` fails the pocket depth.
  - `thick=40mm` fails the hole depth.
  
  The lip-width guard cannot be broken by `-o`.
- `reviewing-a-design/objections`: **holds**, with caveats. Each objection and its answer:
  - "A camera base may not butt against a flat 3mm lip." Assumed flat. The pin option is the alternative.
  - "The Arca dimensions are not from a datasheet." Typical, marked assumed, and the clamp is adjustable.
  - "Can the screw be driven?" The Ø11 counterbore is open to the underside (`bbox(arca_plate.cbore)`, z 0.4 to 4.4mm), so a hex key reaches the head through it.
  - "How is it made?" Two setups, in the docstring.
  - "How does it install?" The clamp slides it on from the end (the lip stands clear of the jaws), then the screw goes in from below.
  - No test fit has been done. The clamp, the camera's socket depth and the 4mm head height remain to be verified.

## Measurements

- Length of the camera face (given 90mm): the plate is 93mm long, with the camera face spanning -45 to 45mm.
  - `aicad measure parts/arca_plate.py "bbox(arca_plate.plate)"` = size (93mm, 38mm, 12mm).
  - `bbox(arca_plate.lip)` x range 44.99 to 48mm, so the lip stands beyond the 90mm face.
  - `distance(arca_plate.plate.start, arca_plate.plate.end)` = 93mm.
- Hole position: `arca_plate.hole.wall.center` = (0, 0, 8mm). The screw is centred on the 90mm face.
- Hole size: `arca_plate.hole.wall.diameter` = 6.6mm.
- Counterbore: `arca_plate.cbore.wall.diameter` = 11mm.
- Arca-Swiss width (assumed typical): `distance(${P}[land_r], ${P}[land_l])` = 38mm. Neck: 31mm. Thickness: `distance(${P}[top], ${P}[bottom])` = 12mm.
- Bevel angle: `angle(${P}[bevel_r], ${P}[bottom])` = 135deg between outward normals, which is a 45° bevel.
- Mass: `mass(arca_plate)` = 97.9g.

## Friction

- Wanted: Arca-Swiss dovetail dimensions and the tripod 1/4-20 UNC socket as catalog entries or a table. Had to write: typical values from my own memory, marked assumed. Fix: add an Arca-Swiss table, 1/4-20 UNC and tripod-socket depth to `working-to-a-standard`'s numbers or the catalog.
- Wanted: a slot for the tripod screw with `hardware=` on its port. Had to write: a round hole, because `port()` takes only a `Holes` feature (`bad-port` otherwise). Fix: allow a slot or pocket feature as a hardware port.
- Wanted: `Chamfer` on a list of faces or on every outside edge. Had to write: four sequential `Chamfer` calls (a list gave `bad-feature-args`), and the lip before the chamfers to avoid an overhang. Fix: accept a list, or an `all outside edges` selector.
- Wanted: `aicad measure` on sketch keys with `+` or `-` in them (`side[land+]`). Had to write: keys renamed to `land_r`. Fix: let the expression parser accept `+` and `-` inside brackets.
- Wanted: the clamp's loads on the dovetail's bevels, which are 45° faces (the wedge). Had to write: vector loads `(0,-1,-1)` on each bevel port. Fix: a skill example showing a bevel or cleat load as a vector, or a `load="down-in"` style.
- Wanted: a `check()` that reads a model measurement directly (distance or bbox) in a Part. Had to write: `gap()` with `at_least` and `at_most` for every measurement. Fix: expose `distance()`, `bbox()` and `angle()` in `checks()`, and name the `gap()` results.
- Wanted: a face's centroid to match the part's nominal centre. Had to write: offsets from the face centroid after the lip shifted the centre 1.5mm, and from the underside's `u` running -x. Fix: a datum at the part's origin for `.on()` and `Holes(at=)`, or a note about face-frame direction in the hole docs.
- Wanted: a clean `bbox` for a chamfered part. Got: `bbox(arca_plate)` 15.053mm tall (z -0.0265 to 15.0265mm) from kernel tolerance, against 15mm exact. Fix: tighter bounding boxes.
- Wanted: `-o length=100mm` to fail the stock check. Got: a chamfer `feature-failed` error. Fix: a clearer message, or the check ordered first.
- Wanted: `--section` plane names that match the object's axes. `aicad render --section yz:0 --views front` renders the exterior front view, not a section. Had to write: `--views right` for the yz section. Fix: say in `aicad render --help` which view shows each section plane.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/arca_plate-2/project/out/arca_plate-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/arca_plate-2/project/out/arca_plate-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/arca_plate-2/project/out/arca_plate-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/arca_plate-2/project/out/arca_plate-iso-section-xz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/arca_plate-2/project/out/arca_plate-front-section-xz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/arca_plate-2/project/out/arca_plate-right-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/arca_plate-2/project/out/arca_plate-right-section-yz-46mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/arca_plate-2/project/out/compare/compare.png` (the lip against the pin option)

Files: `parts/arca_plate.py` (main part) and `options/arca_plate_pin.py` (kept out of `parts/`) under `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-combined/sessions/arca_plate-2/project/`. I did not commit, and I wrote nothing outside the project directory.