# Circuit board case (enclosure, attempt 1, round 2): FDM, PETG

*(Saved by the controller: the practice agent's write was refused by the harness, so it returned the text.)*

## Result

- **Builds:** yes
- **Checks passing:** 16/16 (`min_wall`; insert holes blind; boss wall round an insert; `no_interference` of board/case, lid/case, lid/board; four board-edge `gap()`s of at least 0.5mm; boss clearance to the board's long edges; lid lip 0.2 to 0.3mm clear of the wall; lip above the plug's roof; vents above the board; lip above the components' envelope; the socket's mouth `gap()`). `uv run aicad test` also passes (2 parts).
- **Warnings:** none (JSON `diagnostics` is `[]`: no `opening-too-small`, no `thin-wall`, no `deprecated`).
- **Edit->build cycles:** 5 builds including the first. Failures: (1) `Plug(point=USB_C.overmold_w/2 + clear)` gave `bad-feature-args` ("point must be from 0mm to half the narrower box's width"); fixed by `point=USB_C.tip_w/2 + clear` from the error text. (2) A `gap()` from the lid's `lip.right` to the case's inner wall measured 63.2mm, because `joint(case.rim, lid.seat)` flips the lid over, so the lip face that lands at +x is `lip.left`; found from 63.2 = 31.45 + 31.75, confirmed with `aicad measure` (0.3mm). The other two edits only added things (inner-wall and board-edge ports with `gap()` checks, a loaded seat port, more checks).
- **Skills the final build lists:** designing-an-object, fitting-parts, housing-electronics, mounting-and-bracing
- **Matches the conventional design:** yes. A tub with four standoffs on the board's 52 x 27mm pattern (M2.5 heat-set inserts), four M2.5 heat-set corner bosses to the rim, a lid with a notched locating lip screwed down, a counterbored USB-C opening, pointed vent slots in both long walls. The departures from the skill's convention are under Design.

## Design

Pieces (in `docs/superpowers/practice/m2d/round-2/enclosure-1/`):
- `pcb` (`parts/pcb.py`): the board, fr4, `process = "none"`, bought in. 60 x 35 x 1.6mm, four 2.7mm holes on 52 x 27mm, a USB-C socket flush with the -x short edge (`overhang = 0`), a 10mm components' envelope box. Ports: `mount` (hole pattern, `hardware=M2_5`), `usb` (a `Datum.frame` at the mouth, `hardware=USB_C`), `socket_face`, and the four edge faces. It joins the case by its hole pattern: `joint(case.board, pcb.mount, turn=0deg)`.
- `case`: PETG (project default), printed open side up. 67.5 x 52 x 23.6mm, 2mm walls, four 5mm standoffs 7.5mm across with M2.5 heat-set holes (`insert_hole`, 1mm deeper, blind), four 7.5mm corner bosses to the rim with inserts, 9 pointed 2mm vent slots on a 4mm pitch in each long wall. It meets the lid at `rim`.
- `lid`: PETG, printed plate down. 2mm plate, 3mm lip 1.6mm thick, 0.3mm inside the wall, notched round the bosses, four `clearance(M2_5)` holes. Joined by `joint(case.rim, lid.seat)`.
- `plug`: a `Tool`, `Plug(connector=USB_C, clearance=0.3mm, point=tip_w/2+clear, counterbore=USB_C.tip_length)`, jointed to `pcb.usb` and cut from the case (`Cut(self.case, by=self.plug)`).
- Bought in and not modelled (named in the docstring): 8 M2.5 brass heat-set inserts, 4 M2.5 x 6 screws for the board, 4 for the lid.

Options (also in the docstring): lip-only or snap lid (rejected: the user wants a screwdriver and many cycles); self-tapping lid bosses (rejected: wear); heat-set inserts in four corner bosses (chosen); a 1.2mm web in front of the socket (needs a socket standing out past the edge; this one is flush, so its mouth is 2.5mm in) against a counterbore (chosen); two lid screws at the far end only (rejected: the lid lifts at the cable end).

Departures from a skill's convention: (a) the corner bosses sit beside the board (6.5mm from its long edges), not at its ends, because the USB end has only 0.5mm to the wall, so the case is 52mm deep instead of about 44mm; (b) the board's own holes are a bare 2.7mm (the board is bought in; the skill's example does the same with 3.2mm); (c) a `check()` computes the roof's apex because `no_interference(lid, plug)` refuses a Tool (see Friction).

## Check items

- `designing-an-object/intake`: **holds**. The docstring of `parts/enclosure.py` lists purpose, what it carries, looks and constraints, each marked given or assumed.
- `designing-an-object/options`: **holds**. Five options in the docstring, the chosen one and why.
- `designing-an-object/pieces`: **holds**. `Pcb`, `Case`, `Lid` are each one Part (fr4/none on the board, fdm/petg from `project.toml` for the others); `Enclosure` is an Assembly with no body; the `Plug` is a Tool.
- `designing-an-object/loads`: **holds**. The board is carried on a hole-pattern port (`case.board`), so `self.port("seat", self.standoffs.top, load="down")` states the load on a face port at the same interface; `aicad inspect` shows `enclosure.case.seat ... load -z (down)`. The case rests on a desk and is not fixed: no other port carries or is carried.
- `designing-an-object/skills-answered`: **holds**. This section.
- `designing-an-object/checks-pass`: **holds**. `aicad build` gives `ok — 16 checks passed`, no warning; `aicad test` passes.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Design lists the departures and why.
- `fitting-parts/from-mating-part`: **holds**. Lid screw holes `clearance(self.bolt)` (M2_5); standoff and boss inserts `insert_hole(M2_5_HEATSET)`; the USB opening a `Plug`. The board's own 2.7mm holes are bare: they are the bought-in board's, not a hole in a printed part.
- `fitting-parts/plug-envelope`: **holds**. `self.usb = Cut(self.case, by=self.plug)`; `bbox(enclosure.case.cut_by[plug])` = 2 x 13 x 13.6mm.
- `fitting-parts/reach`: **holds**. No `opening-too-small` warning.
- `fitting-parts/bearing-seat`: **not applicable**. No bearing.
- `fitting-parts/insert-boss`: **holds**. `boss_d` 7.5mm round a 3.5mm hole: 2.0mm of wall; holes stay blind (2mm of floor).
- `fitting-parts/press-stated`: **not applicable**. No press fit; the inserts are heat-set.
- `fitting-parts/sliding-fit`: **holds**. `gap(self.lid.lip_far, self.case.inner_far, at_least=0.2mm, at_most=0.3mm)` passes (`distance(enclosure.lid.lip_far, enclosure.case.inner_far)` = 0.3mm). The board drops in with 0.5mm to the walls.
- `housing-electronics/board-part`: **holds**. `Pcb` has `process = "none"`, `material = "fr4"`, jointed by its hole pattern.
- `housing-electronics/standoffs`: **holds**. 4 standoffs 5mm tall on the 52 x 27mm pattern (`board_inserts[0]` centre (-27.25, -13.5), `[3]` (24.75, 13.5)); heat-set inserts, blind.
- `housing-electronics/connectors-declared`: **holds**. `self.port("usb", self.mouth, hardware=USB_C)`; `joint(self.pcb.usb, self.plug.tip)`.
- `housing-electronics/connector-flush`: **holds**, by the counterbore branch: `distance(enclosure.pcb.usb, enclosure.case.body.left)` = 2.5mm (behind the 2mm wall and the 0.5mm gap; the counterbore reaches the mouth), and the `gap()` check passes. No `opening-too-small` warning.
- `housing-electronics/board-clearance`: **holds**. Four `gap(..., at_least=0.5mm)` checks: 0.5mm at the USB end, 3mm far end, 6.5mm front and back; `no_interference(self.pcb, self.case)` passes.
- `housing-electronics/lid`: **holds**. Locating lip 0.3mm inside the wall, notched round the bosses, screws into M2.5 inserts in 7.5mm bosses; `distance(enclosure.lid, enclosure.pcb)` = 4.56mm; the lip clears the plug's roof by 0.32mm.
- `housing-electronics/vents`: **holds**. 2 x 9 pointed slots, 2mm wide on a 4mm pitch, both long walls, z 10.6 to 17.6mm, above the board's top at 8.6mm.
- `housing-electronics/walls`: **holds**. 2mm walls, `min_wall()` passes; the opening is counterbored, not thinned.
- `mounting-and-bracing/load-stated`: **holds**. The board on the standoffs states `load="down"` on `case.seat`.
- `mounting-and-bracing/arm-under-shelf`, `brace-below`, `arm-length`, `wall-fixing`, `shelf-fixing`, `hanging`: **not applicable** (not a bracket, shelf, wall-mounted or hanging object); no `port-obstructed` or `load-on-brace` warning.
- `mounting-and-bracing/print-orientation`: **not applicable** as a bracket check; the case prints open side up; no `load-across-layers` warning.

## Measurements

- Board 60 x 35 x 1.6mm: `bbox(enclosure.pcb.board)`.
- Four M2.5 holes on 52 x 27mm: `bbox(enclosure.case.board_inserts[0])` and `[3]`.
- Components up to 10mm: `bbox(enclosure.pcb.components)` z 8.6 to 18.6mm; lid underside 20.6mm; `distance(enclosure.lid, enclosure.pcb)` = 4.56mm.
- Socket flush with the short edge: `bbox(enclosure.pcb.socket)` min x = `bbox(enclosure.pcb.board)` min x = -31.25mm.
- USB with the case closed: mouth 2.5mm in, counterbored opening 2 x 13 x 13.6mm; lid 0.32mm clear of its roof.
- Case 67.5 x 52 x 23.6mm (25.6mm with the lid); `mass(enclosure.case)` 24.8g.

## Friction

- `no_interference(self.lid, self.plug)` refuses a Tool, so the lid-above-roof rule needed a computed `check()` plus a `distance` measure. Fix: say so in the skill and name the measure.
- `Plug(point=...)` is limited to half the tip's width; the counterbore text should give an accepted `Plug(...)` line.
- `joint` flips the moving part, so its `+x` face lands at `-x` (`lip.right` measured 63.2mm); `help frames` should say so.
- No guidance for corner bosses when the socket is on a short edge.
- Section renders overwrite the plain ones; which view shows the cut is undocumented.
- `mounting-and-bracing` is listed because a board-on-standoffs `load=` was required; nearly all its items are not applicable.
- Shell inner faces are not measurable paths (`case.cavity.inner(x)` is `bad-expression`); a port was needed.

## Renders

`docs/superpowers/practice/m2d/round-2/enclosure-1/out/` (iso, front, left, and sections `section-xz_0/`, `section-xz_21.75/`, `section-yz_-32.5/`, `section-yz_0/`).
