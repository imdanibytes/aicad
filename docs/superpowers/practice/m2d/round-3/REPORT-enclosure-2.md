# Circuit-board case (enclosure, attempt 2, round 3): FDM, PETG

Model: sonnet.

## Result

- **Builds:** yes
- **Checks passing:** 13/13 on `parts/enclosure.py` (no_interference board/case, lid/case, lid/board, lid/plug; the lip's `gap()`; the socket-mouth `gap()`; five `check()`s: board 0.5mm from every wall, bosses clear the board, counterbore deep enough, components clear the lip, insert holes blind; plus the case's `min_wall()`, its insert-blind check and its boss-wall check). `parts/pcb.py` 0/0. `uv run aicad test` passes (2 parts).
- **Warnings:** none. The first build had two `unused-port` infos (`pcb.socket_face`, `case.outside`); fixed by using them in a `gap()`.
- **Edit->build cycles:** 2 (the first build was clean apart from the two info lines; the second added the socket-mouth `gap()`, a `vent_at` param and tidied the vent offset; found by reading the build output).
- **Skills the final build lists:** designing-an-object, fitting-parts, housing-electronics
- **Matches the conventional design:** yes. The case is wider than a minimal one (52 x 65.5mm outside for a 35 x 60mm board) because the lid bosses stand beside the board, not at its corners. That is a choice, not a language limit.

## Design

Pieces:
- Case (`Case`, PETG, FDM): open tub printed floor down, 2mm walls, four standoffs on the board's 52 x 27mm hole pattern (5mm tall, 7.5mm dia) with M2.5 heat-set insert holes (blind), four corner bosses (7.5mm dia, up to the rim, insert holes) for the lid, 2 x 9 pointed vent slots (2mm on 2mm webs) in both long walls, the USB-C opening cut by the plug.
- Lid (`Lid`, PETG, FDM): 2mm plate with a 3mm locating lip 0.3mm inside the walls, notched round the bosses, four M2.5 clearance holes (`clearance(M2_5)`); printed plate down; sits on the rim by a `Datum` seat joint (closure, no `load=`).
- Board (`Pcb`, fr4, process none): 60 x 35 x 1.6mm, M2.5 holes, USB-C socket box flush with the -x edge, a 10mm components envelope, ports `mount`, `usb`, `socket_face`; jointed to the case by its hole pattern (`turn=0`, socket at -x).
- Plug (`Plug`, a Tool): USB_C envelope with 45deg roof, jointed on `pcb.usb`, cut from the case.
- Bought in (docstring BOM): 4 + 4 M2.5 heat-set inserts, 4 M2.5 screws for the board, 4 for the lid.

