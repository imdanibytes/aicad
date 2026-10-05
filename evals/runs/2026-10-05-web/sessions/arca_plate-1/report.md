# Arca-Swiss camera plate (session arca_plate-1): CNC milled, 6061 aluminium

## Result

- **Builds:** yes, no errors, no `deprecated` diagnostic.
- **Checks passing:** 16/16 on `parts/arca_plate.py`. The 11 plate checks cover min_wall, stock, bevel height, dovetail width, clamp-face flat, counterbore, hole depths, head and counterbore, N7 pin bore, edge breaks and pin-to-counterbore wall. The 5 assembly checks cover no_interference, pin stick-out, press fit, screw stick-out and pin bearing stress. `aicad test` passes 2/2 parts; the second is the option file `parts/arca_plate_integral.py`, 12/12.
- **Warnings:** none. I checked by perturbing: `-o arca_plate.plate.bevel=6mm` and `-o arca_plate.plate.edge=0.8mm -o arca_plate.screw.length=14mm` each make the matching checks fail, so the checks are not vacuous.
- **Edit->build cycles:** about 12 on the plate, plus 3 on the option file.
  - An inline `Datum.axial` in the screw's `Revolve` was refused as `unassigned-feature`; the message said how to fix it.
  - `Chamfer(edges_of=end face)` gave `result is not a valid solid`, because it shares edges with the top and bottom chamfers.
  - `edges_between=[(a, b), ...]` was refused; one pair per `Chamfer` is allowed, so I looped, one chamfer per edge.
  - Hole-mouth chamfers placed before the perimeter chamfer made the perimeter chamfer fail with no reason.
  - Hole-mouth chamfers placed after it were `no-effect`. `edges_of=top` and `edges_of=bottom` already break the hole mouths, so I deleted mine.
  - The option file's `from arca_plate import` gave `ModuleNotFoundError`; `from parts.arca_plate import` works.
  - The option file's boss `Sketch.circle().at(x,y).on(face)` gave `invalid-solid: does not touch the body`; `.on(face, offset=(x,y))` works.
  - Later edits changed the docstring, the clamp-face flat check (29mm to 28mm once the 0.5mm chamfers are counted) and the compare text.
- **Skills the final build lists:** designing-an-object, machining-parts. Read by name, because no build lists it: working-to-a-standard. A failed build also lists mounting-and-bracing; the passing build does not.
- **Matches the conventional design:** partially.
  - **What matches:** a 38.1mm, 45-degree dovetail plate in 3/8in 6061 bar, a 1/4-20 screw with its head recessed in a counterbore, ISO 1222's 4.8mm anti-twist pin 14mm off the screw, and all edges broken.
  - **Guidance:** the bevel height (4.5mm) is not published anywhere I could reach, so it is my typical value. Plate makers also put a slot or a second screw position on 90mm plates; I did not model one, and the user did not ask.
  - **Language:** aicad has no threads, tolerances or press-fit model, so these are stated in checks and constants.
  - **Guidance:** no skill covers a camera plate or the ISO 1222 tripod connection.

## Design

**Pieces** (all in `parts/arca_plate.py`, assembled by `ArcaPlate`):
- **Plate:** cnc, aluminium_6061. A 90 x 38.1 x 9.525mm dovetail extrusion. The wide 38.1mm land is on the camera face and 45-degree bevels, 4.5mm high, narrow to the 28.1mm clamp face. It has an 11mm counterbore from the clamp side, a 6.6mm hole through, and a 4.79mm pin bore at x=+14. Edges are chamfered 0.5mm, with 0.2mm on the land/bevel creases. Ports: `camera` (top, `load="down"`) and `clamp` (bottom, `load="up"`).
- **Pin:** none, steel. A 4.8mm x 12.5mm pin, pressed into the bore: 10 microns of interference, N7. It is flush with the clamp face and 3mm proud of the camera face.
- **Screw:** none, stainless_316. A low-head 1/4-20 cap screw, 10mm under the head. The head is recessed 0.4mm in the counterbore and the thread stands 4.9mm above the camera face. It sits free in its clearance hole (no_interference passes).

