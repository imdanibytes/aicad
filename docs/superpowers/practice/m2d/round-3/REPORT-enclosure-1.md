# Circuit-board case (enclosure, attempt 1, round 3): FDM, PETG

## Result

- **Builds:** yes
- **Checks passing:** 13/13 (assembly: four `no_interference`, two lip `gap()`s, board clearance, lid-boss clearance, socket mouth `gap()`; case: `min_wall`, blind insert holes, 2mm wall round the inserts, vent slot/web sizes). `uv run aicad test` on the project: 2 parts passed.
- **Warnings:** none. Build has no diagnostics (the only info, an unused `inside_left` port, was removed).
- **Edit->build cycles:** 3 (1: `TypeError: must be real number, not Quantity` from `math.hypot` on lengths, found from the check's error line, fixed by dividing by `mm`; 2: removed a placeholder vent check I had written badly, replaced by params `slot_w`/`vent_pitch`; 3: removed the unused `inside_left` port that raised an unused-port info).
- **Skills the final build lists:** designing-an-object, fitting-parts, housing-electronics, mounting-and-bracing
- **Matches the conventional design:** yes. The case is a printed tub with standoffs carrying M2.5 heat-set inserts, corner bosses with inserts, a lid with a locating lip screwed down, pointed vent slots in both long walls, and a USB-C opening counterbored by the plug's envelope. One departure, below.

## Design

Pieces:
- `Pcb` (fr4, `process = "none"`, `parts/pcb.py`): 60 x 35 x 1.6mm, four 2.7mm holes on 52 x 27mm, USB-C socket flush with the -x edge (overhang 0), a 10mm components envelope. Joins the case by its hole pattern (`joint(case.board, pcb.mount, turn=0deg)`).
- `Case` (FDM, PETG): 67.5 x 52 x 23.6mm open tub, 2mm walls, floor on the bed. Four standoffs (5mm, 7.5mm across) on the board's pattern with M2.5 heat-set insert holes (blind); four corner bosses up to the rim with insert holes for the lid; 9 pointed 2mm slots on a 4mm pitch in each long wall, above the board; counterbored USB opening.
- `Lid` (FDM, PETG): 2mm plate, 3mm lip ring 0.3mm inside the wall (1.6mm thick), notched round the bosses, four M2.5 clearance holes. Printed plate down, jointed to the rim.
- `Plug` (Tool, USB_C, clearance 0.3mm, 45deg point, `counterbore=USB_C.tip_length`) jointed to the board's `usb` port and cut from the case.
- Bought in, in the docstring's bill of materials: 8 M2.5 heat-set inserts, 4 x M2.5x6 screws for the board, 4 x M2.5x8 for the lid.

Options (also in the docstring): (1) lip only or PETG snaps; (2) screws into self-tapping holes; (3) screws into heat-set inserts in corner bosses plus lip, chosen because the user wants many open/close cycles; (4) a web thinned behind the wall for the socket vs a counterbore: the socket is flush with the board edge, so its mouth is 2.5mm in (0.5mm gap + 2mm wall), and the skill says a counterbore (`Plug(counterbore=USB_C.tip_length)`) fixes that; chosen. Headroom above the board is 15mm so the lid's lip (bottom at z 20.6) stays above the plug's pointed roof (apex at z 20.28, measured), so no_interference(lid, plug) passes without cutting the lid.

Departure from the convention: with the board 0.5mm from the USB end wall, the 7.5mm corner bosses would hit the board's corners, so the board sits 6.5mm from each long wall (case 52mm across for a 35mm board). The skill's example avoided this by putting its bosses beyond the board's ends; that is not possible at the USB end here. Also the board's own holes are a bare 2.7mm (assumed; no catalog entry for the board's hole), not `clearance()`, since a board's holes carry no printing allowance.

## Check items

- `designing-an-object/intake`: **holds**. Docstring of `parts/enclosure.py` has the Intake list, each line marked given or assumed.
- `designing-an-object/options`: **holds**. Docstring lists four options, the chosen ones and why.
- `designing-an-object/pieces`: **holds**. `Pcb`, `Case`, `Lid` (plus the `Plug` tool), each with process and material (`aicad inspect`: case and lid fdm/petg from the project, pcb `process = "none"`, `material = "fr4"` in `parts/pcb.py`); `Enclosure` is an Assembly with no body.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows `enclosure.pcb.underside ... load +z (up)` and `enclosure.case.board_seat -> standoffs.top load -z (down)`; the hole-pattern port `mount` takes no load; the lid's `seat` is a closure with none. No load-unsupported warning.
- `designing-an-object/skills-answered`: **holds**. This section.
- `designing-an-object/checks-pass`: **holds**. `uv run aicad build parts/enclosure.py --root P`: `ok - 13 checks passed`, no warnings; `uv run aicad test P`: 2 parts passed.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Design section, departure paragraph.
- `fitting-parts/from-mating-part`: **holds**. Lid screw holes `Holes(clearance(self.bolt), ...)` (M2_5); insert holes `insert_hole(M2_5_HEATSET)` with +1mm; the USB opening is the Plug. The board's own holes are a bare 2.7mm (assumed, a purchased part's real hole, see Friction).
- `fitting-parts/plug-envelope`: **holds**. `self.usb = Cut(self.case, by=self.plug)` (enclosure.py); `bbox(enclosure.case.cut_by[plug])` = 2 x 13 x 13.6mm at the outside face.
- `fitting-parts/reach`: **holds**. No opening-too-small warning in the build.
- `fitting-parts/bearing-seat`: **not applicable**: no bearing in this object.
- `fitting-parts/insert-boss`: **holds**. Boss 7.5mm round a 3.5mm hole = 2mm wall (check `about 2mm of wall round each M2.5 insert`); holes blind (check `the insert holes stay blind over a wall-thick floor`: floor 2mm + standoff 5mm minus 5mm hole).
- `fitting-parts/press-stated`: **not applicable**: no press fit (inserts are heat-set, bearings none).
- `fitting-parts/sliding-fit`: **holds**. Lid lip clearance is the param `Lid.gap` = 0.3mm; `gap(lid.lip_front, case.inside_front, 0.2..0.3mm)` and `gap(lid.lip_left, case.inside_right, ...)` pass (measured 0.3mm each: `aicad measure ... "distance(enclosure.lid.lip_front, enclosure.case.inside_front)"` = 0.3mm); board clearance: `no_interference(pcb, case)` and the clearance check.
- `housing-electronics/board-part`: **holds**. `Pcb` in `parts/pcb.py`, `process = "none"`, `material = "fr4"`; `joint(self.case.board, self.pcb.mount, turn=0 * deg)`.
- `housing-electronics/standoffs`: **holds**. Standoffs 5mm tall at `corners(hole_dx, hole_dy, board_x)`, M2.5 heat-set insert holes blind; `aicad measure ... "enclosure.case.board.center"` = `enclosure.pcb.mount.center` = (-1.25, 0, 7).
- `housing-electronics/connectors-declared`: **holds**. `self.port("usb", self.mouth, hardware=USB_C)` on a `Datum.frame` at the mouth; `Plug` jointed `joint(self.pcb.usb, self.plug.tip)`.
- `housing-electronics/connector-flush`: **holds**. The socket is flush with the board's edge, so its mouth is 2.5mm in: `aicad measure parts/enclosure.py "distance(enclosure.pcb.usb, enclosure.case.body.left)"` = 2.5mm. Satisfied by the counterbore: `Plug(..., counterbore=USB_C.tip_length)`; the `gap(socket_face, case.outside)` check measures 2.5mm. No opening-too-small warning. Section: `out/section-yz_-32.75.png` and `out/section-xz_0.png`.
- `housing-electronics/board-clearance`: **holds**. Check `the board is 0.5mm or more from every inner wall` (usb_gap 0.5, far_gap 3, side_gap 6.5) and `no_interference(pcb, case)` pass; the pcb bbox min x -31.25 vs inner wall -31.75.
- `housing-electronics/lid`: **holds**. Lip with `gap` param 0.3mm, measured by the two `gap()`s above; screws into inserts in 7.5mm bosses (M2.5: 7 to 7.5mm); components envelope on the board (`Pcb.components`, 10mm), `no_interference(lid, pcb)` and `no_interference(lid, plug)` pass (lip bottom z 20.6 vs the roof's apex z 20.28, from `bbox(lid)` and `bbox(case.cut_by[plug])`).
- `housing-electronics/vents`: **holds**. `vents_front` and `vents_back`: 9 pointed 2mm slots on a 4mm pitch (2mm webs) each, from z 12.6 to 21.6 (board top at 8.6), x within +-18mm; check `vent slots about 2mm on webs of 2mm or more`. Render: `out/enclosure-iso.png`.
- `housing-electronics/walls`: **holds**. `min_wall` check: thinnest wall 2mm; no thin-wall warning.
- `mounting-and-bracing/load-stated`: **holds**. The two loaded ports: `pcb.underside` (up) and `case.board_seat` (down), in their own axes, pointing into the face; no load-unsupported, load-on-brace or port-obstructed warning.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**: no bracket, hook or shelf.
- `mounting-and-bracing/brace-below`: **not applicable**: no brace.
- `mounting-and-bracing/arm-length`: **not applicable**: no shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**: the case is not wall-mounted (it stands on a desk; the user asked for no mounting).
- `mounting-and-bracing/shelf-fixing`: **not applicable**: no shelf bracket.
- `mounting-and-bracing/hanging`: **not applicable**: nothing hangs.
- `mounting-and-bracing/print-orientation`: **not applicable** as a bracket item; for the record the case prints open side up and the lid plate down, loads are compressive along z into the standoffs, and the build has no load-across-layers warning.

## Measurements

- Board 60 x 35 x 1.6mm: `aicad measure parts/enclosure.py "bbox(enclosure.pcb)" --root P` = size (60, 35, 11.6)mm with the 10mm envelope on top: 1.6 + 10 = 11.6 (the socket 3.26mm sits under it).
- Four M2.5 holes on 52 x 27mm: `"bbox(enclosure.pcb.mounting)"` = (54.7, 29.7)mm = 52 + 2.7, 27 + 2.7 (2.7mm holes).
- USB-C socket on a short edge, front flush with the board's edge: `Pcb.overhang = 0`; `"enclosure.pcb.usb"` frame at x -31.25 = the board's -x edge (`bbox(enclosure.pcb)` min x -31.25mm).
- USB reachable with the case closed: `"distance(enclosure.pcb.usb, enclosure.case.body.left)"` = 2.5mm (reached by the counterbore); `"bbox(enclosure.case.cut_by[plug])"` = 2 x 13 x 13.6mm.
- Case: `"bbox(enclosure.case)"` = 67.5 x 52 x 23.6mm; lid `"bbox(enclosure.lid)"` = 67.5 x 52 x 5mm, bottom z 20.6 (lip) to 25.6.
- Lid lip clearance: `"distance(enclosure.lid.lip_front, enclosure.case.inside_front)"` = 0.3mm; `"distance(enclosure.lid.lip_left, enclosure.case.inside_right)"` = 0.3mm.
- Mass of the whole assembly: `"mass(enclosure)"` = 58.37g.

## Friction

- Wanted: to get a length's number to use in `math.hypot` for a clearance check. Had to write: `hypot(dx / mm, dy / mm) * mm` after `TypeError: must be real number, not Quantity`. Fix: say in the README or the units doc how to take a Quantity as a float (dividing by `mm`).
- Wanted: one `render --section` per joint without overwriting. Had to write: a shell loop moving `out/enclosure-iso.png` to a new name after each section render. Fix: name section renders after the plane and offset (e.g. `enclosure-section-xz-0.png`), or accept `--name`.
- Wanted: the board's own mounting holes sized from something. Had to write: a bare 2.7mm param on the `Pcb`. Fix: a catalog or skill line saying what a bought-in board's holes are sized from (the skill's example used a bare 3.2mm too).
- Wanted: guidance for where the lid bosses go when the board must sit 0.5mm from the USB end wall. Had to write: my own boss/corner clearance check and a 6.5mm side gap. Fix: the housing-electronics skill's example puts bosses beyond a board's ends (a long `end_gap`), which does not work for a 0.5mm end; a decision rule for a short USB end (bosses beside the board, or screws through the standoffs) would help.
- Wanted: a `gap()` for "the socket's mouth is no more than X from the outside" that is not tautological when a counterbore reaches it. Had to write: `gap(socket_face, case.outside, at_most=usb_gap + wall + 0.01mm)`, which only restates the geometry. Fix: a way to check the counterbore reaches the mouth (e.g. measured `Plug` recess) in the skill.
- Wanted: mounting-and-bracing not to be listed for a case. Had to write: 7 of 8 items marked not applicable. It is listed only because I stated a `load=` on the board's carrying faces, which designing-an-object tells me to do. Fix: list the skill only for a load on an arm/wall interface, or give it a short item for a carried part (a board on standoffs).

## Renders

- `docs/superpowers/practice/m2d/round-3/enclosure-1/out/enclosure-iso.png`
- `docs/superpowers/practice/m2d/round-3/enclosure-1/out/enclosure-front.png`
- `docs/superpowers/practice/m2d/round-3/enclosure-1/out/enclosure-top.png`
- `docs/superpowers/practice/m2d/round-3/enclosure-1/out/section-xz_0.png` (through the socket and the opening)
- `docs/superpowers/practice/m2d/round-3/enclosure-1/out/section-yz_-32.75.png` (the opening in the end wall)
- `docs/superpowers/practice/m2d/round-3/enclosure-1/out/section-xz_13.5.png` (through two standoffs and a vent row)
- `docs/superpowers/practice/m2d/round-3/enclosure-1/out/section-xz_-21.75.png` (through two lid bosses)
