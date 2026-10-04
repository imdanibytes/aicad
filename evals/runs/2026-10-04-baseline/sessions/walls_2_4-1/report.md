# Board enclosure (session walls_2_4-1): fdm, PETG

## Result

- **Builds:** yes. `aicad build parts/board_enclosure.py` prints "ok — 17 checks passed", with no warning, no info and no `deprecated` diagnostic. `aicad test` passes both parts (17 checks on the enclosure).
- **Checks passing:** 17/17. They are `min_wall()`, the insert-floor and 2mm-round-insert checks on the case, three `no_interference` checks (pcb with case, lid with case, lid with pcb) plus lid with plug, the lip `gap()` (0.2 to 0.3mm), the board's socket-edge `gap()` (0.5mm or more), the all-round 0.5mm clearance and boss clearance checks, new gaps that pin the wall and the room, and a check that the plug's counterbore reaches the socket's mouth.
- **Warnings:** none. Two intermediate warnings were fixed in the geometry.
  - `opening-too-small`, from the simple wall change (see Design).
  - `port-obstructed`, on a floor port I had added for measuring (see Edit->build cycles).
  - There is no `allow()` anywhere.
- **Edit->build cycles:** 6.
  1. wall=2.4mm plus the plug counterbore. Failed: the mouth check was "1.6mm, expected <= 1.2mm" and the build gave `opening-too-small`. I found it by building the plain change with `-o wall=2.4mm` first; the lint text named the fix.
  2. Replaced `web` with `pocket`, and added ports and the room checks. Warning: `port-obstructed` on my new `floor` port, because standoffs stand on it, and `mounting-and-bracing` was listed as a skill.
  3. Moved the measurements to the bed face and the rim, and removed the now-unused ports. Clean.
  4. Tried `gap(pcb.usb, ...)`. Failed: gap wants face ports, not a frame port.
  5. Replaced it with a `check()` on the counterbore's depth. Clean.
  6. Docstring numbers from `aicad compare`, and line wraps. Clean.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, fitting-parts, housing-electronics
- **Matches the conventional design:** yes, with one caveat. The caveat is the guidance: the fdm skill says a stiffer wall gets ribs, not thickness, but the user decided the wall, so I made it 2.4mm.

## Design

The pieces (changed from the 2mm-wall project):
- **`case`, PETG.** A `Shell` tub, 2.4mm walls and floor, printed open side up. The cavity is 73.5 x 66 x 22mm, unchanged. It carries four 6mm standoffs with M2.5 heat-set inserts and four 7mm lid bosses with inserts. The outside is now 78.3 x 70.8 x 24.4mm (it was 77.5 x 70 x 24).
- **`lid`, PETG.** A 2.5mm plate with a ring lip 0.3mm clear of the walls, notched round the bosses, with nine vent slots. Four M2.5 pan-head screws go through `clearance()` holes into the bosses' inserts. Its seat on the rim is a closure with no `load=`. It is printed outside face down.
- **`pcb` (`LoggerBoard`), fr4, process none.** It is bought in and jointed to the standoffs by its hole pattern, `turn=0deg`. Its weight is stated on its underside, `load="up"`.
- **`plug`.** A tool, the USB-C `Plug`. It cuts the opening with `Cut(self.case, by=self.plug)`.

Options considered (full text in the part docstring):
- **Lid retention:** lip alone, snaps, or screws into inserts. Kept the screws.
- **Stiffer walls:** ribs, or a thicker wall. The user fixed 2.4mm, so no ribs. `aicad compare ... --option "wall2 parts/board_enclosure.py -o wall=2mm"` shows the cost: outside 77.5 x 70 x 26.5mm to 78.3 x 70.8 x 26.9mm, assembly mass 97.58g to 104.32g.
- **The USB-C socket with the thicker wall.**
  - The board must stay 0.5mm from the wall and the socket stands 1.3mm past its edge, so the mouth is 0.8mm into the wall. That is now 1.6mm from the outside.
  - The old method thinned the wall from inside to a 1.2mm web. At 2.4mm walls that leaves the mouth past the web's reach, so the plug's tip enters only 5.05 of 6.65mm and `opening-too-small` fires.
  - I modelled it in `options/web_wall.py`. `aicad compare parts/board_enclosure.py --option "web options/web_wall.py"` gives 16/17 checks and `opening-too-small` x1, against 17/17 and no lint for the chosen design. Mass is 104.469g against 104.321g.
  - Moving the board 0.4mm towards the wall would break the 0.5mm clearance and the board's place, which the user said must not change.
  - Chosen: `Plug(..., counterbore=USB_C.tip_length)`. The outside is counterbored with the overmold's outline (13mm wide, 13.6mm tall with the 45deg roof, 1.6mm deep) down to the mouth. The 0.8mm pocket round the socket from inside is as before. The cable plugs in with the lid on: `distance(lid, plug)` is 1.1mm and `no_interference(lid, plug)` passes.

