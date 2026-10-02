# Circuit board case (enclosure, attempt 1, round 1): FDM, PETG

## Result

- **Builds:** yes
- **Checks passing:** 9/9 (case: min_wall, insert holes blind, boss wall; assembly: no_interference x3, board 0.5mm from walls, board clears corner bosses, socket gap); `aicad test` passes (2 parts)
- **Warnings:** none in the final build
- **Edit->build cycles:** 5 (1: `unknown-hardware`, `clearance()` has no ISO 273 data for a custom M2.5 Bolt, fixed with `fit(bolt.d, "clearance")`; 2: `opening-too-small`, the counterbore plug's 45deg roof apex hit the lid lip, found by `measure bbox(plug)` vs `bbox(lid)`, raised headroom 12 -> 14; 3: still hit by 0.2mm, apex is at z 20.28, headroom 15; 4: `bad-port` for `load=` on a hole-pattern port, reverted; 5: clean)
- **Skills the final build lists:** designing-an-object, fitting-parts, housing-electronics
- **Matches the conventional design:** partially. Board on 5mm standoffs with heat-set inserts, counterbored USB opening, pointed vents, lipped lid on four corner bosses, all as the skill. Short of yes because the M2.5 hardware is not in the catalog (language/guidance: custom Bolt/Insert, clearance() refuses it, bare typical numbers for the insert) and the case is bigger than needed (53mm deep, 7mm side gaps) to keep the four corner bosses clear of the board (the author).

## Design

Pieces:
- `pcb` (fr4, process none): bought in; joins the case by its 4-hole pattern (`joint(case.board, pcb.mount, turn=0deg)`), M2.5 screws into inserts.
- `case` (PETG, FDM): open tub, floor on the bed, 5mm standoffs with M2.5 heat-set inserts, four corner bosses with inserts for the lid, 9 pointed vent slots in each long wall, USB opening counterbored by the plug.
- `lid` (PETG, FDM): 2mm plate, plate down, 3mm lip 0.3mm inside the wall, notched round the bosses, four M2.5 clearance holes; joined by `joint(case.rim, lid.seat)`.
- `plug` (Tool): USB-C envelope, jointed to `pcb.usb`, cut from the case.

Options: (1) snap lid, rejected, the user asked for a screw; (2) self-tap screws, rejected, "many times"; (3) inserts + screws, chosen. For the socket flush with the board's edge: thin web (needs the socket standing out, it does not) vs counterbore with the plug's overmold, chosen (skill's table).

Departures: M2.5 is not in the catalog, so `M25` is a custom `Bolt` and `M25_HEATSET` a custom `Insert` (3.5mm hole, 4mm long, typical, assumed); the insert boss is 7.5mm (2mm wall round 3.5mm), not the skill's 8 to 9mm (that is for M3). The lid screw hole is `fit(M25.d, "clearance")` (2.8mm) not `clearance()`. Headroom is 15mm (not the skill's example 12) because the counterbore's 45deg roof is 13mm wide, so its apex stands 6.5mm over its box.

## Check items

- `designing-an-object/intake`: **holds**. The docstring of parts/enclosure.py lists each item, given or assumed.
- `designing-an-object/options`: **holds**. Docstring: three options, chosen one, and the socket options.
- `designing-an-object/pieces`: **holds**. pcb, case, lid (and a plug Tool), each with process and material (project.toml, pcb.py `process = "none"`, `material = "fr4"`); an Assembly places them.
- `designing-an-object/loads`: **not applicable**. The only carried thing is a 10g board on hole-pattern ports; `load=` on a hole-pattern port is a `bad-port` error (tried), and no face port carries a load.
- `designing-an-object/skills-answered`: **holds**. This section.
- `designing-an-object/checks-pass`: **holds**. `uv run aicad build parts/enclosure.py --root P`: ok, 9 checks passed, no warning.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Design, departures paragraph.
- `fitting-parts/from-mating-part`: **holds**. Board holes 2.7mm = M2.5 close hole (pcb.py `hole_d`, the board's own); inserts by `insert_hole(M25_HEATSET)`; lid holes `fit(self.bolt.d, "clearance")` (measured 2.8mm); USB by Plug. The 2.7 and the insert's 3.5/4 are typical numbers because the catalog lacks M2.5.
- `fitting-parts/plug-envelope`: **holds**. `self.usb = Cut(self.case, by=self.plug)` in Enclosure.build; `bbox(enclosure.case.cut_by[plug])` = 2 x 13 x 13.6mm.
- `fitting-parts/reach`: **holds**. Final build has no opening-too-small warning.
- `fitting-parts/bearing-seat`: **not applicable**. No bearing.
- `fitting-parts/insert-boss`: **holds**. Boss 7.5mm round a 3.5mm hole = 2mm wall; checks "the bosses keep about 2mm of wall" and "the insert holes stay blind over a wall-thick floor" (floor 2 + standoff 5 - hole 5 >= 2) pass.
- `fitting-parts/press-stated`: **not applicable**. No press fit.
- `fitting-parts/sliding-fit`: **holds**. Lid lip `gap` param 0.3mm per side; board `usb_gap`/`end_gap`/`side_gap` params with the check "board 0.5mm or more from every inner wall"; `no_interference(lid, case)`, `(lid, pcb)`, `(pcb, case)`.
- `housing-electronics/board-part`: **holds**. parts/pcb.py `Pcb`: process none, material fr4; `joint(self.case.board, self.pcb.mount, turn=0 * deg)`.
- `housing-electronics/standoffs`: **holds**. One `Cylinder.at_each(corners(52, 27))`, 5mm tall (nothing underneath the board), heat-set inserts, blind (check passes); the holes land on the board's 52 x 27 pattern via the joint.
- `housing-electronics/connectors-declared`: **holds**. `self.port("usb", self.mouth, hardware=USB_C)` on a `Datum.frame` at the mouth; `joint(self.pcb.usb, self.plug.tip)`.
- `housing-electronics/connector-flush`: **holds**. `aicad measure parts/enclosure.py "distance(enclosure.pcb.usb, enclosure.case.body.left)"` = 2.5mm (flush with the board edge, 0.5 + 2); handled by `Plug(counterbore=USB_C.tip_length)`; the gap() check is named "the socket's mouth is 2.5mm behind the outside, reached by the counterbore" (gap at most 2.51mm); no opening-too-small warning. Section render: out/section-usb/enclosure-iso.png.
- `housing-electronics/board-clearance`: **holds**. check "the board is 0.5mm or more from every inner wall" (0.5 / 3 / 7mm) and `no_interference(pcb, case)` pass.
- `housing-electronics/lid`: **holds with a departure**. Lip 0.3mm inside the wall, 1.6mm lip wall, screws into inserts in corner bosses; bosses are 7.5mm, not 8 to 9, because M2.5 inserts are smaller (2mm wall kept). `Pcb.components` is a 10mm envelope; `no_interference(lid, pcb)` and `(lid, case)` pass.
- `housing-electronics/vents`: **holds**. 9 pointed 2mm slots on a 4mm pitch (2mm webs) in each long wall, at 6mm above the board's top, cut after the Shell, overshooting 1mm; the side gap is 7mm so they are clear of the board. Render: out/enclosure-iso.png.
- `housing-electronics/walls`: **holds**. `min_wall()` passes in the case's checks, no thin-wall warning; walls 2mm, lip 1.6mm.

## Measurements

- Board 60 x 35 x 1.6mm: `aicad measure parts/enclosure.py "bbox(enclosure.pcb)"` = x 60, y 35, z 11.6mm (1.6 board + 10 components).
- Hole pattern 52 x 27mm: parameters `hole_dx`, `hole_dy`, and the standoffs and insert holes follow by the joint; `no_interference(pcb, case)` passes.
- Socket flush with the board edge: `distance(enclosure.pcb.usb, enclosure.case.body.left)` = 2.5mm from the outside, opening counterbored: `bbox(enclosure.case.cut_by[plug])` = 2 x 13 x 13.6mm.
- Components up to 10mm: `Pcb.parts_h` = 10mm; lid clears it, the lid's underside at z 22.6 vs components' top 18.6.
- Case outer: `bbox(enclosure.case)` = 67.5 x 53 x 22.6mm.

## Friction

- Wanted: an M2.5 screw and heat-set insert from `aicad catalog`, and `clearance(M25)`. Had to write: a custom `Bolt` and `Insert` (guessed from the signature, which I found by `inspect.signature`, not from docs), and `fit(bolt.d, "clearance")` since `clearance()` errors `unknown-hardware`. Fix: the catalog gets M2 to M2.5 and their inserts, or the skills document how to declare a Bolt/Insert and that clearance() needs ISO data.
- Wanted: to state a load on the board's mounting. Had to write: nothing (a hole-pattern port refuses `load=`). Fix: the designing-an-object `loads` item and a skill say what to do for a light, carried-on-holes part.
- Wanted: the plug's roof not to depend on the overmold's width. Had to write: a taller case (headroom 15) so the 13mm-wide 45deg roof clears the lid lip. Fix: `Plug(point=)` per box, or the skill notes that a counterbore's pointed roof rises ~6.5mm.
- Wanted: renders of several sections without them overwriting each other. Had to write: `--out` to a different folder per section. Fix: name section renders by the plane and offset.
- Wanted: the housing skill to say where lid bosses go on a board that fills the case. Had to write: 7mm side gaps (a case wider than necessary). Fix: a rule for the bosses' placement relative to the board's corners.

## Renders

- `docs/superpowers/practice/m2d/round-1/enclosure-1/out/enclosure-iso.png`
- `docs/superpowers/practice/m2d/round-1/enclosure-1/out/enclosure-front.png`
- `docs/superpowers/practice/m2d/round-1/enclosure-1/out/section-usb/enclosure-iso.png` (xz:0, through the socket and opening)
- `docs/superpowers/practice/m2d/round-1/enclosure-1/out/section-yz/enclosure-iso.png` (yz:-1.25, through the board's middle)
