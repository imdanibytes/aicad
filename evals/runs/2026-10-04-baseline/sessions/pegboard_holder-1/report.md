# Pegboard screwdriver holder (session pegboard_holder-1): FDM, PETG

## Result

- **Builds:** yes. `aicad build parts/pegboard_holder.py` gives "ok — 18 checks passed". `aicad test` gives "ok — 3 parts passed".
- **Checks passing:** 18/18 on the main part, `parts/pegboard_holder.py`. They are 10 of the holder's own (min_wall, shaft and handle sizes, peg fit in the hole, 1in grid, lift play, peg root stress) and 8 in the assembly (`no_interference`, `gap`). The holder alone passes 10/10 and the board has no checks.
- **Warnings:** the only warnings are 6 `load-unsupported`, all allowed on their own port, in the Holder's `build()`, with reasons. They are `hook_seat_0/1` and `peg_seat_0/1`, because the peg rests on the round lower edge of the board's hole and that line contact is under the lint's 1mm² slab. The other two are `hook_lock_0/1`, because the leg stands 1mm behind the board and only bears when the holder is pulled off. Built alone, `parts/holder.py` shows 6 `unused-allow` infos, since the diagnostics only arise in the assembly. There are no thin-wall, overhang, build-volume or deprecated diagnostics.
- **Edit->build cycles:** 19. The failures and how I found each fix:
  1. `port-obstructed` on every peg port (6 warnings). I read the lint message, which named the covering features.
  2. I split the hook into a bar, a cap and a leg, and started the pegs at the plate's back face. Then 2 warnings remained, because the leg stands under 32% of the bar's underside.
  3. I shortened the overlap into the cap from 1.5mm to 1.0mm to 0.5mm (26%, 19%, then clean). I found the threshold by trying; the documented "one band, at most a third deep" exemption did not apply.
  4. In the assembly, `no_interference` failed because `Box` is x-centred, so the board overlapped the plate. I measured `bbox` and placed the board with `.at(-t/2, ...)`.
  5. `bad-feature-args`: I built a `Holder()` in `build()` only to read its defaults. I moved them to module constants.
  6. `load-unsupported` appeared on 6 ports once the board was there. I added allows with reasons.
  7. Allows in the assembly gave `bad-allow`; they must sit in the owning part.
  8. `gap(..., board.holes.wall)` was refused (a check needs ports), so I added a `hole_walls` port.
  9. A 1mm root fillet on the pegs built, but I removed it. It would flare into the board's hole, and I confirmed this by reasoning from the model's numbers, not by building a collision.
  10. Smaller edits: zigzag option, near/far checks, docstrings, and a build_volume axes test (see Friction).
- **Skills the final build lists:** designing-an-object, designing-for-fdm. mounting-and-bracing was listed only while `port-obstructed` fired, and it is not listed in the final build.
- **Matches the conventional design:** partially.
  - What matches: a bar with six holes for the shafts, handles resting on top, hook pegs on the board's 1in grid, and a lower peg that stops the holder lifting.
  - Guidance gap: no skill, catalog entry or example covers pegboards or pegs that stay in (no hole size, pitch, board thickness or peg section). I invented the peg shape: a flat-sided section with a 45deg point down the print, not the usual 6mm round peg.
  - Author choice: one 229mm-tall print on a 38mm foot. The zigzag option is the safer print, at 1.5 times the lever on the pegs.

## Design

- **Holder** (PETG, fdm), one body. A plate (5mm) lies against the board. An L-profile shelf (12mm thick, 38mm deep, 228.6mm long) carries 6 teardrop holes of 8.3mm (`fit(8mm, "clearance")`) on a 38.1mm pitch. A 3mm fillet joins shelf and plate. Two hooks sit in columns at y = ±76.2mm (6 holes apart), one row up. Each hook has a bar through the hole, a cap behind the board and a 4mm leg 1mm behind the board's back. Two straight lower pegs sit one inch below, in the same columns. The hooks stop it sliding off toward you. The lower pegs stop it lifting more than 0.6mm, less than the 4mm a hook needs to free itself.
- **Pegboard** (process none, hardboard), the user's board as context: 11 x 5 holes of 1/4in on a 1in grid, 1/8in thick (assumed). Placed with `.at()`. The holder is seated on the holes' lower edges, 0.298mm below nominal.
- **Printing:** standing on one end, with `print_direction = [0,1,0]`. The hooks' bend then lies in every layer. The peg and leg sections are pentagons with a point down the print, so there is no overhang. The holes are teardrops pointing up the print.
- **Options:**
  1. One row (chosen).
  2. Two zigzag rows of three, in `options/zigzag.py`. `aicad compare parts/holder.py --option "zigzag options/zigzag.py"` gives 47.2 x 228.6 x 37.9mm, 166.0g against 72.2 x 152.4 x 37.9mm, 167.2g. Both have 10/10 checks and no lints. The zigzag prints shorter, but its shelf is 63mm deep, so the handles stand 39mm out on average against 26.5mm.
  3. Straight pegs or one hook: a pull lifts it straight off, so not chosen.
