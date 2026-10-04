# Pegboard screwdriver holder (session pegboard_holder-2): fdm, PETG

## Result

- **Builds:** yes. `bin/aicad build parts/pegboard_holder.py` gives `ok — 29 checks passed`, no diagnostics at all (no warning, no `deprecated`, no info). `bin/aicad test <project>` gives `ok — 1 part passed`.
- **Checks passing:** 29/29. 13 are Holder.checks() and 16 are the Mounted assembly's.
  - Holder checks: `min_wall`, handle clearance, shaft-hole clearance, handle seat width, shelf guide depth, brace meets the shelf at half the arm or more, hook section fits a 1/4in hole, hooks are a whole number of holes apart, downturn length, the pegs' lift limit, the pegs' row, the swing-off numbers, and the stem tilt.
  - Assembly checks: `no_interference` of the board and of each of 6 drivers against the holder, six `gap()` of each shaft in its hole, `gap(holder.wall, board.front)`, and two `gap()` of the downturns' outer flats behind the board.
- **Warnings:** none.
- **Edit->build cycles:** 16. The failures and how each was fixed:
  1. `no-effect` on the hole cut: the plane's n was -z, and a cut runs against n. The error text said so.
  2. Round hook and peg sections gave 4 `potential-overhang` warnings. The lint text said a round underside is exempt only where it rises from the plate.
  3. Hexagon sections gave 7 overhang warnings at 60deg. I had the 30deg faces wrong; I switched to a hexagon with 45deg points and a 1mm flat each side.
  4. `invalid-sketch`: the polygon ran clockwise after swapping u and v. I reversed the point order.
  5. `duplicate-name`: the port `shaft` clashed with the param `shaft`.
  6. `no_interference(board, holder)` overlapped by 0.34mm³. The flat stem seat was tangent to the hole's bottom, so I added a 0.1mm `seat_clear`.
  7. `no_interference(driver, holder)` overlapped by 1005mm³. The row-0 shafts met the solid brace under the shelf, so I cut the shaft holes down through the brace.
  8. `port-obstructed` on the downturn's board-facing flat, where the stem stands. I moved the port to the outer flat, `side[3]`.
  9. A `gap()` check failed after I changed `gap` and `peg_len`, because its band was hard-coded. I derived it from the Holder's params.
  10. I tried a `Fillet` on the hook elbow. It only reaches the 1mm flats and eats 0.3mm of the room behind the board, so I reverted it. The last edit was a docstring.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, mounting-and-bracing.
- **Matches the conventional design:** partially.
  - It matches on the following points:
    - Two top L hooks hang the holder, spaced three 1in holes apart.
    - Two lower pegs stop a straight lift.
    - A 12mm shelf with six shaft holes in a 3x2 grid at 35mm pitch.
    - A 45deg gusset under the shelf, printed on its side.
  - Where it falls short:
    - Author: the hooks' inside elbow is not filleted, and the lock is only tested geometrically (see Design).
    - Guidance: no skill or example covers hooks, pegs or a pegboard. The README and skills gave no hook or peg convention, so I invented the lock and the 45deg-pointed hook section.
    - Language: aicad cannot check how hard a pull the lock takes. It has no motion or strength check.

## Design

Pieces, each with its process and material:

- **Holder.**
  - Process and material: fdm, PETG. It inherits these from `project.toml` rather than setting class attributes. It is the only printed piece.
  - What it is: one body, a profile of plate, 45deg gusset and shelf, extruded 106mm across.
  - How it joins the board: two hooks plus two pegs, which are the joints to the board. It sits on the board with its back on the board's front face, `gap(holder.wall, board.front)` = 0.
  - Ports: `rest` (shelf top, `load="down"`), `wall` (plate back, `load="up"`), `shaft_0..5` (hole walls, used by `gap`) and `outer_0/1` (the downturns' outer flats, used by `gap`).
- **Pegboard.** Process none, hardboard (defined in `project.toml`). It is an 8 x 6in context patch with 1/4in holes on a 1in grid, 6.35mm thick (assumed). It has no joint and sits on the holder's origin.
- **Screwdriver x6.** Process none, abs (a stand-in). Each has a 30mm handle and an 8mm shaft, and is placed with `.at()` on the shelf.
- **Mounted.** The assembly. It places and checks the three parts above.

Options (modelled, and compared with `aicad compare parts/pegboard_holder.py:Holder --option "single_row options/single_row.py:SingleRow" --option "hooks_only options/hooks_only.py:HooksOnly"`; the sheet is `out/compare/compare.md`):

| option | size | mass | checks | lints |
|---|---|---|---|---|
| 1. 2x3 shelf, hooks and pegs (chosen) | 89.35 x 106 x 98mm | 269.6g | 13/13 | none |
| 2. one row of six (`options/single_row.py`) | 56.35 x 211 x 98mm | 428.1g (+59%) | 13/13 | none |
| 3. hooks only (`options/hooks_only.py`) | same | 269.4g | 9/9 | none |

- I chose 1 for its mass and its 3in hook span.
- Option 3 loses the pegs' lift and swing numbers, and the pegs are what stop the user's "must not come off when I pull a screwdriver out".

How it stays on:

- The pegs are 3.5mm long. They are a 5mm-wide section in a 6.35mm hole, two rows (2in) below the hooks. A straight pull lifts the holder only about 1.2mm (the check says 1.25; measured 1.19mm, `distance(peg_0.side[1], board.holes.side)`) before the pegs meet the hole tops.
- A downturn is 10mm long and needs 10mm of lift to clear.
- Deliberate release is by swinging the bottom out, hinged on the plate's top edge. The pegs are 63mm below that edge and free after 3.2deg. The downturn feet are 25mm below it and move 1.4mm, under their 2mm of room. Two checks compute these numbers.
- Not modelled: how hard a pull on a jammed screwdriver must be to do that swing. Only the weight of the holder and the other screwdrivers resists it.
- A board thicker than 1/4in leaves the downturns short of the board's back, so the holder would not hang.

Departures from a skill's convention:

- `mounting-and-bracing` arm-length does not apply, because the arm is the shelf.
- `mounting-and-bracing` wall-fixing is for screws into studs. This hangs on pegboard hooks at the top of the plate.
- `designing-for-fdm` hollow does not apply (a solid plate with through holes).
- The hooks' inside elbow is not filleted (see the corners item).
- Hook, peg and shaft-hole sections are teardrop or 45deg-pointed rather than round, so nothing overhangs and no `allow()` is used.

## Check items

- `designing-an-object/intake`: **holds**. The docstring "Intake" block marks each line given or assumed: purpose, load, pegboard, screwdrivers, the lock requirement, plain, fdm and PETG.
- `designing-an-object/options`: **holds**. Three options are listed with numbers from `aicad compare` (270g, 428g, 269g). Both structural options are modelled as subclasses in `options/*.py`, outside `parts/`.
- `designing-an-object/pieces`: **holds**. Holder (fdm, PETG), Pegboard (none, hardboard), Screwdriver (none, abs), placed by the `Mounted` assembly. `aicad inspect` shows each part's process and material.
- `designing-an-object/loads`: **holds**.
  - `aicad inspect parts/pegboard_holder.py mounted.holder` shows `rest -> body.side[seat] load -z (down)` and `wall -> body.side[back] load +z (up)`.
  - The build has no `load-unsupported`, `port-obstructed` or `load-on-brace` warning.
  - There is no hole-pattern port (no screws).
- `designing-an-object/skills-answered`: **holds**. This section answers every item.
- `designing-an-object/checks-pass`: **holds**. `build` gives `ok — 29 checks passed` with no diagnostics. `aicad test` gives `ok — 1 part passed`. No `allow()` is used.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Departures are in the docstring and in this report.
- `designing-for-fdm/orientation`: **holds**. The docstring "Printing" paragraph says it lies on its side, with the plate's side face (y = -53mm, the whole profile) on the bed, so the weight bends the shelf and plate root along the layers. `project.toml` sets `print_direction = [0, 1, 0]`.
- `designing-for-fdm/layers`: **holds**. The whole profile and the hooks' stem and downturn lie in the xz layer plane. The build has no `load-across-layers` warning. `rest` is -z and `wall` is +z, both 90deg from y.
- `designing-for-fdm/bed-face`: **holds**. The face at y = -53mm is the full profile, about 89 x 98mm. `bbox(mounted.holder)` has min y -53mm and the hooks and pegs sit inside y +-41.1mm. See `out/mounted.holder-along-y.png` and `out/mounted.holder-back.png`.
- `designing-for-fdm/overhangs`: **holds**. There is no `potential-overhang` warning. The brace is 45deg, the hook and peg sections have 45deg points (`pointed()`), and the holes are teardrops. No `allow()`.
- `designing-for-fdm/round-tops`: **holds**.
  - The 8.3mm shaft holes are teardrops with the point on +y, up the print (`teardrop()`, `out/mounted-top-section-xy-m42mm.png`). `measure mounted.holder.hole_1.side[0].diameter` gives 8.3mm.
  - The 5mm hook sections are pointed, not round.
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof. The shelf underside is a vertical wall in this print.
- `designing-for-fdm/walls`: **holds**.
  - `min_wall` passes with no `thin-wall` warning.
  - The plate is 5mm, the shelf 12mm and the brace solid.
  - The walls are not strictly uniform: the shelf is 12mm and the plate 5mm. The shelf is 12mm so a shaft is guided 12mm deep.
- `designing-for-fdm/hollow`: **not applicable**. It is a solid plate with through holes, with no pocket or hollow.
- `designing-for-fdm/corners`: **holds for the load path to the shelf, but does not hold at the hooks' elbow**.
  - The shelf's root has `.fillet(self.corner)` = 3mm, in the profile.
  - The hooks' stem-to-downturn inside corner is sharp. A `Fillet` there only reached the 1mm flats (1.26mm²) and cut the room behind the board from 2.0 to 1.71mm, so I reverted it.
- `designing-for-fdm/flex`: **not applicable**. There is no flexing feature. The hooks are rigid and held by geometry, not snap.
- `designing-for-fdm/bed-chamfer`: **holds**. The line `self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.end)` puts a 0.5mm chamfer on the bed face's edges.
- `designing-for-fdm/standard`: **not applicable**. There is no published standard. The pegboard's 1/4in holes and 1in grid were taken as given constants (`HOLE`, `PITCH`).
- `mounting-and-bracing/load-stated`: **holds**. `rest` is `load="down"` and `wall` is `load="up"`, both in the part's own axes (see `inspect` above). The build has no `load-unsupported` warning. I did not restate the loads on a forwarding port in the assembly.
- `mounting-and-bracing/arm-under-shelf`: **holds**. The shelf's flat top `rest` is the loaded port, and the handles stand on it. There is no `port-obstructed` or `load-on-brace` warning.
- `mounting-and-bracing/brace-below`: **holds**. The 45deg gusset is below the shelf. `drop` = 38mm is at least depth/2 = 35.5mm, in the check "the brace meets the shelf's underside half the arm's length or more from the plate".
- `mounting-and-bracing/arm-length`: **not applicable**. The arm is the shelf itself, as deep as two rows of 30mm handles. It does not carry a separate shelf.
- `mounting-and-bracing/wall-fixing`: **does not hold as written, and is a departure**.
  - There are no screws. Two hooks plus two pegs hang it on the pegboard's holes.
  - The hooks are at the top of the plate, as high as the plate goes, rather than within 15mm of an arm's top.
  - There are no studs or anchors, only the pegboard.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. Nothing is fixed to the shelf; the screwdrivers rest on it.
- `mounting-and-bracing/hanging`: **not applicable**. It is a pegboard accessory, not a cabinet or rack hung on a cleat or rail.
- `mounting-and-bracing/print-orientation`: **holds**. It lies on its side with the load along the layers, and there is no `load-across-layers` warning.

## Measurements

- 8mm biggest shaft:
  - `measure ... "mounted.holder.hole_1.side[0].diameter"` gives 8.3mm.
  - `"distance(mounted.driver_1.blade_side, mounted.holder.shaft_1)"` gives 0.15mm radial clearance. The six `gap()` checks pass with a 0.1 to 0.5mm band.
  - The blade bbox is 8mm: `"bbox(mounted.driver_1.blade)"` gives size 8 x 8 x 110mm.
- 30mm handles:
  - `"bbox(mounted.driver_1.grip)"` gives size 30 x 30 x 90mm.
  - `"distance(mounted.driver_0, mounted.driver_1)"` gives 5mm, and `"distance(mounted.driver_0, mounted.driver_3)"` gives 5mm, so neighbouring handles clear by 5mm.
- Six screwdrivers: `holder.hole_0..5` give 6 holes (3x2, 35mm pitch). `no_interference(driver_k, holder)` passes for k = 0 to 5.
- 1/4in holes, 1in grid:
  - Hooks 3 holes apart: `"mounted.holder.stem_0.side[4].center"` gives y -38.1mm and `stem_1` gives +38.1mm, so 76.2mm = 3in.
  - Hook section fits the hole: `"bbox(mounted.holder.stem_0)"` gives size 10.85 x 6 x 5mm, against the 6.35mm hole.
  - Nearest stem or peg to the board's hole wall: `"distance(mounted.holder.stem_0.side, mounted.board.holes.side)"` gives 0.0596mm, and `peg_0` gives the same. So there is 0.06mm below, and 1.19mm above the peg (`distance(mounted.holder.peg_0.side[1], mounted.board.holes.side)` = 1.186mm).
  - `no_interference(board, holder)` passes.
- Does not come off:
  - `"distance(mounted.holder.down_0.side[0], mounted.board.back)"` gives 2mm room behind the board's back.
  - `"distance(mounted.holder.outer_0, mounted.board.back)"` gives 7mm.
  - `"distance(mounted.holder.wall, mounted.board.front)"` gives 0mm (the plate sits on the board).
  - Lift: 1.19mm by measurement (1.25mm in the check), against a 10mm downturn.
- Overall: `"bbox(mounted.holder)"` gives min (-13.35, -53, -86), max (76, 53, 12), size 89.35 x 106 x 98mm. `"mass(mounted.holder)"` gives 269.6g.

## Friction

- Wanted: a way to tell what a hook or peg into a pegboard hole should look like. Had to write: my own hook (stem, downturn, 45deg-pointed section), lower pegs and a geometric lock check. Fix: a skill or example for pegboard and hole-pattern hanging hardware, with a `catalog` entry for pegboard holes and a lock convention.
- Wanted: `catalog pegboard` for the 1/4in hole and 1in pitch. Had to write: the constants `HOLE` and `PITCH` by hand. Fix: a catalog entry (it answered "no catalog item matches 'pegboard'").
- Wanted: a round peg printed on its side. Had to write: a `pointed()` polygon section. The round cylinders warned "round underside off the plate", and the lint text implied round was fine only where the feature rises from the plate. The fdm skill's round-top rule talks about holes, not pegs. Fix: say in the fdm skill that a protruding round peg or pin also needs a pointed or teardrop section when printed on its side, with a helper.
- Wanted: `Sketch.polygon(n=6, across_flats=)` to give 45deg faces. Had to write: a custom 6-point polygon. A pointy-up hexagon has 30deg faces, 60deg from vertical, and warned. Fix: the features help could note that faces slope 30deg, or offer an octagon or diamond.
- Wanted: to place a hole sketch at absolute (x, y). Had to write: a `Datum.frame` at the seat plane, because `.on(face, offset=)` measures from the face's centroid. A face with teardrop holes has a shifted centroid (measured 42.08, 0.25 against a calculated 42, 0), which silently misplaces the holes by 0.25mm. Fix: warn in `aicad help frames` that the centroid shifts with holes, or offer an absolute-origin placement.
- Wanted: a hole sketch to cut downward from a datum. Had to write: a datum with n = +z, because a cut runs against n. The `no-effect` error explained it. The sign rule is not in `help frames` or the skills. Fix: state in `help frames` that a cut runs against the plane's normal.
- Wanted: the polygon swap-axes mirror. `Sketch.polygon(points=)` refuses clockwise points with `invalid-sketch: polygon points run clockwise`. Fix: accept either winding.
- Wanted: to put a `Cylinder` or `Extrude` hook on a `Datum.frame`. Had to write: `setattr(self, f"stem_plane_{i}", Datum.frame(...))` in a loop, because inline datums are refused. Fix: `Datum.frame(...)` as an inline `.on()` argument, or a `self.add_datum(...)` helper.
- Wanted: a port to measure the board-facing face of a part that another feature attaches to. Had to write: the port on the opposite flat, `outer_i`. The stem standing on the board-facing flat triggers `port-obstructed`. Fix: let a `gap()` or `distance` take a feature face without a port, or exempt a port that has no load and is only for a gap.
- Wanted: `Fillet` on all edges between two faces of an extruded polygon. Had to write: nothing; the `Fillet(edges_between=)` on the elbow only reached the two 1mm flats and moved the downturn 0.3mm. Fix: let a fillet follow the whole edge chain between two features, not only the shared flats.
- Wanted: a motion or release check. Had to write: closed-form tilt and lift numbers inside `check()` from the model's params. The docs say aicad has no strength or motion check. Fix: a swing or removal check, or a `no_interference` swept along a rotation.
- Wanted: `compare` of an assembly against a part. Had to write: `parts/pegboard_holder.py:Holder` as the target, because the main file's `__main_part__` is the assembly. Fix: `compare` examples for files with `__main_part__` on an assembly.
- Wanted: a per-session scratch location. Had to write: my fillet experiment's backup in the scratchpad dir and delete it. No friction otherwise.
- Wanted: an `--option` name or `file:Class` form for options that import the main file. Had to write: `from parts.pegboard_holder import Holder`, which worked. Fix: note in the compare help that plain project imports work.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-2/project/out/mounted-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-2/project/out/mounted-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-2/project/out/mounted-back.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-2/project/out/mounted.holder-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-2/project/out/mounted.holder-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-2/project/out/mounted.holder-back.png` (the profile, hooks and pegs)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-2/project/out/mounted.holder-along-y.png` (looking down the print: the bed face)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-2/project/out/mounted-front-section-xz-m38.1mm.png` (the hook through the board's hole, and a shaft in its hole; this one is 1600x1200)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-2/project/out/mounted-front-section-xz.png` (the middle column of shaft holes, y = 0)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-2/project/out/mounted-top-section-xy-m0.6mm.png` (the stems in the board's holes)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-2/project/out/mounted-top-section-xy-m51.4mm.png` (the pegs)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-2/project/out/mounted-top-section-xy-m42mm.png` (the shaft holes through the shelf)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-2/project/out/compare/compare.png` and `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-2/project/out/compare/compare.md`

Files: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/pegboard_holder-2/project/parts/pegboard_holder.py`, `project.toml`, `.gitignore` (`out/` and `.aicad/`), and the option files `options/single_row.py` and `options/hooks_only.py`, which are outside `parts/`.