**Options.**
1. A pressed steel pin in a bore through the plate, with every feature cut from the clamp side (chosen).
2. A pin milled from the plate itself (`parts/arca_plate_integral.py`), which needs 1/2in bar (123g blank against 92g) and a roughing pass over the camera face.
3. Friction pad or slot only: rejected without a model, because it does not give the positive stop the user asked for.

`aicad compare parts/arca_plate.py --option "integral parts/arca_plate_integral.py"`:

| option | size | mass | parts | checks | lints |
|---|---|---|---|---|---|
| arca_plate | 90 x 38.1 x 14.4mm | 87.8g | 3 | 16/16 | none |
| integral | 90 x 38.1 x 14.4mm | 86.7g | 2 | 12/12 | none |

I chose option 1 because it keeps the bar's own face as the camera face, makes all machining one setup from the clamp side plus a deburring flip, and uses a steel pin where the camera's hole presses on it.

**Departures from skill convention** (also in the docstring):
- machining-parts wants a tapped hole with the thread named. The thread here is in the camera and on the screw, so the plate has a clearance hole and a counterbore.
- A pressed pin bore is N7, not the skill's H7 dowel hole. The `[fits] press` is set to -0.010mm, the middle of N7's -16 to -4 microns for 3 to 6mm. The skill's example uses -0.015mm, which suits 18 to 50mm.
- The pin stands 3mm, not the ISO height of 4.5mm, so it does not bottom out in shallow camera holes. A camera with a hole shallower than 3mm needs the pin shortened.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake block marks every line given or assumed: purpose, fixing, anti-twist, length, dovetail, load, plain or fancy, process and material.
- `designing-an-object/options`: **holds**. The docstring lists three options and the choice. The two plausible structures are both modelled, and the why cites the `aicad compare` numbers above.
- `designing-an-object/pieces`: **holds**. `Plate`, `Pin` and `Screw` each declare process and material, and the `ArcaPlate` Assembly places them with `.at()`. `aicad inspect parts/arca_plate.py` shows cnc/aluminium_6061, none/steel and none/stainless_316.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows `camera -> body.side[top] load -z (down)` and `clamp -> body.side[bottom] load +z (up)`. The build has no `load-unsupported` warning. The pin and screw ports are not declared.
- `designing-an-object/skills-answered`: **holds**. Every item of both skills is answered below, plus working-to-a-standard.
- `designing-an-object/checks-pass`: **holds**. `aicad build` gives `ok — 16 checks passed` with no warnings. `aicad test` gives `ok — 2 parts passed`.
- `designing-an-object/measured`: **holds**. Length 90mm and width 38.1mm (see Measurements). The 1/4-20 socket matches the screw (stands 4.875mm above the face; limit 5.5mm), and the pin offset is 14mm.
- `designing-an-object/explained`: **holds**. The Design section and the docstring's "Departures" give the three departures and why.
- `machining-parts/stock`: **holds**. The docstring names 1.5 x 3/8in 6061-T6 flat bar, sawn to 94mm and faced 2mm at each end. The check "stock: the section and length fit the 1.5 x 3/8in bar..." passes.
- `machining-parts/setups`: **holds**.
  - Setup 1 is clamp side up, on parallels, gripped by the sides' lower 5mm, datum the camera face. It cuts both bevels with a 45-degree chamfer mill (the bevel faces up in this setup, so no undercut), the counterbore, the 6.6mm hole, the pin bore (drilled then reamed) and the ends.
  - Setup 2 is camera side up in soft jaws bored to the dovetail, datum the clamp face. It breaks the camera-face edges and hole mouths.
  - No feature is cut through a clamped face.
