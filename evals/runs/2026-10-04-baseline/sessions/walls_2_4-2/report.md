# Board enclosure (session walls_2_4-2): fdm, PETG

## Result

- **Builds:** yes. No error and no `deprecated` diagnostic. `aicad test` passes: 2 parts.
- **Checks passing:** 17/17 (min_wall; the insert holes blind; about 2mm of wall round the inserts; no_interference for pcb/case, lid/case, lid/pcb and lid/plug; the lid's lip 0.2 to 0.3mm clear; the board 0.5mm from the socket wall; the board 0.5mm from every wall; the bosses clear of the board; the socket's mouth reached by the counterbore; the counterbore reaching the mouth; the room inside 73.5mm long, 66mm wide and 22mm deep; the board 6mm above the floor).
- **Warnings:** none. The port-obstructed lint fired once on an interim `floor` port. I removed that port instead of allowing it.
- **Edit->build cycles:** 5.
  1. The wall and recess edit failed because a stale `self.web` was left in the socket check. The build output named it.
  2. The room checks failed: `gap()` refused my floor Datum port, since it takes faces only.
  3. A face floor port built, but port-obstructed fired (the standoffs stand on the floor) and the build began listing `mounting-and-bracing`. I had added an `allow()`.
  4. I removed the floor port and checked the depth from the part's own numbers. The build was clean.
  5. I rewrote the docstring, and the build was clean again.
  Before cycle 1, `build -o wall=2.4mm` on the untouched file showed the real problem: the mouth was 1.6mm from the outside, the check failed, and `opening-too-small` fired.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, fitting-parts, housing-electronics.
- **Matches the conventional design:** yes. The housing convention is kept (board on standoffs, screwed lid on a lip, vents, counterbored USB-C opening). The one departure from the skill's wording is in Design.

## Design

Pieces:
- **Case:** PETG, fdm. It joins the board by its four heat-set inserts in the standoffs, and the lid by `joint(case.rim, lid.seat)`, a closure with four screws into inserts in the corner bosses.
- **Lid:** PETG, fdm. It sits on its lip 0.3mm clear of the walls and is screwed to the four corner bosses.
- **Board** (`logger_board.py`, unchanged): fr4, `process = "none"`, bought in. It joins the standoffs by its hole pattern, `joint(case.board, pcb.mount)`, and its underside port has `load="up"`.
- **USB-C Plug:** a tool that cuts the opening in the case.

What changed (wall 2mm to 2.4mm, six lines of 0.4mm):
- **Outward growth:** the walls grow outward only. The case goes from 77.5 x 70 x 24mm to 78.3 x 70.8 x 24.4mm.
- **Room inside:** it stays 73.5 x 66 x 22mm. The board still sits 6mm above the floor, 0.5mm from the socket wall, 3mm from the other short edge and 8mm from each long edge.
- **Lid:** the lid's outline grows with the walls. Its plate (2.5mm), lip (1.6mm thick, 3mm deep), vents, bosses and screws are kept as they were (assumed).
- **Bought-in hardware:** unchanged.

Options considered:
- **The socket's mouth.** The socket stands 1.3mm past the board's edge, so its mouth sits 0.8mm into the wall.
  - At 2mm walls the project thinned the wall to a 1.2mm web, and the mouth was 1.2mm from the outside.
  - At 2.4mm walls the mouth is 1.6mm from the outside. A web no longer works: the plug's tip enters only 5.05mm of 6.65mm, `opening-too-small` fires, and 2 checks fail. Moving the board toward the wall would break "keep the board fit".
  - I chose to counterbore the outside down to the mouth with `Plug(counterbore=USB_C.tip_length)`. The cable seats fully, the plug's through-cut becomes a 13mm-wide opening with a pointed roof, and a 0.8mm recess inside holds the socket body. The recess outline is the overmold's outline plus 0.4mm, so no ring of wall thinner than 1.2mm is left.
- **Comparison:** `aicad compare ... --option "counterbore parts/board_enclosure.py" --option "web_only parts/board_enclosure.py -o counterbore=0mm" --option "first_print parts/board_enclosure.py -o wall=2mm"` (sheet at `out/compare/compare.md`).

