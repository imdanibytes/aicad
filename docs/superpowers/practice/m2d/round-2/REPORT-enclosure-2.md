# Circuit board case (enclosure, attempt 2, round 2): FDM, PETG

*(Saved by the controller: the practice agent's write was refused by the harness, so it returned the text; condensed only in layout.)*

## Result

- **Builds:** yes. **Checks passing:** 10/10 (case: `min_wall`, insert holes blind, boss wall, standoff height; enclosure: `no_interference` ×3, board clearance ×2, the socket-mouth `gap()`). `uv run aicad test` passes (2 parts).
- **Warnings:** none open; two `load-across-layers` allowed narrowly: on `case.rim` (a ring rim carrying the lid's few grams in compression, clamped square to the layers; the lint's column-onto-the-bed exemption did not cover a ring face) and on `lid.seat` (a 2mm plate printed flat, pressed square onto its face). Fixed earlier: `load-on-brace` on the board's underside (load changed to `"up"`), `opening-too-small` against the lid (headroom raised so the lid's lip clears the plug's roof), an `unused-port` info (port removed).
- **Edit→build cycles:** 3 after the first build.
- **Skills the final build lists:** designing-an-object, fitting-parts, housing-electronics, mounting-and-bracing.
- **Matches the conventional design:** yes. A tub with a lipped lid screwed into M2.5 heat-set inserts in corner bosses, the board on four standoffs on its own hole pattern, a Plug counterbore for the flush socket, pointed vent slots in both long walls.

## Design

- **Board** (`parts/pcb.py`, fr4, process none): 60 × 35 × 1.6mm, four 2.7mm holes on 52 × 27mm, a USB-C socket flush with the −x edge, a 10mm components envelope; joined to the case by its hole pattern.
- **Case** (fdm, PETG, printed open side up): 67.5 × 53 × 23.6mm, 2mm walls, four 7.5mm standoffs 5mm tall with M2.5 inserts (blind), four 7.5mm corner bosses to the rim with inserts, 9 pointed 2mm slots on a 4mm pitch in each long wall, the USB opening cut by the plug.
- **Lid** (fdm, PETG, printed face down): 2mm plate, a 3mm lip ring 0.3mm inside the wall, notched round the bosses, four `clearance(M2_5)` holes; seated on the rim by a datum.
- **Plug** (a Tool): jointed to the board's `usb` port, `Cut(case, by=plug)`, `counterbore=USB_C.tip_length`.
- **Options:** lip-only (falls off), snaps (the user wants a screwdriver), self-tap bosses (strip over many cycles), screws into heat-set inserts in corner bosses with a locating lip (chosen). The socket is flush with the board's edge, so its mouth is 2.5mm in; a thinned web does not apply, so the counterbore is used.
- **Departures:** (a) 7mm long-side gaps to fit corner bosses beside the board; (b) 15mm headroom for 10mm components, because the counterbore's roof rises about 10mm above the socket's axis (the skill also offers cutting the lid with the plug); (c) plain screw holes in the lid.

## Check items

- designing-an-object: `intake`, `options`, `pieces`, `skills-answered`, `checks-pass`, `measured`, `explained` **hold**; `loads` **holds** (`aicad inspect`: `pcb.underside` +z, `case.board_seat` −z, `case.rim` −z, `lid.seat` −z; the hole-pattern ports carry no load).
- fitting-parts: `from-mating-part` **holds** (inserts 3.5mm from `insert_hole` + 1mm; lid holes 3.2mm from `clearance(M2_5)`; the opening from the Plug; the board's own holes 2.7mm, its real size); `plug-envelope` **holds** (`bbox(enclosure.plug)` 26.65 × 13 × 13.6mm); `reach` **holds** (no `opening-too-small`); `insert-boss` **holds** (2mm wall, holes blind over a 2mm floor); `sliding-fit` **holds** (lip 0.3mm inside the wall; the board 0.5mm from the socket-end wall); `bearing-seat`, `press-stated` **not applicable**.
- housing-electronics: `board-part`, `standoffs` (52 × 27mm measured), `connectors-declared`, `connector-flush` (by the counterbore: `distance(enclosure.pcb.usb, enclosure.case.body.left)` = 2.5mm, `gap(..., at_most=2.51mm)`), `board-clearance` (0.5 / 3 / 7mm), `lid` (lip bottom 20.6mm over components at 18.6mm), `vents` (z 10.1–17.1mm over the board's top at 8.6mm), `walls` **hold**.
- mounting-and-bracing: `load-stated` **holds**; `arm-under-shelf`, `brace-below`, `arm-length`, `wall-fixing`, `shelf-fixing`, `hanging` **not applicable**; `print-orientation` **holds** with the two allowed warnings.

## Measurements

`bbox(enclosure.pcb.board)` 60 × 35 × 1.6mm; standoffs on 52 × 27mm; `bbox(enclosure.pcb.components)` z 8.6–18.6mm; socket flush (`bbox(enclosure.pcb)` and `bbox(enclosure.pcb.board)` both x min −31.25mm); mouth 2.5mm from the outside; `bbox(enclosure.case)` 67.5 × 53 × 23.6mm; vents 2mm wide at z 10.1–17.1mm; lid lip 0.3mm from each wall.

## Friction

- `no_interference(lid, plug)` refuses a Tool; the roof height had to be read from `bbox(plug)`.
- The `load=` convention for a board on standoffs conflicts: the skills say `load="down"` on the board's underside, but that fires `load-on-brace`; `"up"` was a guess. The skill wording and the lint should agree.
- A lid's load on its seat raises `load-across-layers` on a ring face or datum port in compression; two allows were needed.
- Nothing links the lid's screw pattern to the bosses' inserts except shared arithmetic.
- Section renders overwrite the plain ones; a section's `front` view shows the outside.

## Renders

`docs/superpowers/practice/m2d/round-2/enclosure-2/out/` (iso, front, top, and sections through the socket, the bosses, the standoffs, the socket-end wall and a plan at z = 12mm).
