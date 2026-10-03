# Circuit board case (enclosure, attempt 2, round 1): FDM, PETG

## Result

- **Builds:** yes
- **Checks passing:** 13/13 (case: min_wall, self-tap floor, self-tap boss wall, insert boss wall, insert floor, vents above the board; assembly: no_interference x3 (board/case, lid/case, lid/board), board 0.5mm from the walls, bosses clear the board, socket flush so the plug counterbores, the socket mouth gap)
- **Warnings:** none. (One `opening-too-small` appeared mid-way and was fixed, not allowed; see cycles.)
- **Edit->build cycles:** 4 (1: `clearance(M2_5)` gave `unknown-hardware`, no ISO 273 data for a custom Bolt: found from the error text, used `fit(M2_5.d, "clearance")`; 2: a check of mine did `abs()` on a Quantity, TypeError: deleted the pointless check; 3: `opening-too-small`, the plug's 45deg roof (peak 19.28mm) reached the lid plate: found by measuring `bbox(enclosure.plug)`, raised the case to 20.6mm and added `Cut(self.lid, by=self.plug)`; 4: ok.) The very first build (before cycle 1) was the initial write.
- **Skills the final build lists:** designing-an-object, fitting-parts, housing-electronics
- **Matches the conventional design:** yes. A tub on four standoffs, the board a bought-in FR4 part jointed by its hole pattern, the lid with a lip screwed into heat-set inserts in corner bosses, pointed vents, and the USB-C opening cut by a counterboring Plug. Departures are small (see Design).

## Design

Pieces:
- Case (PETG, FDM): tub printed open side up, 2mm walls, 65 x 52 x 20.6mm. Four 7mm standoffs 4mm tall on the board's 52 x 27mm pattern with blind self-tap holes (2.25mm); four 7.5mm corner bosses to the rim with blind M2.5 heat-set insert holes (3.5mm x 5mm); six pointed 2mm vent slots in each long wall.
- Lid (PETG, FDM): 2mm plate, 3mm lip ring 1.6mm thick, 0.3mm inside the wall, notched round the bosses; four clearance holes (2.8mm), printed plate down.
- Board (FR4, `process = "none"`): 60 x 35 x 1.6mm, four 2.7mm holes, a USB-C socket box flush with its -x edge, a 10mm components envelope. It joins the case by its hole pattern (`joint(case.board, pcb.mount)`).
- Plug (a Tool): `Plug(connector=USB_C, point=..., counterbore=USB_C.tip_length)` jointed to the board's `usb` port; cuts the case (and grazes the lid's lip).

Options considered (also in the docstring): lid on inserts in corner bosses (chosen); snap lid; lid screwed into the board's own standoffs; a thinned web for the USB opening instead of a counterbore. I chose a counterbore because the socket is flush with the board's edge (given), so its mouth is 0.5mm + 2mm = 2.5mm behind the outside.

The corner bosses sit beside the board's long edges (side gap 6.5mm) so the USB end can sit 0.5mm from its wall; that makes the case wider (52mm for a 35mm board) than the skill's example, which puts the bosses beyond the board's ends. The board takes self-tap holes (rarely removed) and the lid takes inserts (many cycles), a split the skill allows. M2.5 is not in the catalog: I built a `Bolt` and an `Insert` from ISO 4762 dimensions and typical insert numbers (assumed).

## Check items