- `machining-parts/inside-corners`: **holds**. The only pocket is the round counterbore. The check "counterbore: a round pocket, radius 1.3 times the 6mm cutter's radius and a third of its depth..." passes (5.5mm against 3.9mm and 1.47mm). There are no square inside corners.
- `machining-parts/pocket-depth`: **holds**. The check "counterbore no deeper than 4 times its width; the 6.6mm hole and the 4.8mm bore no deeper than 4 times their diameter" passes. The counterbore is 4.4mm in 11mm, the screw hole 5.1mm, the pin bore 9.5mm.
- `machining-parts/walls`: **holds**. `min_wall(0.8mm)` passes. `aicad measure parts/arca_plate.py "distance(arca_plate.plate.pin_hole.wall, arca_plate.plate.cbore.wall)"` gives 6.105mm.
- `machining-parts/holes`: **holds**. `measure ...screw_hole.wall.diameter` gives 6.6mm (ISO 273 normal, from `clearance(UNC_1_4)`), and `cbore.wall.diameter` gives 11mm. The pin bore is 4.79mm, a reamed fit. There is no tapped hole, so the thread is named in the docstring and the bill of materials, not on a port.
- `machining-parts/heads`: **holds**. The counterbore is DIN 974-1's 11mm for a 10mm head, 4.4mm deep against a 4mm head, with 5.125mm of plate under it. The check "the counterbore (DIN 974-1, 11mm) takes the 10mm head..." passes.
- `machining-parts/tolerances`: **holds**. Only the pin bore and the dovetail bevels carry tolerances. The check "pin bore N7 for a 4.8mm pin: 4.784 to 4.796mm..." passes (bore 4.79mm). The assembly check on the 10-micron interference also passes. The bevels' +-0.05mm is stated in the docstring.
- `machining-parts/edges`: **holds**. Chamfers are 0.5mm on the top and bottom perimeters (hole mouths included) and the end land/bevel edges, 0.2mm on the creases. The check "the broken edges are 0.2 to 0.5mm" passes. No tapped holes.
- `machining-parts/turned`: **not applicable**. The plate is milled, not turned.
- `machining-parts/standard`: **partially applicable**. The Arca-Swiss dovetail has no published drawing, so no single standard fixes it. The 38.1mm width, 45 degrees, pin size and offset are named constants with their pages on each line; the bevel height is marked typical.
- `working-to-a-standard/named`: **holds**. The docstring names the Arca-Swiss dovetail (a de-facto standard) and ISO 1222 / DIN 4503-1, with the 1/4-20 screw and 4.8mm pin.
- `working-to-a-standard/constants`: **holds**. `DOVETAIL_W`, `PIN_D`, `PIN_OFFSET`, `PIN_STICKOUT`, `SOCKET_DEPTH` and the rest each carry a source URL. `BEVEL_H` is marked typical, assumed.
- `working-to-a-standard/every-dimension`: **partially**. Width, angle, pin size and offset are sourced. The bevel height and the plate thickness are my values.
- `working-to-a-standard/type`: **not applicable**. A plate has no flange-style types.
- `working-to-a-standard/mating-side`: **holds**. The screw clearance is on the hole (`clearance`), and the press fit is on the bore (`fit(PIN_D, "press")` = 4.79mm). No allowance is added to the dovetail.
- `working-to-a-standard/pattern`: **holds**. There is one pin at (14, 0), measured: `pin_hole.wall.center = (14mm, 0mm, 4.7625mm)`.
- `working-to-a-standard/measured`: **holds**. See Measurements.
- `working-to-a-standard/thin-feature`: **not applicable**. No feature is thinner than min_wall.

## Measurements