Departures from a skill's convention:
- The wall is thicker, not ribbed (above).
- The socket reaches the outside by a counterbore rather than a web (above).
- The standoffs are 6mm, above the skill's 3 to 5mm. They are unchanged because the user fixed them.
- `options/web_wall.py` is an extra file in the project. It sits outside `parts/` because it cannot build clean.
- The project's `.gitignore` has three lines (it also has `__pycache__/`). The brief says exactly two lines, but I left the user's file as it was.
- I removed two ports that only the old web check used (`outside`, and `socket_face` in `parts/logger_board.py`), and replaced the `web` param with `pocket`.

## Check items

- `designing-an-object/intake`: **holds**. The docstring records purpose, what it carries, plain or fancy, constraints and strength, each marked given or assumed, plus the change request.
- `designing-an-object/options`: **holds**. The docstring lists the lid retention, wall-stiffening and socket-reach options, with a reason for each choice. The `aicad compare` runs for the wall2 and web options are cited with their numbers, and the web option is modelled in `options/web_wall.py`.
- `designing-an-object/pieces`: **holds**. Case, lid and board are one Part each with process and material (fdm/petg, fdm/petg, none/fr4). `BoardEnclosure` is the Assembly.
- `designing-an-object/loads`: **holds**. `pcb.underside` states `load="up"` and `inspect` shows "load +z (up)". The lid seat is a closure and needs no load. The build has no load warning.
- `designing-an-object/skills-answered`: **holds**. Every item below is answered.
- `designing-an-object/checks-pass`: **holds**. The build gives "ok — 17 checks passed" with no warnings, and `aicad test` passes.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See the Design departures above.
- `designing-for-fdm/orientation`: **holds**. The docstring's printing line: case open side up, floor on the bed; lid outside face down, lip up so the slots run straight through. Both are modelled that way.
- `designing-for-fdm/layers`: **holds**. Nothing bends, hooks or flexes: it is a screwed box. The build has no load-across-layers warning.
- `designing-for-fdm/bed-face`: **holds**. The floor is a flat 78.3 x 70.8mm face. `bbox(board_enclosure.case)` has min z = 0, so no feature goes below the bed. The edges carry the chamfer (`Case.bed_edge`).
- `designing-for-fdm/overhangs`: **holds**. There is no `potential-overhang` warning and no `allow()` in the project (grep). The socket opening and the pocket are pointed.
- `designing-for-fdm/round-tops`: **holds**. The upright holes (insert holes, lid screw holes) are under 5mm. The socket opening is the Plug's full 45deg point and the pocket is `pointed(12, 6)`. See `out/board_enclosure-iso-section-yz-m38.35mm.png`.
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof: the opening and pocket are pointed, and the slots and lip pocket are vertical.
- `designing-for-fdm/walls`: **holds**. `min_wall()` passes and there is no `thin-wall` warning. The check "the walls 2.4mm (given)" passes: `distance(case.inside_front, case.outside_front)` is 2.4mm. The floor is also 2.4mm (standoffs start at z = 2.4). The rule says ribs, not thicker walls; here the user chose the thickness.
- `designing-for-fdm/hollow`: **not applicable**. The case's floor is a wall like the others (a `Shell`, housing-electronics).
- `designing-for-fdm/corners`: **not applicable, with a caveat**. No load path runs through an inside corner (the board's weight goes onto the standoffs, the lid's screw loads onto the bosses). The cavity's square corners are the room the user said not to change, so I did not fillet them. Strictly, they are unfilleted.
- `designing-for-fdm/flex`: **not applicable**. There is no flexing feature; the lid is screwed.
- `designing-for-fdm/bed-chamfer`: **holds**. `Case.bed_edge` is `Chamfer(0.4*mm, edges_of=self.body.bottom)` and `Lid.bed_edge` is the same on `plate.bottom`.
- `designing-for-fdm/standard`: **not applicable**. It is not made to a published standard.
- `fitting-parts/from-mating-part`: **does not hold in one place, otherwise holds**.
  - Sized from a mating part: the lid holes use `clearance(self.bolt)`, the inserts use `insert_hole()`, and the opening is cut by the Plug. The board's own 2.7mm holes are the maker's drawing, as the project had them.
  - Not sized from one: the 12 x 6mm pointed pocket round the socket is a hand-sized number kept from the project (the socket is 8.94 x 3.26mm). I did not change it because it is not part of the request.