- `designing-an-object/intake`: **holds**. The docstring of `parts/enclosure.py` lists purpose, load, size, process, material, tools, fixings, looks, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists four options, the chosen one and why.
- `designing-an-object/pieces`: **holds**. Case, Lid and Board are separate Parts, each with process and material (project default fdm/petg; the board "none"/"fr4"); `Enclosure` is an Assembly with no body (`aicad inspect`).
- `designing-an-object/loads`: **not applicable**. No port carries a load: the box holds a 20g board and hangs from nothing. The ports are the board's mount, the lid seat, the USB mouth.
- `designing-an-object/skills-answered`: **holds**. Every item below is answered.
- `designing-an-object/checks-pass`: **holds**. `uv run aicad build parts/enclosure.py --root P` prints `ok — 13 checks passed`, no diagnostics; `uv run aicad test P` prints `ok — 1 part passed`.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Design lists the departures: bosses beside the board, the lid cut by the plug, hand-built M2.5 hardware.
- `fitting-parts/from-mating-part`: **holds**, with one caveat. Lid holes `fit(self.bolt.d, "clearance")` (measured 2.8mm); inserts `insert_hole(M2_5_HEATSET)` (3.5mm, measured); self-tap `M2_5.d - 0.25mm` (2.25mm measured); the USB opening is the Plug. The board's own holes are a literal 2.7mm (a bought-in part, its real size). `clearance()` could not be used for M2.5 (see Friction).
- `fitting-parts/plug-envelope`: **holds**. `self.usb = Cut(self.case, by=self.plug)`; `bbox(enclosure.case.cut_by[plug])` = 2 x 13 x 13.6mm through the wall.
- `fitting-parts/reach`: **holds**. The build has no `opening-too-small` warning (the earlier one is fixed).
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **holds**. Insert boss 7.5mm round a 3.5mm hole = 2mm wall (check "a boss round an insert keeps about 2mm of wall"); the insert hole is 5mm into a boss 18.6mm tall, blind (check "the insert holes stay blind..."). The self-tap standoff is 7mm round a 2.25mm hole: wall 2.375mm, at least the hole's diameter (check "the standoff's wall round the self-tap hole...").
- `fitting-parts/press-stated`: **not applicable**. There is no press fit; the inserts are melted in and the self-tap holes are stated by a check.
- `fitting-parts/sliding-fit`: **holds**. The lid's lip is 0.3mm inside the wall (param `gap`, `no_interference(lid, case)` passes); the board is 0.5mm from the walls (check "the board is 0.5mm or more from every inner wall").
- `housing-electronics/board-part`: **holds**. `Board` has `process = "none"`, `material = "fr4"` (in `project.toml`); `joint(self.case.board, self.pcb.mount, turn=0 * deg)`; `bbox(enclosure.pcb)` x -30..30, so its socket end is at the -x wall.
- `housing-electronics/standoffs`: **holds**. Standoffs are 4mm tall on the 52 x 27mm pattern: `enclosure.case.board_holes[0]` at (-26, -13.5), `[3]` at (26, 13.5); self-tap, blind (4mm into a 4mm standoff over the 2mm floor).
- `housing-electronics/connectors-declared`: **holds**. `port("usb", self.mouth, hardware=USB_C)` on a `Datum.frame` at the socket's mouth, a `Plug` jointed by `joint(self.pcb.usb, self.plug.tip)`.
- `housing-electronics/connector-flush`: **holds**, by the counterbore. `aicad measure parts/enclosure.py "distance(enclosure.pcb.usb, enclosure.case.body.left)"` = 2.5mm; the Plug has `counterbore=USB_C.tip_length`; there is no `opening-too-small` warning; a `gap()` pins the 2.5mm and a check states why it is over `max_recess`.
- `housing-electronics/board-clearance`: **holds**. The check "the board is 0.5mm or more from every inner wall (typical)"; `no_interference(self.pcb, self.case)` passes.
- `housing-electronics/lid`: **holds**. A lip 0.3mm inside the wall, four 7.5mm bosses (the skill says 8 to 9mm for M3; M2.5's insert is smaller: 2mm of wall), screws into inserts; the components envelope `bbox(enclosure.pcb.components)` is 46 x 29 x 10mm at z 7.6..17.6 and `no_interference(self.lid, self.pcb)` passes.
- `housing-electronics/vents`: **holds**. Six pointed 2mm slots on a 4mm pitch (2mm webs) in each long wall, at z 10.1..15.1+point, above the board's top at 7.6mm; check "the vents sit above the board's top and below the rim"; the front render `out/enclosure-front.png`.
- `housing-electronics/walls`: **holds**. 2mm walls everywhere; `min_wall()` passes; no thin-wall warning.

## Measurements

- Board 60 x 35 x 1.6mm: `aicad measure parts/enclosure.py "bbox(enclosure.pcb.board)" --root P` = size (60, 35, 1.6)mm.
- Holes on 52 x 27mm: `enclosure.case.board_holes[0].wall.diameter` at (-26, -13.5) and `[3]` at (26, 13.5): 52 x 27mm.
- Components up to 10mm: `bbox(enclosure.pcb.components)` size (46, 29, 10)mm.
- USB-C socket flush with the edge: `bbox(enclosure.pcb.socket)` min x -30mm = the board's edge; the mouth is 2.5mm behind the outside (`distance(enclosure.pcb.usb, enclosure.case.body.left)` = 2.5mm) and the counterbore reaches it.
- Case: `bbox(enclosure.case)` = 65 x 52 x 20.6mm; the lid: z 17.6 to 22.6mm.
- Fixings: `enclosure.case.board_holes[0].wall.diameter` 2.25mm; `enclosure.case.lid_inserts[0].wall.diameter` 3.5mm; `enclosure.lid.screws.wall.diameter` 2.8mm.

## Friction

- Wanted: `clearance(M2_5)` for the lid's M2.5 holes, and `M2.5` in the catalog. Had to write: a hand-made `Bolt("M2.5", ...)` and `Insert(...)` (constructor fields found by trial and `dataclasses.fields`, not documented), and `fit(M2_5.d, "clearance")`. Fix: add M2.5 (and M2) to the catalog, or document `Bolt(...)`/`Insert(...)` and a way to give `clearance()` ISO data for a custom bolt in `project.toml`.
- Wanted: to know the pointed Plug's roof height. Had to write: measure `bbox(enclosure.plug)` after an `opening-too-small` against my lid. Fix: housing-electronics could say a 45deg roof on the 13mm overmold rises 6.5mm above its top, so the case needs about 13mm of headroom over the board.
- Wanted: bosses at the corners with the board 0.5mm from the USB wall. Had to write: bosses beside the long edges (a wide case). Fix: the skill's example only shows bosses beyond the board's ends; say how a small case with the board near a wall places its bosses (or use the standoffs).
- Wanted: a section render through the socket under `out/` next to the plain renders. Had to write: separate `--out` dirs, since `--section` overwrites `enclosure-iso.png`. Fix: name section renders by plane (`enclosure-iso-xz0.png`).
- Wanted: to measure a pattern's holes with `[0]`. Had to write: `board_holes[0].wall.diameter`; `holes[0].side.diameter` and `distance(a[0], a[2])` fail with a bare caret and no message. Fix: say what path was not understood.

## Renders

- `docs/superpowers/practice/m2d/round-1/enclosure-2/out/enclosure-iso.png`
- `docs/superpowers/practice/m2d/round-1/enclosure-2/out/enclosure-front.png`
- `docs/superpowers/practice/m2d/round-1/enclosure-2/out/enclosure-left.png` (the USB-C opening)
- `docs/superpowers/practice/m2d/round-1/enclosure-2/out/enclosure-top.png`
- `docs/superpowers/practice/m2d/round-1/enclosure-2/out/section-xz/enclosure-iso.png` and `enclosure-front.png` (section xz:0)
- `docs/superpowers/practice/m2d/round-1/enclosure-2/out/section-yz/enclosure-iso.png` and `enclosure-front.png` (section yz:0)