| option | size | mass | checks | lints |
|---|---|---|---|---|
| counterbore (chosen) | 78.3 x 70.8 x 26.9mm | 104.271g | 17/17 | none |
| web_only | 78.3 x 70.8 x 26.9mm | 104.451g | 15/17 | `opening-too-small` |
| first_print (2mm walls, counterbore) | 77.5 x 70 x 26.5mm | 97.5315g | 17/17 | none |

- **Lid retention:** four M2.5 screws into inserts, kept from the first print. A lip alone holds by friction only, and PETG snaps wear.

Departure from a skill: housing-electronics says a socket standing out past the board's edge gets a web thinned to `min_wall`. That fails at walls above 2mm. The skill's other answer, the counterbore, is written for a socket flush with the edge. I used the counterbore for a standing-out socket.

## Check items

- `designing-an-object/intake`: **holds**. The docstring of `parts/board_enclosure.py` gives the purpose, what it carries, plain or fancy and the constraints, each marked given or assumed. It also lists what must not change.
- `designing-an-object/options`: **holds**. The docstring lists the lid, wall-direction and socket options, with the `aicad compare` numbers above. Both socket structures (web and counterbore) are modelled by one file under `-o counterbore=0mm`.
- `designing-an-object/pieces`: **holds**. Case, Lid and LoggerBoard are separate Parts, and `BoardEnclosure` is the Assembly. The project declares fdm/PETG, and the board declares `process = "none"` and `fr4`.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows `pcb.underside` with load +z (up). The lid seat is a closure and needs no `load=`. The hole-pattern ports carry no load, and the underside states it. The build shows no load warnings.
- `designing-an-object/skills-answered`: **holds**. Every item of the four skills is answered on this page.
- `designing-an-object/checks-pass`: **holds**. `aicad build` reports "ok — 17 checks passed" with no warnings, and `aicad test` reports "ok — 2 parts passed".
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See Design.
- `designing-for-fdm/orientation`: **holds**. The docstring says the case prints open side up on the floor, and the lid prints with its outside face down and lip up. Both are modelled that way, in `out/case-bottom.png` and `out/lid-bottom.png`.
- `designing-for-fdm/layers`: **holds**. Nothing bends, hooks or clamps; the loads are the board's weight on standoffs and clamping screws. The build has no load-across-layers warning.
- `designing-for-fdm/bed-face`: **holds**. `out/case-bottom.png` and `out/lid-bottom.png` show a flat face with nothing below it.
- `designing-for-fdm/overhangs`: **holds**. The build has no potential-overhang warning. The opening and recess have 45deg pointed tops, and the standoffs and bosses stand up from the floor.
- `designing-for-fdm/round-tops`: **holds**. The 13mm USB opening, the only wide opening in an upright wall, has a pointed top (`point=USB_C.tip_w/2+clear`, and `pointed()` for the recess).
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof: the roofs are pointed, and the vent slots and screw holes run along the print direction.
- `designing-for-fdm/walls`: **holds**. `min_wall()` passes (case checks) and there is no thin-wall warning. The recess and counterbore meet in a through opening, so no ring under 1.2mm is left. The walls are 2.4mm and uniform, the floor too (`Shell`).
- `designing-for-fdm/hollow`: **not applicable**. The case is a `Shell` whose floor is a wall like the others (2.4mm).
- `designing-for-fdm/corners`: **not applicable**. No member carries a bending load: a 20g board rests on standoffs and the screws only clamp the lid. The inside corners are unfilleted as in the first print, and filleting the cavity would change the room inside, which the user said must not change.
- `designing-for-fdm/flex`: **not applicable**. There is no flexing feature.
- `designing-for-fdm/bed-chamfer`: **holds**. `Chamfer(0.4mm, edges_of=body.bottom)` on the case and `Chamfer(0.4mm, edges_of=plate.bottom)` on the lid (`bed_edge` in both).
- `designing-for-fdm/standard`: **not applicable**. No published standard applies.
- `fitting-parts/from-mating-part`: **holds**. The insert holes use `insert_hole(M2_5_HEATSET)`, the lid holes use `clearance(M2_5)`, and the USB opening comes from the `Plug`. The recess size is derived from `USB_C.overmold_w` and `overmold_h` plus clearance and margin, not a bare number.
- `fitting-parts/plug-envelope`: **holds**. `self.usb = Cut(self.case, by=self.plug)`. `aicad measure parts/board_enclosure.py "bbox(board_enclosure.case.cut_by[plug])"` gives 1.6 x 13 x 13.6mm, through the wall from x=-39.15 to the mouth at x=-37.55.
- `fitting-parts/reach`: **holds**. The build has no opening-too-small warning (the `web_only` option has one).
- `fitting-parts/bearing-seat`: **not applicable**. There are no bearings.
- `fitting-parts/insert-boss`: **holds**. The check "about 2mm of wall round each insert" passes (7mm boss, 4.5mm insert hole). The check "the board's insert holes stay blind over a wall-thick floor" passes.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit.
- `fitting-parts/sliding-fit`: **holds**. `gap(lid.lip_front, case.inside_front, 0.2..0.3mm)` passes. `aicad measure parts/board_enclosure.py "distance(board_enclosure.lid.lip_front, board_enclosure.case.inside_front)"` gives 0.3mm. The Lid's `gap` is a param, and `no_interference` passes for lid/case, pcb/case and lid/pcb. The board's socket edge is 0.5mm from the wall.
- `housing-electronics/board-part`: **holds**. `logger_board.py` is `process = "none"`, `material = "fr4"`, and `joint(self.case.board, self.pcb.mount, turn=0*deg)`.
- `housing-electronics/standoffs`: **holds**. Four 6mm standoffs on the 63 x 43mm hole pattern (`standoffs.top.center` z = 8.4 on a 2.4mm floor), with heat-set inserts that stay blind. The board's weight is stated by `pcb.underside`, `load="up"`, and there is no load-unstated warning.
- `housing-electronics/connectors-declared`: **holds**. `pcb.usb` is a `Datum.frame` port with `hardware=USB_C`, and `joint(self.pcb.usb, self.plug.tip)`.
- `housing-electronics/connector-flush`: **holds, by the counterbore branch**. The mouth is 1.6mm from the outside (`aicad measure parts/board_enclosure.py "distance(board_enclosure.pcb.usb, board_enclosure.case.body.left)"` gives 1.6mm), more than 1mm. So `Plug(counterbore=USB_C.tip_length)` counterbores the outside down to it. The checks "socket's mouth within about 1mm... or the plug counterbores..." and "the plug's counterbore reaches the mouth" pass, and there is no opening-too-small warning.
- `housing-electronics/board-clearance`: **holds**. The gap check for the socket edge is 0.5mm, and the check "board is 0.5mm or more from every inner wall" passes (min of 0.5, 3 and 8mm). `no_interference(pcb, case)` passes.
- `housing-electronics/lid`: **holds**. The lip is a param (`gap=0.3mm`) and the `gap()` measures 0.3mm. Four M2.5 screws go into inserts in 7mm bosses. The components envelope sits on the board, and `no_interference(lid, pcb)` and `no_interference(lid, plug)` pass. The plug's envelope tops out at z=21.68, and the lid's underside is at z=24.4.
- `housing-electronics/vents`: **holds**. Nine 2mm slots on 2mm webs (4mm pitch) through the lid over the board (`out/lid-bottom.png`). They cut straight through the plate in the print orientation, so they are not pointed.
- `housing-electronics/walls`: **holds**. `min_wall()` passes, there is no thin-wall warning, and the walls are 2.4mm.

