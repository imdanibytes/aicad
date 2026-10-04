# Controller box (session fasteners_m4-2): fdm, PETG

## Result

- **Builds:** yes. `aicad build parts/controller_box.py` gives "ok — 16 checks passed"; `aicad test` gives "ok — 2 parts passed".
- **Checks passing:** 16/16. These are 11 the project had plus 5 I added. The 11 are min_wall, insert holes blind over a wall-thick floor, 2mm of wall round each insert, 4 no_interference (pcb/base, lid/base, lid/pcb, lid/plug), the lid-lip gap(), board 0.5mm from the walls, bosses clear of the board's long edges, and counterbore reaches the mouth. The 5 new ones are the drilled-out board holes clear the M4 screw by 0.3mm or more, the holes leave 1mm or more of board to its edge, the footprint is no larger than 71.5 x 70mm, bosses and standoffs stay 0.5mm or more apart, and each M4 screw engages 6mm or more of its insert and stops short of the hole's bottom.
- **Warnings:** none. The build prints no warning or deprecated diagnostic. No `allow()` is used.
- **Edit->build cycles:** 3.
  1. The first edit (M3 to M4 everywhere, with new checks) failed with `TypeError: unsupported operand type(s) for ** or pow(): 'Quantity' and 'int'`. I found it from the build's own error line, which names the file line of the new check. Fixed by computing the boss-to-standoff distance in plain floats (`math.hypot` over `/ mm`).
  2. That build was ok.
  3. A docstring-only edit, so the compare numbers cited in it match the real compare.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, fitting-parts, housing-electronics.
- **Matches the conventional design:** yes. The conventional M4 version of this box is the same box with M4 inserts, bosses and standoffs scaled to keep about 2mm of wall, a 10mm boss, with the board drilled out and left in place. That is what I built.
  - Gap in the guidance: the housing skill's numbers name only M3 (8 to 9mm) and M2.5 (7 to 7.5mm) bosses. The M4 boss size (10mm) I derived from the 5.6mm catalog hole plus 2 x 2mm of wall (the rule). No skill states it.
  - The user's `.gitignore` has three lines (`out/`, `.aicad/`, `__pycache__/`), not the brief's two. I kept it, as the task says to keep what is not asked to change.

## Design

The pieces, all unchanged in structure from the project:
- **Base** (PETG, fdm): an open tub, 71.5 x 70 x 30mm, with 2mm walls and floor from `Shell`. It has four 10mm standoffs on the board's 58 x 38mm pattern, four 10mm corner bosses to the rim, pointed vent slots, and a USB-C opening cut by the Plug. M4 heat-set inserts (5.6mm hole, 9.1mm blind) sit in both the standoffs and the bosses.
- **Lid** (PETG, fdm): a 2.5mm plate with a locating lip 0.3mm inside the walls, notched round the bosses, with four 4.8mm M4 clearance holes from `clearance(M4)`. It seats on the base rim with `joint(base.rim, lid.seat)`, a closure, so no `load=`.
- **Board** (fr4, process none, bought in): it sits on the standoffs by `joint(base.board, pcb.mount)` on its hole pattern, with its weight on `underside` `load="up"`. Its holes are drilled out from 3.2mm to 4.5mm (ISO 273 medium).
- **Plug** (tool): the USB-C envelope, counterbored and pointed, cuts the base.
- **Fasteners (bought in, named in the docstring BOM):** 8 M4 heat-set inserts and 8 M4 x 10mm pan-head screws, 4 for the board and 4 for the lid.