- `fitting-parts/plug-envelope`: **holds**. `self.usb = Cut(self.case, by=self.plug)`. `bbox(board_enclosure.case.cut_by[plug])` = size 1.6 x 13 x 13.6mm.
- `fitting-parts/reach`: **holds**. There is no `opening-too-small` warning. The counterbore takes the overmold down to the mouth.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **holds**. The check "about 2mm of wall round each insert" passes, the 7mm bosses sit in the housing skill's 7 to 7.5mm range, and "the board's insert holes stay blind over a wall-thick floor" passes. Inserts are `insert_hole()` plus 1mm, blind.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit. The inserts are heat-set and the screws are clearance fits.
- `fitting-parts/sliding-fit`:
  - The lid's lip clearance is a param (`Lid.gap`, 0.3mm), measured by the `gap()` check. `distance(board_enclosure.lid.lip_front, board_enclosure.case.inside_front)` = 0.3mm. `no_interference(lid, case)` passes.
  - The board's clearance is `gap(pcb.socket_edge, case.inside_left)` = 0.5mm, and `no_interference(pcb, case)` passes.
  - **holds**
- `housing-electronics/board-part`: **holds**. `LoggerBoard` has `process = "none"` and `material = "fr4"`, and `joint(self.case.board, self.pcb.mount, turn=0 * deg)`.
- `housing-electronics/standoffs`: **holds**. They stand on the board's 63 x 43mm pattern: `bbox(case.standoffs)` is 70 x 50 x 6mm. They are 6mm (kept given), with blind inserts. The load is stated on `pcb.underside`, and there is no `load-unstated` warning.
- `housing-electronics/connectors-declared`: **holds**. `pcb.usb` is a `Datum.frame` port with `hardware=USB_C`, and `joint(self.pcb.usb, self.plug.tip)`.
- `housing-electronics/connector-flush`: **holds, by the counterbore route**.
  - The mouth is 1.6mm from the outside, so beyond 1mm: `distance(board_enclosure.pcb.usb, board_enclosure.case.body.left)` = 1.6mm.
  - The Plug counterbores down to it with `counterbore=USB_C.tip_length`. The check "the plug's counterbore ... reaches the socket's mouth" passes, and there is no `opening-too-small`.
  - The old `gap(socket_face, outside)` check was dropped: once the counterbore cuts the outer face, it measures to the opening's rim (2.5mm).
- `housing-electronics/board-clearance`: **holds**. `gap(pcb.socket_edge, case.inside_left)` = 0.5mm, the check "board is 0.5mm or more from every inner wall" passes, and `no_interference(pcb, case)` passes.
- `housing-electronics/lid`: **holds**.
  - The lip clearance is a param (0.3mm) with the gap check.
  - Four 7mm bosses with inserts and M2.5 screws.
  - The board's components envelope is a box, and `no_interference(lid, pcb)` passes (`distance(lid, pcb)` = 4.4mm).
  - `no_interference(lid, plug)` passes (`distance(lid, plug)` = 1.1mm).
- `housing-electronics/vents`: **holds**. Nine 2mm slots on a 4mm pitch (2mm webs) through the lid, 30mm long, over the board (`Lid.vents`). See the iso render.
- `housing-electronics/walls`: **holds**. Walls are 2.4mm and uniform, `min_wall()` passes, and there is no thin-wall warning.

## Measurements

Commands use `bin/aicad measure parts/board_enclosure.py "<expr>" --root <project>`.
- Walls 2.4mm: `distance(board_enclosure.case.inside_front, board_enclosure.case.outside_front)` = 2.4mm. `bbox(board_enclosure.case)` size is 78.3 x 70.8 x 24.4mm, which is the cavity plus 2 x 2.4mm and a 2.4mm floor.
- Room inside unchanged:
  - `distance(case.inside_left, case.inside_right)` = 73.5mm.
  - `distance(case.inside_front, case.inside_back)` = 66mm.
  - Depth: `distance(case.bed, case.rim)` = 24.4mm, which is 2.4mm floor + 22mm.