## Measurements

The walls and the room inside:
- **Wall 2.4mm:** `aicad measure parts/board_enclosure.py "distance(board_enclosure.case.inside_left, board_enclosure.case.outside)"` gives 2.4mm. `"bbox(board_enclosure.case)"` gives 78.3 x 70.8 x 24.4mm: (78.3 - 73.5)/2 = 2.4mm on each side, floor 2.4mm.
- **Room inside, length:** `"distance(board_enclosure.case.inside_left, board_enclosure.case.inside_right)"` gives 73.5mm, as the first print had.
- **Room inside, width:** `"distance(board_enclosure.case.inside_front, board_enclosure.case.inside_back)"` gives 66mm, as before.
- **Room inside, depth:** `"board_enclosure.case.cavity.rim.center"` gives z = 24.4mm and the floor is 2.4mm, so the depth is 22mm, as before. This is also the check "the room inside 22mm deep".

The board and its standoffs:
- **Socket edge fit:** `"distance(board_enclosure.pcb.socket_edge, board_enclosure.case.inside_left)"` gives 0.5mm, as before.
- **Other edges:** `"bbox(board_enclosure.pcb)"` gives x -37.55 to 33.75 and y -25 to 25. Against the inner walls (x ±36.75, y ±33) that is 3mm at the far short edge and 8mm on each long edge, as before.
- **Board and standoffs:** `"board_enclosure.case.standoffs.top.center"` gives z = 8.4mm and `"board_enclosure.pcb.board.bottom.center"` gives z = 8.4mm (6mm above the 2.4mm floor, x = -1.25mm as before).