- **Departure:** designing-for-fdm asks for a 1mm root fillet at inside corners on the load path. The peg roots lie inside the board's hole, with 0.3mm of clearance, so they have none. The root stress is a check instead, 1.3 MPa against a 15 MPa limit.
- **Lift evidence:** I ran a throwaway probe (deleted) that lifted the seated holder. A 0.5mm lift builds clean. A 0.7mm lift overlaps the board by 0.134mm³. A 4mm lift overlaps it by 126mm³. So the lower pegs do stop the lift.

## Check items

- designing-an-object/intake: **holds**. The docstring of `parts/pegboard_holder.py` has an "Intake" block, each line marked given or assumed.
- designing-an-object/options: **holds**. The docstring lists three options and the choice. The zigzag is modelled in `options/zigzag.py`, and the why cites the compare numbers above.
- designing-an-object/pieces: **holds**. Holder has `process="fdm"` and `material="petg"` as class attributes. Pegboard has `process="none"` and `material="hardboard"`, defined in `project.toml`. `PegboardHolder` is an Assembly placing both with `.at()`.
- designing-an-object/loads: **holds**. `aicad inspect parts/pegboard_holder.py pegboard_holder.holder` shows the loads:
  - `shelf` load -z
  - `back` load +x
  - `hook_seat_j` and `peg_seat_j` load +z (up)
  - `hook_lock_j` load -x

  The 6 `load-unsupported` are allowed narrowly (above). A hole-pattern port is not used.
