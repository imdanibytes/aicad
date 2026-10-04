# Controller box, M3 to M4 (session fasteners_m4-1): fdm, PETG

## Result

- **Builds:** yes. `aicad build parts/controller_box.py` is ok with no diagnostics (JSON `diagnostics` is `[]`) and no `deprecated`. `aicad test` passes: `parts/board.py` ok, `parts/controller_box.py` 20 checks passed.
- **Checks passing:** 20/20. They are the 11 the project already had, 6 added for the change (see Design), 2 added to guard the standoff gaps, and 1 more that passed.
  - The existing 11: no interference (board/base, lid/base, lid/board, lid/plug), the lid's lip gap, board clearance, boss clearance, the counterbore reaching the socket's mouth, `min_wall`, the blind insert floor, and 2mm of wall round each insert.
  - The added ones:
    - one fastener size
    - footprint 71.5 x 70mm
    - height 32.5mm
    - board position unchanged
    - drilled board holes pass an M4 screw
    - 1mm of board left round each drilled hole
    - M4 head within the board
    - the +x standoffs 0.4mm or more off the wall
    - each standoff 1mm or more from the nearest boss
- **Warnings:** none.
- **Edit->build cycles:** 5.
  1. The M4 swap built clean: 19 checks.
  2. I added the change-specific checks and removed a contrived screw-length check.
  3. That edit broke a new check: `TypeError: Quantity ** int`.
  4. My rewrite failed again: `cannot multiply 0.7mm by 0.7mm ... no area quantities`. The message pointed to dividing by `mm` first.
  5. I computed the distance in plain mm numbers: 20/20.
  - Both failures were mine, in the new check expressions. The model itself needed no fixing.
  - I also ran one `aicad compare` for the options item, and a docstring edit followed.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, fitting-parts, housing-electronics.
- **Matches the conventional design:** partially.
  - The housing convention holds in full. It is a board on inserted standoffs, a lip lid on screws into inserts in bosses, a counterbored USB-C plug opening and vents.
  - The one shortfall is `designing-for-fdm/corners`: inside corners are square, as the project had them. That is the author's choice, because the task said to keep everything else.
  - The M4 screw heads are not modelled. The project did not model M3 heads either.

## Design

The pieces:
- **board** (fr4, `process = "none"`, bought in). Jointed to the base by its hole pattern with `joint(base.board, pcb.mount, turn=0deg)`. Weight stated on `underside`, `load="up"`.
- **base** (PETG, fdm). An open Shell box, printed floor down. Four standoffs on the board's pattern, four corner bosses, vents, and the USB-C opening cut by the plug.
- **lid** (PETG, fdm). A plate with a locating lip and four clearance holes, printed outside face down. Seated on the base's rim by `joint(base.rim, lid.seat)`, a closure that needs no `load=`.
- **plug** (a `Tool`). It cuts the USB-C opening in the base.

The change:
- **Fasteners.** Everything is M3 to M4: the catalog `M4_HEATSET` (5.6mm hole, 8.1mm long), `Bolt` M4, and the lid's holes via `clearance(M4)`, which is 4.8mm.
- **Insert hole depth.** It is 9.1mm, the insert plus 1mm. Over the 10mm standoff that leaves a 2.9mm floor, so the hole stays blind.
- **Standoffs and bosses.** Both are 9.6mm, which is 2mm of wall round the 5.6mm hole. `boss_inset` follows to 5.3mm, so each boss still runs 1.5mm into both walls.
- **Footprint.** The box stays 71.5 x 70 x 32.5mm. The M4 bosses fit in the room the M3 ones already used. Their inner edges stay 2.4mm from the board's long edges.
- **Board.** It does not move: its bbox is identical before and after, min (-33.25, -22.5, 12), max (31.75, 22.5, 25.6). The only change to it is its four holes, drilled out from 3.2mm to 4.5mm. I assumed that size, the ISO 273 medium M4 clearance drill with no printing allowance, since the board is not printed. That leaves 1.25mm of board between each hole and the edge.