The USB-C cable with the lid on:
- **Opening:** `"bbox(board_enclosure.case.cut_by[plug])"` gives 1.6 x 13 x 13.6mm.
- **Cable envelope:** `"bbox(board_enclosure.plug)"` gives z up to 21.68mm, while `"bbox(board_enclosure.lid)"` gives its lowest point (the lip) at z = 21.4mm. `no_interference(lid, plug)` passes: the lip stays inside the cavity at x ≥ -36.45, while the plug lies at x ≤ -37.55.
- **Lip clearance:** `"distance(board_enclosure.lid.lip_front, board_enclosure.case.inside_front)"` gives 0.3mm.

## Friction

- Wanted: to follow housing-electronics for a socket standing out past the board's edge (a web thinned to `min_wall`) at 2.4mm walls. Had to write: a counterbore with a recess, found only through the `opening-too-small` message. Fix: the skill's table should say the web rule holds only while the mouth is within about 1.2mm of the outside (wall minus the socket's overhang), and the counterbore also covers a standing-out socket that is deeper.
- Wanted: a `gap()` to the cavity floor, to prove the room's depth is unchanged. Had to write: a `check()` on `height - wall`. `gap()` refuses a Datum port. A floor face port trips port-obstructed, and allowing it makes the build list `mounting-and-bracing`. Fix: `gap()` should accept a datum, or port-obstructed should ignore a port only used by a gap check.
- Wanted: `aicad measure` of the cavity's floor-to-rim depth. Had to write: a measure of the rim's centre z plus the known floor thickness. `cavity` is not measurable and the standoff and boss bottom faces are merged into the cavity. Fix: make Shell's inner floor face measurable, or give `Shell` a `.depth`.
- Wanted: the socket's mouth distance to the outside as `gap(socket_face, outside)`. Got 2.5mm, not the 1.6mm mouth depth, because the opening is cut through the outside face and the nearest material is the opening's edge. Fix: say in the skill that `gap()` reads the nearest material of the face, so use `distance(pcb.usb, case.body.left)` for depth.
- Wanted: the first print's room, board position and standoffs as named givens. Had to write: module constants and checks (`ROOM_L`, `ROOM_W`, `ROOM_H`, `STANDOFF_H`). Fix: the modification skill or README could show a "must not change" check idiom.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/walls_2_4-2/project/out/board_enclosure-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/walls_2_4-2/project/out/board_enclosure-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/walls_2_4-2/project/out/board_enclosure-left.png` (the counterbored USB opening)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/walls_2_4-2/project/out/board_enclosure-front-section-xz.png` (section through the socket, y=0)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/walls_2_4-2/project/out/board_enclosure-right-section-yz-34.75mm.png` (section through the lid screws and bosses)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/walls_2_4-2/project/out/case-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/walls_2_4-2/project/out/case-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/walls_2_4-2/project/out/lid-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/walls_2_4-2/project/out/lid-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/walls_2_4-2/project/out/compare/compare.png` and `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/walls_2_4-2/project/out/compare/compare.md`