Options (also in the docstring): (1) snap-fit lid: rejected (a screwdriver was asked for, many cycles, PETG snaps fatigue); (2) self-tapping screws into bare bosses: rejected (wear over many cycles); (3) chosen: lip + screws into heat-set inserts in corner bosses. For the socket: a thinned web (rejected, the flush socket's mouth is 2.5mm in, behind the web) vs a counterbore (chosen, `Plug(counterbore=USB_C.tip_length)`).

Departures from a skill's convention: the skill's example puts bosses at the ends, with an end gap; here the board sits 0.5mm from the USB wall, so the bosses go beside the board (side gap 6.5mm) and the board's corners clear them. The far end gap is 1mm (other edges "take the room the bosses need"; none needed there). The board's own mounting holes are 2.7mm, a bare size (the board's real hole, not a printed one).

## Check items

designing-an-object
- `designing-an-object/intake`: **holds**. `parts/enclosure.py` docstring, Intake list, each line marked given or assumed.
- `designing-an-object/options`: **holds**. Docstring "Options considered": three options and one for the socket; the chosen one and why.
- `designing-an-object/pieces`: **holds**. Case, Lid, Pcb, Plug (Tool); process/material from `project.toml` (fdm, petg), the board `process = "none"`, `material = "fr4"`; `Enclosure(Assembly)` places them with `joint()`.
- `designing-an-object/loads`: **not applicable**. No port carries a load: the case stands on a desk, the lid rests on the rim (a closure, needs none), the board is carried on a hole-pattern port. `aicad build` gives no `load-unsupported` warning.
- `designing-an-object/skills-answered`: **holds**. This section.
- `designing-an-object/checks-pass`: **holds**. `aicad build parts/enclosure.py --root P`: "ok - 13 checks passed", no warnings; `aicad test P`: ok, 2 parts.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Design section, "Departures".

fitting-parts
- `fitting-parts/from-mating-part`: **holds**. Lid screw holes `clearance(self.bolt)` (M2.5); insert holes `insert_hole(self.insert)` with `length + 1mm`; the opening is a `Plug`. The board's own holes are 2.7mm (a bought-in board's real holes, not a printed hole; the skill's board step says "their real size, no printing allowance").
- `fitting-parts/plug-envelope`: **holds**. `self.usb = Cut(self.case, by=self.plug)`; `aicad measure parts/enclosure.py "bbox(enclosure.usb)"` = 2 x 13 x 13.6mm (overmold 12.4mm + 2 x 0.3mm clearance, roof included).
- `fitting-parts/reach`: **holds**. No `opening-too-small` in the build output.
- `fitting-parts/bearing-seat`: **not applicable**. No bearing.
- `fitting-parts/insert-boss`: **holds**. Boss 7.5mm round a 3.5mm insert hole: wall (7.5 - 3.5)/2 = 2mm; check `case`: "the bosses are about 2mm of wall round the insert hole"; blind: check "the insert holes stay blind" (hole 5mm = standoff 5mm, the floor untouched).
- `fitting-parts/press-stated`: **not applicable**. No press fit (inserts are heat-set into a melt-in hole, per `insert_hole()`).
- `fitting-parts/sliding-fit`: **holds**. Lid lip clearance is the param `Lid.gap = 0.3mm`; `gap(self.lid.lip_front, self.case.inside_front, at_least=0.2mm, at_most=0.3mm)`; measured `distance(enclosure.lid.lip_front, enclosure.case.inside_front)` = 0.3mm; `no_interference(lid, case)`; the board 0.5mm / 1mm from the walls (`usb_gap`, `far_gap` params), `no_interference(pcb, case)`.

housing-electronics
- `housing-electronics/board-part`: **holds**. `Pcb`: `process = "none"`, `material = "fr4"`; `joint(self.case.board, self.pcb.mount, turn=0 * deg)` by its hole pattern.
- `housing-electronics/standoffs`: **holds**. `self.standoffs` at `corners(hole_dx, hole_dy, board_x)`: 52 x 27mm, 5mm tall (nothing under the board), with blind M2.5 insert holes (`board_inserts`). `aicad measure parts/enclosure.py "bbox(enclosure.case.board_inserts)"` shows the holes 2 to 7mm in z (standoff top at 7mm).
- `housing-electronics/connectors-declared`: **holds**. `self.port("usb", self.mouth, hardware=USB_C)` on a `Datum.frame` at the mouth, n -x; `joint(self.pcb.usb, self.plug.tip)`.
- `housing-electronics/connector-flush`: **holds** (by counterbore). The socket is flush with the board's edge, so its mouth is 2.5mm in: `aicad measure parts/enclosure.py "distance(enclosure.pcb.usb, enclosure.case.body.left)"` = 2.5mm. `Plug(connector=USB_C, ..., counterbore=USB_C.tip_length)` (6.65mm) counterbores the outside to the mouth; `gap(self.pcb.socket_face, self.case.outside, ..., at_most=usb_gap + wall + 0.1mm)` and the check "the counterbore is at least as deep as the socket's mouth is behind the outer face" pass; no `opening-too-small`. A section through the socket: `out/section-xz0/enclosure-iso.png`.
- `housing-electronics/board-clearance`: **holds**. Check "the board is 0.5mm or more from every inner wall" (usb_gap 0.5, far_gap 1, side_gap 6.5); `no_interference(self.pcb, self.case)`; measured `bbox(enclosure.pcb)` x from -30.25 to 29.75 against inner walls at -30.75 and 30.75.
- `housing-electronics/lid`: **holds**. Locating lip, `Lid.gap` 0.3mm measured by `gap()` as above; screws (`clearance(M2_5)` holes in the lid) into M2.5 inserts in four 7.5mm bosses (about 7 to 7.5mm for M2.5); `components` envelope 51.6 x 33 x 10mm on the board (`bbox(enclosure.pcb.components)`); `no_interference(self.lid, self.pcb)` and `no_interference(self.lid, self.plug)` pass; measured `distance(enclosure.lid, enclosure.plug)` = 1.32mm (the lip clears the roof's apex).
- `housing-electronics/vents`: **holds**. `vents_front`, `vents_back`: nine pointed 2mm slots on a 4mm pitch (2mm webs) in each long wall, centred 13mm above the bed (the board's top face is at 8.6mm; the wall is 6.5mm from the board's edge): `out/enclosure-front.png`, `out/case/enclosure.case-iso.png`.
- `housing-electronics/walls`: **holds**. 2mm walls; `min_wall()` in `Case.checks()` passes; no `thin-wall` warning in the build.

## Measurements

- Board 60 x 35 x 1.6mm: `aicad measure parts/enclosure.py "bbox(enclosure.pcb)"` size (60, 35, 11.6) with the components envelope (60 x 35 x 1.6 plus 10 = 11.6mm).
- M2.5 holes on 52 x 27mm: the board's `corners(52mm, 27mm)`; the standoffs' insert holes `bbox(enclosure.case.board_inserts)` = 55.5 x 30.5mm (a 52 x 27mm pattern plus the 3.5mm hole).
- Board's mounting hole: `enclosure.pcb.mounting.wall.diameter` = 2.7mm.
- Components up to 10mm: `bbox(enclosure.pcb.components)` size (51.6, 33, 10)mm; lid underside to components: the lip's bottom at z 21.6mm over the envelope's top at 18.6mm.
- USB socket flush with the board's edge: `distance(enclosure.pcb.socket_face, enclosure.case.outside)` = 2.5mm behind the outer face, the counterbore 6.65mm deep; `bbox(enclosure.usb)` size (2, 13, 13.6)mm.
- Case: `bbox(enclosure.case)` size (65.5, 52, 24.6)mm; lid `bbox(enclosure.lid)` size (65.5, 52, 5)mm.
- Lip clearance 0.3mm: `distance(enclosure.lid.lip_front, enclosure.case.inside_front)` = 0.3mm.
- 0.4mm nozzle: `[fdm] nozzle = "0.4mm"`, `min_wall = "1.2mm"` in `project.toml`; walls 2mm.

## Friction

- Wanted: to know whether `Plug` exposes its parameters as attributes (`self.plug.counterbore`) for a `check()`. Had to write: a guess that built. Fix: say in the skill that a Plug's params are readable.
- Wanted: to place the lid's bosses with a board that sits 0.5mm from one wall and has corners at the walls. Had to write: a 6.5mm side gap computed by hand (boss 7.5mm - 1.5mm embedded + 0.5mm). Fix: the skill's example puts bosses at the board's ends; a line on where bosses go when the connector wall has only 0.5mm of gap.
- Wanted: `aicad render --section` to keep its own filenames. Had to write: separate `--out` directories per section, or the next render overwrote `out/enclosure-iso.png`. Fix: name the file with the section plane, or say so in `render --help`.
- Wanted: vent slots placed by height above the bed. Had to write: `mid = vent_at - height / 2`, because a face's v is measured from the face's middle (`aicad help frames` says from the centre, with no vents example). Fix: an example for a feature on a side wall at a given height.
- Wanted: the lid screw head recess (countersink or counterbore) for a screw head 4.5mm wide, 2.5mm tall on a 2mm plate. Had to write: plain clearance holes, with the head proud. Fix: say in the skill whether to recess a head, and how.
- Wanted: the `unused-port` info on `socket_face` and `case.outside` not to be silent noise; fixed by using them in a `gap()` (the skill's example does the same). Fix: none needed.

## Renders

- `docs/superpowers/practice/m2d/round-3/enclosure-2/out/enclosure-iso.png`
- `docs/superpowers/practice/m2d/round-3/enclosure-2/out/enclosure-front.png`
- `docs/superpowers/practice/m2d/round-3/enclosure-2/out/enclosure-left.png` (the counterbored opening)
- `docs/superpowers/practice/m2d/round-3/enclosure-2/out/enclosure-top.png`
- `docs/superpowers/practice/m2d/round-3/enclosure-2/out/case/enclosure.case-iso.png` (the case alone)
- `docs/superpowers/practice/m2d/round-3/enclosure-2/out/section-xz0/enclosure-iso.png` (section through the socket)
- `docs/superpowers/practice/m2d/round-3/enclosure-2/out/section-yz0/enclosure-iso.png` (section through the lid's lip and the board)
- `docs/superpowers/practice/m2d/round-3/enclosure-2/out/section-xzm20/enclosure-iso.png`