- designing-an-object/skills-answered: **holds**. Every item of designing-an-object and designing-for-fdm is answered in this section.
- designing-an-object/checks-pass: **holds**. Build ok, 18/18 checks, and the only warnings are the 6 allowed ones above.
- designing-an-object/measured: **holds**. See Measurements.
- designing-an-object/explained: **holds**. This report and the docstrings give the departures and why.
- designing-for-fdm/orientation: **holds**. The `parts/holder.py` docstring says it stands on one end, the L-profile face at y = -114.3 on the bed, the hooks in the layers' plane. `project.toml` has `print_direction = [0,1,0]`, and the part is modelled that way up.
- designing-for-fdm/layers: **holds**. The hooks, pegs and shelf bend in the x-z plane, which is the layers' plane. The build has no `load-across-layers` warning. All loads (z, x) are square to y.
- designing-for-fdm/bed-face: **holds, with a caveat.** `aicad measure parts/holder.py "holder.body.end.area"` gives 513.229mm², a flat face. `aicad render parts/holder.py --views along-y` (`out/holder-along-y.png`) shows nothing reaching below it. The pegs start at y = -79 and the bbox is y ±114.3. The caveat is that 513mm² under a 229mm tower is marginal. The docstring says to use a brim and print slowly, and the zigzag option has a 63 x 38mm foot.
- designing-for-fdm/overhangs: **holds**. No `potential-overhang` warning, and the only allows are `load-unsupported`. The peg and leg sections have point sides under 45deg (2.5/2.8, about 42deg).
- designing-for-fdm/round-tops: **holds**. The 8.3mm holes are `teardrop()` with the point up the print. `aicad measure parts/holder.py "bbox(holder.hole_0)"` gives size 8.3 x 10.019 x 12mm, so the point is +y. The pegs' point is the 45deg chevron.
- designing-for-fdm/bridges: **not applicable**. There is no flat roof; the holes and pegs are pointed.
- designing-for-fdm/walls: **holds**. `min_wall()` passes, with no `thin-wall` warning. The plate is 5mm, the shelf 12mm, and the thinnest peg section is 4.3mm.
- designing-for-fdm/hollow: **not applicable**. The holes are through-holes in a solid bar; there is no pocket or floor.
- designing-for-fdm/corners: **does not hold at the peg roots**. It holds at the shelf-to-plate inside corner: 3mm, `.fillet(self.corner)` at parts/holder.py:115. The peg roots lie in the board's holes, so a fillet would not pass. This is a documented departure, and the stress check is `the pegs' root bending stress ... under 15MPa`.
- designing-for-fdm/flex: **not applicable**. The hooks are rigid and nothing flexes; the holder comes off by tilting.
- designing-for-fdm/bed-chamfer: **holds**. `self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.end)` in parts/holder.py.
- designing-for-fdm/standard: **not applicable**. There is no published standard. The board's 1/4in hole and 1in pitch are the user's numbers, kept as constants and checked ("on the board's 1in grid").

## Measurements

- Biggest shaft 8mm. `aicad measure parts/holder.py "holder.hole_0.side[0].diameter"` gives 8.3mm, so 0.3mm to spare. This holds for all six holes (the same `Holes` loop).
- Handles about 30mm. `aicad measure parts/holder.py "holder.hole_0.side[0].center" "holder.hole_1.side[0].center"` gives y = -96.4954 and -58.3954mm, a pitch of 38.1mm. So handles are 8.1mm apart, and the 1.5mm to the plate holds (hole axis x = 21.5mm; plate front at x = 5mm).
- Quarter-inch holes an inch apart, so the pegs are on the grid. `aicad measure parts/pegboard_holder.py "pegboard_holder.holder.hook_seat_0.center" "pegboard_holder.holder.hook_seat_1.center"` gives y = -75.45 and 76.95mm, so the columns are 152.4mm (6in) apart. `"pegboard_holder.holder.peg_seat_0.center"` gives z = 3.5mm against 28.9mm for the hook seat, a 25.4mm row.
- Peg section: `aicad measure ... "bbox(pegboard_holder.holder.peg_0)"` gives 6.175 x 4.3 x 5mm. The check "a peg goes through the 1/4in hole with 0.3mm to spare" passes (5.83mm across the corners in a 6.35mm hole).
- Stays on the board:
  - `"distance(pegboard_holder.holder.back, pegboard_holder.board.front)"` = 0mm.
  - `"distance(pegboard_holder.holder.hook_lock_0, pegboard_holder.board.back)"` = 1mm (the leg behind the board).
  - `"distance(pegboard_holder.holder.hook_seat_0, pegboard_holder.board.hole_walls)"` = 0mm (the peg rests on the hole edge).
- `bbox(holder)` is 47.175 x 228.6 x 37.9mm. `mass(holder)` is about 166g.

## Friction

- Wanted: pegboard facts (hole 1/4in, 1in pitch, 1/8 or 1/4in board) and a peg-hook pattern that stays on under a pull. Had to write: my own constants and a hook plus lower peg, with the board as a context part. Fix: a catalog entry or skill resource for pegboard, and the mounting-and-bracing skill covering pegs and hooks through a board (it only covers screwed or cleat mounting).
- Wanted: `mounting-and-bracing` to apply to an object that hangs on a wall. Had to write: loads the way they truly bear (square to their faces), so the skill is not listed. Fix: list it for any part hung on a wall, or state in the skill whether a pegged part counts.
- Wanted: the lint's documented exemption (one band along an edge, at most a third deep) to cover a J hook's leg under its bar. Had to write: three extrudes (bar, cap, leg) and a 0.5mm overlap, found by trial (26% and 19% still fired). Fix: make `port-obstructed` skip a feature that only touches the face's edge, or state the true threshold.
- Wanted: `allow()` for a child's port, from the assembly. Had to write: the allows in the part, which shows 6 `unused-allow` infos when the part is built alone. Fix: let an assembly allow on a child's port, or silence `unused-allow` when the part is built standalone.
- Wanted: `load-unsupported` to see a peg resting on a round hole edge (a line contact). Had to write: 3 line-contact allows per column. Fix: read a contact within a small tolerance, or accept a `gap() <= 0.01` check as evidence.
- Wanted: to read a Part's defaults inside an Assembly (`Holder.peg_h`). Had to write: module constants, because `Holder()` made only to read defaults is `bad-feature-args`. Fix: say in the README that class defaults are readable, or allow a throwaway instance.
- Wanted: `[fdm] build_volume` to follow `print_direction`. Had to write: the volume in model axes, `["220mm","250mm","220mm"]` (checked: `["220mm","220mm","250mm"]` gives `exceeds-build-volume` along y). Fix: say that it is in the part's axes (as modelled), and put an example next to `print_direction`.
- Wanted: `Sketch.polygon(points=)` face keys by name. Had to write: `side[3]` for the peg's underside, with a comment. Fix: a `keys=` argument.
- Wanted: a face-bearing hint for pegs: they rest on hole edges, so the port is a sloped or partial face. Had to write: a pentagon section with a flat underside so `load-on-brace` stays quiet. Fix: guidance on ports for pins resting on round edges.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-1/project/out/pegboard_holder-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-1/project/out/pegboard_holder-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-1/project/out/pegboard_holder-from-x+y+z.png` (the back, with the hooks)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-1/project/out/pegboard_holder-along-y-section-xz-m76.2mm.png` (through the hook and lower peg in the board)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-1/project/out/pegboard_holder-along-y-section-xz-m95.25mm.png` (through a screwdriver hole)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-1/project/out/holder-top-section-yz-21.5mm.png` (the six holes, with the hook pegs sticking out behind)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-1/project/out/holder-along-y.png` (the bed view)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-1/project/out/holder-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-1/project/out/holder-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-1/project/out/compare/compare.png` and `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-1/project/out/compare/compare.md` (the one-row against zigzag sheet)