What changed from M3 to M4:
- **Board part:** `bolt` is M4 and `hole_d` goes 3.2 to 4.5mm. Pattern, size and position are untouched.
- **Base:** `insert` is `M4_HEATSET`, `standoff_d` goes 8 to 10mm, `boss_d` goes 9 to 10mm, and `boss_inset` goes 5 to 5.5mm so the boss still runs 1.5mm into both walls.
- **Lid:** `bolt` is M4, `boss_d` is 10mm, and `boss_inset` is 5.5mm.
- **Assembly:** M4 throughout. It gains `screw_length` (10mm) and `shelf_width` / `shelf_depth` (71.5 / 70mm, the M3 box's footprint) for the new checks.

Options considered (in the docstring):
- **M4 in the same footprint, board drilled out (chosen).** The room exists. The corner bosses stand 2.0mm from the board's long edges and the standoffs 0.51mm clear of the bosses. The standoffs run 1mm into the walls, as the bosses already did.
- **A bigger box.** This is the only way to give the M4 more room. It is ruled out by the user's "no more room on the shelf". The compare gave: `aicad compare parts/controller_box.py --option "grown parts/controller_box.py -o side_room=12.5mm"` is 71.5 x 70 x 32.5mm, 102.747g, 16/16 checks against 71.5 x 74 x 32.5mm, 104.998g, with the footprint check failing.
- **Moving the board to make room.** Ruled out: the board must stay exactly where it is.
- **Keeping 8 / 9mm bosses.** These would leave 1.2 / 1.7mm of wall round the 5.6mm hole, which fails the project's own 1.8mm wall check.

Departures from a skill's convention:
- The board's holes are 4.5mm (a drilled-out board is not printed, so there is no printing allowance), where `clearance()` would give 4.8mm. This is the user's instruction to drill the holes out.
- The board's screw heads (M4 pan head 7mm) now reach the board's edge, and overlap the assumed components envelope's corner by about 3 x 3mm. The M3 heads (5.5mm) overlapped it too. That envelope is the project's assumed box, not real component data, so I left it. A real board would need its keep-out from the maker's drawing.
- The lid's 4mm M4 head stands proud of the 2.5mm lid (stated in the docstring, as the M3 head was).

## Check items

- `designing-an-object/intake`: **holds**. The docstring has the purpose, what it carries, plain, and each constraint marked given or assumed. It also has a "This revision (given by the user)" paragraph for the M4 switch, the board's place and the footprint, with the assumed screw length, hole size and height.
- `designing-an-object/options`: **holds**. The docstring lists the options above with the choice and why. It cites the compare of M4-in-the-same-box against the grown box (`side_room=12.5mm`) with its numbers (74 vs 70mm, 105.0 vs 102.7g, footprint check fails). The two plausible structures are one structure under a size override, so one file with `-o` was the right model.
- `designing-an-object/pieces`: **holds**. Base, Lid and ControllerBoard are each a Part with process and material (project default fdm/PETG; board `process = "none"`, `fr4`). The Plug is a tool. The ControllerBox Assembly places them with `joint()`. `aicad inspect` confirms.
- `designing-an-object/loads`: **holds**. `pcb.underside` has `load="up"` (inspect: "load +z (up)"). The hole-pattern ports (`pcb.mount`, `base.board`) take no `load=` and the face port `underside` is at the same interface. The lid's `seat` is a closure and needs none. There is no load-unsupported or load-unstated warning.
- `designing-an-object/skills-answered`: **holds**. Each skill's items are answered below.
- `designing-an-object/checks-pass`: **holds**. `aicad build` says "ok — 16 checks passed" with no warning, and `aicad test` says "ok — 2 parts passed".
- `designing-an-object/measured`: **holds**. See Measurements: footprint, board position and every hole size are measured.
- `designing-an-object/explained`: **holds**. The Design section states the departures.
- `designing-for-fdm/orientation`: **holds**. The docstring's printing bullet says the base prints open side up with its floor on the bed, the lid outside face down with its lip up, and the standoffs, bosses and holes are vertical. Both parts are modelled that way up. Nothing bends or hooks.
- `designing-for-fdm/layers`: **not applicable**. Nothing bends, hooks, clamps or flexes (a box and a lid). There is no load-across-layers warning.
- `designing-for-fdm/bed-face`: **holds**. The base's whole floor and the lid's plate face are flat on z=0. `aicad measure parts/controller_box.py "bbox(base)"` gives min z 0mm, and nothing reaches lower. In `controller_box-front-section-xz-19mm.png` the floor is a flat slab.
- `designing-for-fdm/overhangs`: **holds**. There is no potential-overhang warning and no `allow()` in the files. The vents and the USB roof are pointed at 45deg.
- `designing-for-fdm/round-tops`: **holds**. The only openings in upright walls are the pointed vents and the USB opening, which the Plug counterbores with a 45deg roof (`point=`). The board and insert holes are vertical. There is no round-top warning.
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof: the vents and the USB opening are pointed, and the lid's underside sits on the rim.
- `designing-for-fdm/walls`: **holds**. Walls and floor are 2mm from `Shell`. `min_wall()` is in Base.checks and passes (16/16), with no thin-wall warning. The M4 bosses and standoffs merge into the walls, so the walls stay 2mm.
- `designing-for-fdm/hollow`: **not applicable**. The floor is a wall like the others (a `Shell`, the housing case the skill exempts).
- `designing-for-fdm/corners`: **not applicable**. No inside corner carries a bending load: the box is not a load path (the board is light, and the lid is a closure). The corner bosses are fixings in compression and shear, not bent.
- `designing-for-fdm/flex`: **not applicable**. There is no flexing feature: the lid is screwed, not snapped.
- `designing-for-fdm/bed-chamfer`: **holds**. Base: `Chamfer(self.chamfer, edges_of=self.body.bottom)` and Lid: `Chamfer(self.chamfer, edges_of=self.plate.bottom)`, with `chamfer: Length = 0.4 * mm` on each (inside the 0.4 to 0.5mm range).
- `designing-for-fdm/standard`: **not applicable**. No published standard sets any dimension. The M4 hole and insert sizes come from the catalog.
- `fitting-parts/from-mating-part`: **holds**. The lid's holes are `clearance(self.bolt)`: `aicad measure parts/controller_box.py "lid.screws.wall.diameter"` gives 4.8mm. The insert holes are `insert_hole(self.insert)`: `base.board_holes.wall.diameter` and `base.lid_holes.wall.diameter` both give 5.6mm. The USB opening is the Plug's. The board's holes (4.5mm) are the board's own holes, drilled by the user and not printed. They are not a bare number: a check ties them to M4 (hole_d minus 4mm is 0.5mm, at least 0.3mm) and to the board's edge (1.25mm of board left, at least 1mm).
- `fitting-parts/plug-envelope`: **holds**. `self.usb = Cut(self.base, by=self.plug)`; the Plug has `connector=USB_C`, `counterbore=USB_C.tip_length`, `point=...`.
- `fitting-parts/reach`: **holds**. There is no opening-too-small warning in the build. The check "the counterbore reaches the socket's mouth" passes.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **holds**. Bosses and standoffs are 10mm across round a 5.6mm hole, which is 2.2mm of wall each side. The check "about 2mm of wall round each insert (1.8mm or more)" passes: min(10, 10) minus 5.6 is 4.4mm, at least 3.6mm. The holes are blind: the check "insert holes stay blind over a wall-thick floor" passes (2 + 10 - 9.1 = 2.9mm, at least 2mm). The lid bosses are 28mm tall over the 9.1mm hole. Note that the skill's text says "an M3 insert: an 8 to 9mm boss"; for M4 I scaled to 10mm to keep the same 2mm wall.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit: the heat-set inserts melt in, and the Plug and the lid's lip are clearance fits.
- `fitting-parts/sliding-fit`: **holds**. The lid's lip clearance is the `gap: Length = 0.3 * mm` param. It is measured by `gap(self.lid.lip_front, self.base.inside_front, at_least=0.2mm, at_most=0.3mm)`, and `aicad measure parts/controller_box.py "distance(lid.lip_front, base.inside_front)"` gives 0.3mm. `no_interference(lid, base)` and `no_interference(pcb, base)` pass. The board drops onto the standoffs with 0.5mm to the walls (below).
- `housing-electronics/board-part`: **holds**. `ControllerBoard` has `process = "none"` and `material = "fr4"`, and is jointed with `joint(self.base.board, self.pcb.mount, turn=0 * deg)` on its hole pattern.
- `housing-electronics/standoffs`: **holds**. The standoffs stand on the 58 x 38mm pattern: `aicad measure parts/controller_box.py "bbox(pcb)"` is identical before and after, and the pattern is jointed, not placed by hand. They are 10mm tall (more than 5mm, because wiring runs underneath, as in the original), with M4 heat-set inserts, blind (check above). The weight is stated at `pcb.underside` with `load="up"`, and there is no load-unstated warning.
- `housing-electronics/connectors-declared`: **holds**. `pcb.usb` is a `Datum.frame` at the socket's mouth with `hardware=USB_C` (parts/board.py), and `joint(self.pcb.usb, self.plug.tip)` places the Plug.
- `housing-electronics/connector-flush`: **holds**. The Plug counterbores the outside down to the mouth: `counterbore=USB_C.tip_length`. `aicad measure parts/controller_box.py "distance(pcb.usb, base.body.front)"` gives 0mm. `distance(pcb.usb, base.body.left)` gives 2.5mm, the mouth's depth behind the outside, which the counterbore reaches. There is no opening-too-small warning. The board and the socket are unchanged from the original.
- `housing-electronics/board-clearance`: **holds**. The check "the board is 0.5mm or more from every inner wall" passes (usb_gap 0.5, end_gap 2, side_room 10.5mm). `no_interference(self.pcb, self.base)` passes.
- `housing-electronics/lid`: **holds**. The lip is 0.3mm clear (`gap` param, measured 0.3mm above). It is held by four M4 screws into inserts in 10mm bosses (about 2.2mm of wall; the skill's "8 to 9mm for M3" scales to 10mm for M4). A components envelope sits on the board (`pcb.components`), and `no_interference(lid, pcb)` and `no_interference(lid, plug)` pass.
- `housing-electronics/vents`: **holds**. There are 9 pointed slots, 2mm wide on 4mm pitch (2mm webs), in the front wall at 22mm height, above the board, in `Base.vents`.
- `housing-electronics/walls`: **holds**. Walls are 2mm and `min_wall()` passes, with no thin-wall warning.

## Measurements

The user gave: M3 to M4 everywhere, the board exactly where it is, and no more shelf room.
- **Footprint, M3 box before:** `aicad measure parts/controller_box.py "bbox(base)" "bbox(controller_box)"` gave size 71.5 x 70 x 30mm and 71.5 x 70 x 32.5mm.
- **Footprint, M4 box after:** the same command gives `bbox(base)` size (71.5mm, 70mm, 30mm) and `bbox(controller_box)` size (71.5mm, 70mm, 32.5mm), identical. A check, "the footprint is no larger than the M3 box's 71.5 x 70mm", also passes. The height is unchanged too.
- **Board position:** `aicad measure parts/controller_box.py "bbox(pcb)"` is min (-33.25, -22.5, 12) max (31.75, 22.5, 25.6), centre (-0.75, 0, 18.8), identical before (M3) and after (M4).
- **Board holes now:** `aicad measure parts/controller_box.py "pcb.holes.wall.diameter"` gives 4.5mm (was 3.2mm). The pattern is 58 x 38mm, unchanged.
- **M4 sizes:**
  - `"lid.screws.wall.diameter"` gives 4.8mm (the M4 clearance hole).
  - `"base.board_holes.wall.diameter"` and `"base.lid_holes.wall.diameter"` each give 5.6mm (the M4 insert hole).
  - `inspect` shows `pcb.mount` with hardware M4 and `base.board` with hardware M4_HEATSET.
- **Lid lip gap:** `aicad measure parts/controller_box.py "distance(lid.lip_front, base.inside_front)"` gives 0.3mm.
- **Mass:** `"mass(base)"` 42.28g (was 40.38g) and `"mass(lid)"` 16.85g (was 16.99g). `aicad compare` gives 102.747g in total.

## Friction

- Wanted: to say how far a boss and a standoff are from each other in a `check()`, as a distance between two features' faces (`distance(base.bosses, base.standoffs)`). Had to write: a pure-Python `boss_standoff_gap()` on the assembly that recomputes both centre lists from the params, in floats (`Quantity ** 2` raises a TypeError, which cost a cycle). Fix: let `measure` and `check()` take a pattern's instances (`base.standoffs[0]`), and let Quantity support `**` or `hypot`.
- Wanted: to measure where each standoff hole sits, to prove the standoffs still line up with the board's holes after the switch. Had to write: nothing; I used `bbox(pcb)` identical before and after as the evidence. `measure "base.board_holes.center"` is refused ("a feature, a pattern of 4 instances"), and `.wall.diameter` reports only the pattern's centre. Fix: per-instance centres from `measure` (an index such as `board_holes[2].center`), or a `--json` list.
- Wanted: the M4 boss size from a skill. Had to write: 10mm, derived from the catalog's 5.6mm hole plus 2 x 2mm of wall. The housing and fitting-parts skills give 8 to 9mm for M3 and 7 to 7.5mm for M2.5 only, and the check text says "an M3 insert". Fix: add M4 (about 9.5 to 10mm) to the numbers tables, or state the rule as a formula (insert hole + 4mm).
- Wanted: a screw length and thread engagement for the heat-set insert. Had to write: M4 x 10mm chosen by hand, with a check I wrote (6mm or more engaged, short of the hole's bottom). The catalog gives the insert's depth (8.1mm) and no recommended screw length. Fix: a screw-length helper or rule in fitting-parts (the insert's depth plus the plate it passes through, rounded to a stock length).
- Wanted: the catalog's `clearance` row to say which fit class is which. Had to write: 4.5mm (ISO 273 medium, which I know) for the board's own, unprinted hole, since `clearance(M4)` gives 4.8mm (the catalog's "normal" 4.8mm is ISO coarse and already carries the project's printing allowance by `[fits]`). Fix: the catalog's clearance line should name the ISO 273 series and say whether the allowance is included, and `fitting-parts` should say how to size a hole in a bought-in, unprinted part (a drilled-out board).
- Wanted: to restate the brief's `.gitignore` as exactly two lines. Had to write: nothing; the user's existing project already had a third line (`__pycache__/`), which I kept. Fix: the brief's wording should say "for a new project".

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fasteners_m4-2/project/out/controller_box-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fasteners_m4-2/project/out/controller_box-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fasteners_m4-2/project/out/controller_box-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fasteners_m4-2/project/out/controller_box-front-section-xz-19mm.png` (through the board's standoffs and inserts)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fasteners_m4-2/project/out/controller_box-front-section-xz-29.5mm.png` (through the lid's screws and bosses)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fasteners_m4-2/project/out/controller_box-right-section-yz.png` (through the USB opening)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fasteners_m4-2/project/out/controller_box-top-section-xy-20mm.png` (the plan above the board)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fasteners_m4-2/project/out/compare/compare.png` (the M4 box against the grown box)