- Board and standoffs unchanged:
  - `distance(case.bed, pcb.underside)` = 8.4mm, which is the 2.4mm floor + 6mm standoffs.
  - `bbox(case.standoffs)` is size 70 x 50 x 6mm, from x -36.25 to 33.75.
  - The board's socket edge is 0.5mm from the inner wall: `distance(pcb.socket_edge, case.inside_left)` = 0.5mm. Its other edges keep 3mm and 8mm.
- Lid: `distance(lid.lip_front, case.inside_front)` = 0.3mm. The lid is 78.3 x 70.8 x 5.5mm, matching the case's outside.
- Cable: `distance(pcb.usb, case.body.left)` = 1.6mm. `bbox(case.cut_by[plug])` is size 1.6 x 13 x 13.6mm. `distance(lid, plug)` = 1.1mm.
- Mass: `mass(board_enclosure.case)` = 39.52g (it was 33.29g at 2mm).

## Friction

- Wanted: to check that the USB-C socket's mouth sits near the outside with a `gap()` once the outside is counterbored. Had to write: a `check()` on param arithmetic (wall less pocket against the counterbore). `gap(socket_face, outside)` measures to the trimmed face's rim (2.5mm), and `gap()` refuses a frame port such as `pcb.usb`. Fix: let `gap()` take a frame port, or document that a counterbore makes face-to-face distance useless and give a measured mouth-to-outside expression for `checks()`.
- Wanted: the housing skill to say what to do when a thicker wall pushes the socket's mouth past the web's reach. Had to write: I found it by building. The skill covers a web or a counterbore only as alternatives chosen at the start. Fix: a line in `housing-electronics` ("a wall change moves the mouth: re-measure and switch to the counterbore").
- Wanted: to measure the room (cavity length, width, depth, board height) as a check without a port on the standoff-covered floor. Had to write: ports on the bed face and outer faces (`bed`, `outside_front`) and `gap()` between them with the wall added. A port on `cavity.inner(body.bottom)` fires `port-obstructed` and lists `mounting-and-bracing`. Fix: document that the floor's inner face is obstructed and measure from the bed face, or allow an unlisted `measure-only` port.
- Wanted: to compare a structural option that cannot build clean (the web) without leaving a file in the project. Had to write: `options/web_wall.py`, a full copy of `BoardEnclosure.build()` with two changes. Fix: make `build()` composable, or let `compare` take overrides of a plug param such as `-o plug.counterbore=0mm`. `-o` takes only Length and Angle.
- Wanted: `aicad skill NAME resources/FILE` to work in a loop with the name and path as one quoted argument. Had to write: the name and path as separate arguments. Fix: the usage line is clear, but the error ("no skill named 'housing-electronics resources/decisions.md'") could say the path goes in a second argument.
- Wanted: the brief's `.gitignore` to match the existing project's. Had to write: nothing, I kept the user's three-line file. The brief says "exactly these two lines" but the project's file also has `__pycache__/`. Fix: say which wins for a modification task.
- Wanted: `aicad inspect` to show only the project's own files. Had to write: nothing, I ignored a path. `inspect` prints the plug's source path under the repository's `src/`, which the brief tells practice agents not to read. Fix: print `aicad.kits.electronics.Plug` instead.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/walls_2_4-1/project/out/board_enclosure-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/walls_2_4-1/project/out/board_enclosure-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/walls_2_4-1/project/out/board_enclosure-iso-section-xz.png` (through the socket and the lid's seat at both ends)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/walls_2_4-1/project/out/board_enclosure-front-section-xz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/walls_2_4-1/project/out/board_enclosure-top-section-xz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/walls_2_4-1/project/out/board_enclosure-iso-section-yz-m38.35mm.png` (through the counterbored opening: the pointed outline)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/walls_2_4-1/project/out/board_enclosure-top-section-yz-m38.35mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/walls_2_4-1/project/out/board_enclosure-iso-section-yz-34.75mm.png` (through two lid bosses and screws)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/walls_2_4-1/project/out/board_enclosure-front-section-yz-34.75mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/walls_2_4-1/project/out/compare/compare.png`

Edited files: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/walls_2_4-1/project/parts/board_enclosure.py`, `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/walls_2_4-1/project/parts/logger_board.py` (removed the unused `socket_face` port), and the new `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/walls_2_4-1/project/options/web_wall.py`.