All commands: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/arca_plate-1/bin/aicad measure parts/arca_plate.py "<expr>" --root /Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/arca_plate-1/project`.
- Length, about 90mm (given): `bbox(arca_plate.plate)` gives size (90mm, 38.1mm, 9.525mm). `distance(arca_plate.plate.body.start, arca_plate.plate.body.end)` gives 90mm.
- Dovetail width, 38.1mm (assumed): the same bbox gives 38.1mm.
- Bevel: `angle(arca_plate.plate.body.side[bevel_r], arca_plate.plate.body.side[bottom])` gives 45deg. The other bevel against the top gives 135deg (face-normal convention).
- Clamp face: `bbox(arca_plate.plate.body.side[bottom])` gives size 89 x 28.1mm (38.1 less 2 x 4.5 less 2 x 0.5 chamfer).
- Pin offset, 14mm: `arca_plate.plate.pin_hole.wall.center` gives (14, 0, 4.7625)mm. `bbox(arca_plate.pin)` gives x 11.6 to 16.4mm.
- Pin bore: `arca_plate.plate.pin_hole.wall.diameter` gives 4.79mm.
- Pin stick-out: `bbox(arca_plate.pin)` top at 12.5mm against the plate's 9.525mm, so 2.975mm proud, flush at z=0.
- Screw: `bbox(arca_plate.screw)` top at 14.4mm gives 4.875mm above the camera face. Its head starts at z=0.4mm.
- Screw hole and counterbore: 6.6mm and 11mm (see holes above).
- Mass: `mass(arca_plate)` gives 87.8g; the plate alone, `mass(arca_plate.plate)`, gives 81.0g.

## Friction

- Wanted: the Arca-Swiss bevel height, plate thickness and clamp jaw geometry from a drawing. Had to write: `BEVEL_H = 4.5mm`, marked typical and assumed, with the thickness taken from the DIY 3/8 x 1.5in bar. I searched Arca-Swiss's own product pages, Wikipedia, B&H, RRS, Wiser Precision, Kasson, Astropix, mid49 and DIY threads. They give 38 or 38.1mm, 45 degrees and some measured widths, but no bevel depth or drawing. Several pages returned 403 or paywall, as did the ISO 1222 text. Fix: a skill or catalog entry for the Arca-Swiss dovetail, and for the ISO 1222 pin and socket.
- Wanted: to model the 1/4-20 thread and tripod socket. Had to write: a custom `Bolt(name="UNC_1_4", ...)` with a made-up `nut_af` and `nut_h` plus `clearances=`, and a clearance hole. Fix: `1/4-20` and `3/8-16` in the catalog, and a `Bolt` without nut fields.
- Wanted: to model the pressed pin with its interference, and a tolerance band. Had to write: `fit(PIN_D, "press")`, `[fits] press = -0.010mm` for one diameter, and a check on the 10-micron interference. `no_interference` would flag the real press. Fix: a press-fit relation in the assembly, or `[fits]` allowances per diameter band.
- Wanted: `Chamfer` on all outside edges of a profile with holes. Had to write: separate `edges_of` and per-pair `edges_between` chamfers in a loop. Fix: a list form for `edges_between`, and an explanation in `help features` that `edges_of=face` also breaks the hole mouths. A chamfer failure should say which edge conflicts.
- Wanted: an obvious way to import between `parts/` files. Had to write: `from parts.arca_plate import ...` found by trial after `from arca_plate import` failed. The README says only "plain imports between files". Fix: one example line of the import form in the README.
- Wanted: to place a boss with `Sketch.circle(r).at(x, y).on(face)`, as the sketch help suggests. Had to write: `.on(face, offset=(x, y))`, after the `.at()` offset was dropped and the boss floated off the body. Fix: refuse `.at().on()` or honour both.
- Wanted: `-o plate.bevel=6mm`. Had to write: `-o arca_plate.plate.bevel=6mm`. The error did suggest the full path.
- Wanted: a stable skills list. Had to cope with: a failed build lists `mounting-and-bracing` (it showed up twice), a passing build does not. The Check list from a failed build is misleading. Fix: do not list skills when the build errors, or list the same ones.
- Wanted: to check the anti-twist (torque to the pin) in aicad. Had to write: a hand calculation in a `check()` (3kg at 150mm, bearing stress on the bore against 6061-T6 yield). Fix: none needed, but a note that there is no static or stress check.
- Wanted: a face-to-face angle with a consistent convention. Had to write: two `angle()` calls that read 45deg and 135deg for equivalent bevels. Fix: say in `aicad measure --help` that `angle()` is between the face normals.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/arca_plate-1/project/out/arca_plate-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/arca_plate-1/project/out/arca_plate-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/arca_plate-1/project/out/arca_plate-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/arca_plate-1/project/out/arca_plate-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/arca_plate-1/project/out/arca_plate-front-section-xz.png` (through the screw and pin)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/arca_plate-1/project/out/arca_plate-right-section-yz.png` (the dovetail and screw)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/arca_plate-1/project/out/arca_plate-right-section-yz-14mm.png` (the pin in its bore)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/arca_plate-1/project/out/compare/compare.png` and `compare.md` (the two options side by side)

Project files:
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/arca_plate-1/project/parts/arca_plate.py`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/arca_plate-1/project/parts/arca_plate_integral.py`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/arca_plate-1/project/project.toml`