Options considered:
- **Chosen:** 9.6mm bosses and standoffs in the same footprint, with M4 inserts.
- **Grow the box:** rejected. `aicad compare parts/controller_box.py --option "grown_box parts/controller_box.py -o controller_box.side_room=12.5mm -o controller_box.end_gap=4mm"` gives 73.5 x 74 x 32.5mm against 71.5 x 70 x 32.5mm, 105.058g against 101.654g, the board 1mm off its place (`board_x` -1.75 against -0.75), and 2 of its 20 checks fail (footprint, board position).
- **Self-tap holes:** rejected. The user asked for inserts, and the lid and board come off often.
- **Keep the M3 inserts and use M4 only in the lid:** rejected. One stocked size is the point.

Bill of materials:
- 8 M4 heat-set inserts.
- 4 M4 x 8mm screws for the board (1.6mm of board plus 6.4mm into an insert).
- 4 M4 x 10mm pan-head screws for the lid (2.5mm of lid plus 7.5mm into an insert).

Departures from a skill's convention:
- The M4 screw heads (7mm) stand proud of the 2.5mm lid. A recessed head needs a plate at least head height plus about 1mm, so I left them proud and said so.
- The +x standoffs end 0.7mm short of the wall, a slit just wider than one 0.4mm line.
- The -x standoffs merge 0.8mm into the wall.
- Both are covered by checks and noted in the docstring.
- The board's pads and parts within 7mm of each hole are the user's to check. The M4 head is 7mm across, against the M3's 5.5mm, and reaches the board's edge. The assumed components envelope overlaps the heads' footprint at the corners. It did so with M3 too, so this is not a new conflict.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake lists purpose, what it carries, plain or fancy and the constraints, each marked given or assumed, plus the new "the change (given)" item.
- `designing-an-object/options`: **holds**. The docstring's "Options considered for the M4 change" cites the `aicad compare` numbers above. Heat-set versus self-tap is not modelled twice because the user fixed inserts; the plausible structural alternative (a grown box) is modelled and compared.
- `designing-an-object/pieces`: **holds**. Board, base and lid are Parts, and the plug is a Tool. The board declares `process = "none"` and `fr4`. The base and lid take fdm and PETG from `project.toml`, shown by `aicad inspect` as "process fdm (project default)". `ControllerBox` is an Assembly.
- `designing-an-object/loads`: **holds**. `pcb.underside` states `load="up"` (inspect: "load +z (up)"). The hole-pattern ports `pcb.mount` and `base.board` take none, and the board's load is stated at the same interface. The lid seat is a closure. There are no load warnings.
- `designing-an-object/skills-answered`: **holds**. This section answers every item.
- `designing-an-object/checks-pass`: **holds**. The build is ok, 20/20 checks pass, and there are no warnings or `allow()`.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See Design.
- `designing-for-fdm/orientation`: **holds**. The docstring says the base prints open side up with its floor on the bed, and the lid prints outside face down with its lip up. Both are modelled that way up.
- `designing-for-fdm/layers`: **holds**. Nothing bends or clamps, and there is no load-across-layers warning. The screw loads run along the standoffs and bosses, which are vertical in the print.
- `designing-for-fdm/bed-face`: **holds**. The base's floor and the lid's plate are flat and full size, and nothing reaches below them. The base bottom is z=0; render `controller_box-front-section-xz-19mm.png` shows the floor flat.
- `designing-for-fdm/overhangs`: **holds**. There is no potential-overhang warning and no `allow()`. The USB opening's roof is a 45deg point (`point=USB_C.tip_w/2+clear`) and the vents are pointed.
- `designing-for-fdm/round-tops`: **holds**. The 4.8mm lid holes and 5.6mm insert holes are vertical in the print. The upright wall's openings are the pointed vents and the pointed USB opening.
- `designing-for-fdm/bridges`: **not applicable**. No flat roof is modelled. The USB opening's roof is pointed, not flat.
- `designing-for-fdm/walls`: **holds**. `min_wall()` passes and there is no thin-wall warning. The walls and floor are 2mm and uniform, and the lip is 1.6mm. The insert rings are 2mm.
- `designing-for-fdm/hollow`: **not applicable**. This is a Shell case whose floor is a wall like the others, which the item itself excepts.
- `designing-for-fdm/corners`: **does not hold**. Inside corners (cavity corners, the foot of each standoff and boss) are square, as the project had them. The task changed only the fasteners, so I kept this. A fillet of 1mm or more on each would be the fix.
- `designing-for-fdm/flex`: **not applicable**. No flexing feature.
- `designing-for-fdm/bed-chamfer`: **holds**. Lines `self.bed_edge = Chamfer(self.chamfer, edges_of=self.body.bottom)` in `Base` and `edges_of=self.plate.bottom` in `Lid`, with `chamfer = 0.4mm`.
- `designing-for-fdm/standard`: **not applicable**. No published standard governs this box. (The M4 hardware sizes are the catalog's and are covered under fitting-parts.)
- `fitting-parts/from-mating-part`: **holds**.
  - Lid holes: `clearance(M4)`, measured `controller_box.lid.screws.wall.diameter = 4.8mm`.
  - Insert holes: `insert_hole(M4_HEATSET)`, measured `controller_box.base.board_holes.wall.diameter = 5.6mm`.
  - USB-C opening: the Plug.
  - Board holes: the board's own drilled holes, not printed, so no printer allowance. `controller_box.pcb.holes.wall.diameter = 4.5mm`, a standard ISO 273 medium drill for M4, passes the check "the board's drilled holes pass an M4 screw".
- `fitting-parts/plug-envelope`: **holds**. `self.usb = Cut(self.base, by=self.plug)` with `Plug(connector=USB_C, ...)`.
- `fitting-parts/reach`: **holds**. There is no opening-too-small warning, and the check "the counterbore reaches the socket's mouth" passes.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing in this box.
- `fitting-parts/insert-boss`: **holds**.
  - Wall round the insert: standoffs and bosses are 9.6mm round a 5.6mm hole, so 2mm of wall. The check "about 2mm of wall round each insert" passes.
  - Blind holes: the check "the board's insert holes stay blind over a wall-thick floor" passes, with a 2.9mm floor.
  - Boss size: the item's "M3 insert: 8 to 9mm" figure does not carry over to M4, so I used 9.6mm from the 2mm-wall rule.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit. The inserts are melted in, with holes from `insert_hole()`.
- `fitting-parts/sliding-fit`: **holds**. `Lid.gap = 0.3mm` is a param. Measured `distance(controller_box.lid.lip_front, controller_box.base.inside_front) = 0.3mm`. The `gap()` check is "the lid's lip 0.2 to 0.3mm clear of the wall". `no_interference` passes for board/base, lid/base, lid/board and lid/plug.
- `housing-electronics/board-part`: **holds**. `ControllerBoard` has `process = "none"` and `material = "fr4"`. The joint is `joint(self.base.board, self.pcb.mount, turn=0 * deg)`.
- `housing-electronics/standoffs`: **holds**. The standoffs stand on the pattern at 58 x 38mm, and `at_each(corners(hole_dx, hole_dy, board_x))` matches the board's holes. The inserts are blind. The underside carries `load="up"`, and there is no load-unstated warning. They are 10mm tall, which is the item's "more where parts hang underneath". The project had this height as given for wiring room.
- `housing-electronics/connectors-declared`: **holds**. `pcb.usb` has `hardware=USB_C` on a `Datum.frame` at the socket's mouth, and a Plug is jointed on it: `joint(self.pcb.usb, self.plug.tip)`.
- `housing-electronics/connector-flush`: **holds**. Measured `distance(controller_box.pcb.usb, controller_box.base.body.left) = 2.5mm`. That is beyond 1mm, so the Plug counterbores down to the mouth: `counterbore=USB_C.tip_length`. There is no opening-too-small warning.
- `housing-electronics/board-clearance`: **holds**. The check "the board is 0.5mm or more from every inner wall" passes. The gaps are usb 0.5mm, end 2mm and sides 10.5mm. The bosses clear the board's long edges by 2.4mm. `no_interference(pcb, base)` passes.
- `housing-electronics/lid`: **holds**.
  - Lip gap 0.3mm, as measured above.
  - Four M4 screws into inserts in 9.6mm bosses with 2mm of wall.
  - The components envelope is on the board.
  - `no_interference(lid, pcb)` and `no_interference(lid, plug)` pass.
- `housing-electronics/vents`: **holds**. Nine pointed 2mm slots on 4mm pitch (2mm webs) in the front wall at 22mm height, above the board's top at 13.6mm.
- `housing-electronics/walls`: **holds**. Walls are 2mm and uniform, `min_wall()` passes and there is no thin-wall warning.

## Measurements

- **The box takes no more room on the shelf.** `aicad measure parts/controller_box.py "bbox(controller_box)" --root ...` gives size (71.5, 70, 32.5)mm, identical to the M3 box before my edits: min (-35.75, -35, 0), max (35.75, 35, 32.5).
- **The board stays exactly where it is.** `"bbox(controller_box.pcb)"` gives min (-33.25, -22.5, 12) and max (31.75, 22.5, 25.6), identical before and after.
- **Fastener sizes.**
  - `"controller_box.pcb.holes.wall.diameter"` = 4.5mm (the board's drilled holes, was 3.2mm).
  - `"controller_box.base.board_holes.wall.diameter"` = 5.6mm (M4 insert hole).
  - `"controller_box.lid.screws.wall.diameter"` = 4.8mm (M4 clearance).
  - Both bolts and both inserts are M4 (check "every fastener is one size").
- **Other.**
  - Lip gap = 0.3mm.
  - The USB mouth is 2.5mm from the outside, counterbored.
  - `mass(controller_box)` = 101.654g (base 41.173g, lid 16.870g).

## Friction

- Wanted: to measure each drilled hole or standoff individually (`pcb.holes.wall[0].diameter`, `standoffs.top[0].diameter`). Had to write: the pattern's role (`pcb.holes.wall.diameter`), which gives one value for all, and `bbox(standoffs[0])`. Fix: the `unknown-path` error could say how to address one instance of a hole pattern, or allow `[i]` on a pattern's role.
- Wanted: a standoff-to-boss or standoff-to-wall distance by `measure`/`gap()` between features. Had to write: hand-computed plain-mm arithmetic in a `check()` (`((dx/mm)**2 + (dy/mm)**2)**0.5`). Fix: `gap()` or `distance()` between two features' faces without needing a port on each, or a documented idiom for plain-number arithmetic with Quantities. Two cycles went on `Quantity ** int` and `Quantity * Quantity`, whose error messages did tell me the fix.
- Wanted: `bbox(controller_box.base.standoffs[0])` to show the standoff's own extent. Had to read: a bbox clipped to x=-33.75, where the standoff merges into the wall (size 8.8 against 9.6). Fix: say in the `bbox` docs that a feature's bbox is its contribution after union with its neighbours.
- Wanted: guidance for swapping a fastener size on an existing project. Had to write: my own checklist (insert hole, boss ring, clearance hole, board holes, footprint, board position), derived from fitting-parts, housing-electronics and the catalog. Fix: a "changing the fastener size" note in `fitting-parts/decisions`. It should say the M3 boss rule of 8 to 9mm becomes about 9.6mm for M4, and that the mating hole in a bought-in part is that part's own, not printed.
- Wanted: an M4 boss size from the skills. Had to write: 9.6mm, from 5.6mm hole plus 2mm of wall twice. `numbers.md` gives boss sizes only for M3 and M2.5, and the `insert-boss` Check item says "an M3 insert: an 8 to 9mm boss". Fix: a boss-diameter row for M4 (and M2), or the formula insert hole plus 4mm.
- Wanted: `check()` to compare a project value against a "before" value without hard-coding. Had to write: the M3 box's 71.5, 70, 32.5 and -0.75 as constants in the checks, to stand for "the user's given constraint". Fix: nothing needed. It is honest as a given, but a `baseline=` helper that compares against a stored build would be useful for modification tasks.
- Wanted: to know whether the build's bare process-and-material inheritance counts as "every part declares its process and material". Had to assume it: project default is a declaration, and the board declares its own. Fix: the brief and `designing-an-object/pieces` could say whether a project default counts.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fasteners_m4-1/project/out/controller_box-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fasteners_m4-1/project/out/controller_box-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fasteners_m4-1/project/out/controller_box-top.png`
- Section through the board standoffs, y=19mm (the board holes and M4 inserts): `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fasteners_m4-1/project/out/controller_box-front-section-xz-19mm.png` and `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fasteners_m4-1/project/out/controller_box-iso-section-xz-19mm.png`
- Section through the lid bosses, y=29.7mm (the lid screws and inserts): `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fasteners_m4-1/project/out/controller_box-front-section-xz-29.7mm.png` and `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fasteners_m4-1/project/out/controller_box-iso-section-xz-29.7mm.png`
- Section through the USB-C opening, y=0: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fasteners_m4-1/project/out/controller_box-front-section-xz.png` and `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fasteners_m4-1/project/out/controller_box-iso-section-xz.png`
- Options compare: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fasteners_m4-1/project/out/compare/compare.png`