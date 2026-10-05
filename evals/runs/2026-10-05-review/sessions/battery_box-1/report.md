# Battery box (session battery_box-1): fdm, PETG

## Result

- **Builds:** yes. No error, no `deprecated` diagnostic. `aicad test` passes (1 part, 39 checks).
- **Checks passing:** 39/39. They are:
  - `no_interference` of lid/case, and of each cell with case and lid.
  - Per-cell `gap()` checks: positive button on its contact (1.2mm), negative end 3 to 8mm from its seat floor (spring), 0.2 to 0.3mm to the wall or divider each side, lid crush pad touching the cell.
  - Series chain: 4 cells, 6V, both terminals at the wire-hole wall.
  - `min_wall` on case and lid, wire hole size, seat and groove wall left behind (2mm).
  - Snap tongue: strain 0.41%, root fillet at least half the root width, length at least 5 times the root width, taper, bump flank resting on the groove flank, bump clear of the groove floor.
- **Warnings:** none. The only diagnostics were `unused-port` info lines, and I removed those by using the ports in `gap()` checks. No `allow()` anywhere.
- **Edit->build cycles:** about 16.
  - 1: `unassigned-feature`: inline Datum. The error text said to assign it to self.
  - 2: `invalid-sketch`: polygon points were clockwise. I added a `ccw()` helper.
  - 3 and 4: `duplicate-name` for the port `rim` (a feature) and `floor` (a param).
  - 5: lid/case and cell/case interference, plus "cannot multiply 4.5mm by 0.4mm" in the strain check.
  - 6: fixed the cell/case interference by modelling the 1mm button, and the strain check by dividing lengths first. The lid/case overlap remained.
  - 7: the lid/case overlap was my mistake about cut direction. An `Extrude(cut=True)` runs back along -n, so the seats and grooves were misplaced. I found it from a `--section xy:9.75` render showing the seats in the wrong places.
  - 8: `bad-feature-args`: `Holes.through()` refused a Datum.
  - 9: replaced it with a circle cut on the datum. Passed.
  - 10: 4 `gap()` fails: the nearest point to the wall face was the lip of the seat recess, 0.25mm away. I ported the seat floors instead.
  - 11 to 13: the neg-end seat checks, the groove constants and the extra checks.
  - 14: `aicad review` failed `walls` on 0.6mm recess "webs". I made the seats 1.2mm deep, the walls 3.2mm and the rim 18.2mm.
  - 15: I tried `load="up"` on the cells. The build then listed `mounting-and-bracing` (a wall-bracket skill), so I reverted.
  - 16: the `lid_part` hook for the compare option.
- **Skills the final build lists:** designing-an-object, designing-for-fdm
- **Matches the conventional design:** partially.
  - **Matches.** It is a rectangular tub with four cell bays and dividers, with a lid that snaps on. The negative end of each cell takes a spring contact and the positive end a flat contact plate. Link strips join the cells in series, and both terminals leave by one wire hole. The tub is one pocket cut down from the top, printed open side up.
  - **Short of yes: the language.** The contacts, springs and wires are bought-in hardware. I model only their seats and give them in the bill of materials. aicad has no battery or contact catalog (`aicad catalog battery` and `catalog AA` return nothing), so the AA sizes (14.5 x 50.5mm) and the contact sizes are my own numbers.
  - **Short of yes: the guidance.** No skill covers a snap lid on a box that holds no board. I used `designing-for-fdm`'s snap rules and `housing-electronics`' lid ideas by analogy.

## Design

Pieces:
- **Case** (`parts/battery_box.py:Case`, PETG, fdm). One tub, 62.4 x 70 x 18.2mm.
  - Four 15.0mm cell bays separated by three 1.2mm dividers, 2.5mm solid floor, 3.2mm walls, 1.5mm rounded inside corners, 0.5mm bed chamfer.
  - Five contact seats in the end walls, 1.2mm deep with a 45deg roof: two single seats for the terminals and three spanning link strips.
  - A 3.5mm wire hole through the left end wall.
  - Two 45deg-flanked snap grooves in the long walls.
  - It joins the lid on the rim (`joint(case.rim, lid.seat)`) and holds the cells by bays and seats.
- **Lid** (PETG, fdm). A plate 2mm thick, printed outside face down, with a 0.5mm bed chamfer.
  - Two snap tongues are cut out of the plate itself by a U-slot, so they bend in the bed's plane. Each tapers from 3.0mm at the root to 1.6mm at the tip, has a 1.5mm root fillet and is 21mm long.
  - A post and a 45deg bump on each tongue tip click into the groove.
  - Eight 1.2mm crush pads, two per cell, touch the cell tops.
  - It is turned over onto the rim by the joint.
- **Cell** x4 (`process = "none"`, custom `aa_cell` material, 2.8g/cm3). A body plus a 1mm button, 50.5mm long overall. Placed with `.at()`, with the odd cells turned 180deg. The wiring walk (`positive_ends()`) decides which end is positive.
- **Bought in, in the docstring's bill of materials, not modelled:** 5 battery contacts, with springs on the negative ends, and 2 x 22AWG wires.

Options:
1. **Chosen:** the in-plane tongue lid.
2. The vertical-post hook lid, modelled in `options/battery_box_hooks.py` and compared.
3. Cells stacked 2x2, rejected without modelling (not a joint choice; needs an overhang or support).
4. A screwed lid, rejected because the user asked for no tools.

`aicad compare parts/battery_box.py --option "hooks options/battery_box_hooks.py"`:

| option | status | size | mass | checks | lints |
|---|---|---|---|---|---|
| in-plane tongue (chosen) | ok | 62.4 x 70 x 20.2mm | 133.3g | 39/39 | none |
| vertical hooks | FAILED | 62.4 x 70 x 20.2mm | 133.8g | 33/34 | none |

The hook option fails its strain check: root strain 10.3% against the tongue's 0.41%. Printed upright, a 4mm post would have to bend 0.4mm across the layers. The compare file sits outside `parts/` so `aicad test` does not build it.

Departures from a skill's convention (also in the docstring):
- `designing-for-fdm` walls: 3.2mm walls are not uniform with the 2mm lid and 2.5mm floor. This leaves 2mm behind the seats and grooves. The 1.2mm dividers, posts and pads are all at least `min_wall`.
- `designing-for-fdm` corners: the divider and pad roots are square. No load runs through them.
- `designing-an-object` loads: the cells sit on the floor along a line. The case's `cell_seat` port (`load="down"`) states it. The cells have no loaded port of their own, because a load on a round face is read by no lint, and stating one made the build list `mounting-and-bracing`.
- The lid has no `load=`, as it is a closure.

## Check items

Both skills' items were answered from the final build (`aicad review parts/battery_box.py`: 1 holds, 0 fail, 19 need judgement).

- `designing-an-object/intake`: **holds**. The docstring's "Intake" block marks each line given or assumed: purpose, load, lid, wires, process and material, look, layout, fixings.
- `designing-an-object/options`: **holds**. The docstring lists 4 options and the choice. The two plausible structures (the in-plane tongue lid and the vertical hook lid) are both modelled, and the why cites `aicad compare`: 39/39 against 33/34, strain 0.41% against 10.3%, same size, 133.3g against 133.8g.
- `designing-an-object/pieces`: **holds**. One Part per piece: `Case`, `Lid`, `Cell` x4 (`process = "none"`, material `aa_cell`), placed by `BatteryBox`. Each part's process and material come from `project.toml` (fdm, petg) or its own class.
- `designing-an-object/loads`: **holds**.
  - The only carrying port is `case.cell_seat`, `load="down"` (`aicad inspect` shows "load -z (down)").
  - There is no `load-unsupported` or `load-unstated`.
  - The lid is a closure and needs none.
  - The cells carry no port load, for the reason given under Departures. The review lists them and the lid as "no port states a load", and I answer them this way.
- `designing-an-object/skills-answered`: **holds**. All items of both listed skills are answered here.
- `designing-an-object/checks-pass`: **holds**. `aicad build` gives "ok - 39 checks passed", no warnings, and `aicad test .` gives "ok - 1 part passed". The review reports holds.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See the Departures list above. The review also asks for webs under 2mm and unfilleted roots to be named.
  - **Seat "webs".** The 1.2mm figures between `pocket.side[left]` or `[right]` and `seat_N.side[1]` are the seats' own recess depth, which is air. The wall behind each seat is 2.0mm (check "a seat is as deep as its 1.2mm contact (flush) and leaves 2mm or more of wall").
  - **Dividers.** The 1.2mm web between `divider_j.front` and `.back` is the divider's thickness, equal to `min_wall`. No screw, insert or clamp load goes through it.
  - **Roots.** The unfilleted roots are the dividers' and pads' roots, named above.
- `designing-for-fdm/orientation`: **holds**. The docstring says the case prints open side up, floor on the bed, and the lid prints plate down, its outside face on the bed, posts up. Both are modelled that way up with the default +z print direction. Evidence: `out/case/battery_box.case-bottom.png` and `out/lid/battery_box.lid-top.png`.
- `designing-for-fdm/layers`: **holds**. The only flexing part is the snap tongue, cut out of the plate so it bends in the bed's plane. There is no `load-across-layers` warning (the review lists "no load-across-layers"). The vertical-hook option shows the alternative failing (10.3% strain).
- `designing-for-fdm/bed-face`: **holds**. The case bottom and the lid's outside face are single flat faces. The renders `out/case/battery_box.case-bottom.png` and `out/lid/battery_box.lid-top.png` show nothing reaching below them. The bed faces are 62.4 x 70mm.
- `designing-for-fdm/overhangs`: **holds**. There is no `potential-overhang` warning and no `allow()`. The bump flanks, seat roofs (`seat_k.side[0]` or `[2]` at 45deg) and groove roof are drawn at 45deg.
- `designing-for-fdm/round-tops`: **holds**. The only hole in an upright wall is the wire hole, 3.5mm: `aicad measure parts/battery_box.py "bbox(battery_box.case.wire_hole)"` gives size 3.2 x 3.5 x 3.5mm, under 5mm. The case check "the wire hole passes two 22AWG wires side by side (3.2mm) and stays under max_round_top (5mm)" passes.
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof. The seats and the groove have 45deg roofs and the slots are vertical through-cuts in a plate lying flat.
- `designing-for-fdm/walls`: **holds**. `min_wall` passes on the case and the lid (thinnest 1.2mm: dividers, posts, bumps). There is no `thin-wall` warning. The review's seat "webs" are recess depth, not wall (see `explained` above). The 2mm-behind-the-seat and groove checks pass.
- `designing-for-fdm/hollow`: **holds**. The case is one pocket cut down from the top (`self.pocket = Extrude(..., cut=True)`), stopping 2.5mm above the bed. There is no Shell. The lid is a plate.
- `designing-for-fdm/corners`: **holds**. The cavity's vertical corners and the tongue root are filleted 1.5mm (check "tongue root fillet half the root width or more"). The dividers' and pads' roots are square and not on a load path (named under Departures).
- `designing-for-fdm/flex`: **holds**. The tongue flexes in the bed's plane. It tapers 3.0mm to 1.6mm (check "tongue tapers from root to tip"), has a 1.5mm root fillet, and is PETG. Strain is 0.41% (check "snap tongue root strain 0.41% under 0.8%").
- `designing-for-fdm/bed-chamfer`: **holds**. `Chamfer(0.5*mm, edges_of=self.body.start)` on the case and `edges_of=self.plate.start` on the lid. The chamfer on the lid is applied before the slots are cut.
- `designing-for-fdm/standard`: **not applicable**. No published standard is involved. AA sizes are ANSI C18 maxima, used as a size to fit, and no skill covers them.

## Measurements

The user gave counts and intents, not millimetres. Each is measured:
- **Four AA cells.**
  - `aicad measure parts/battery_box.py "bbox(battery_box.cell_0)"` gives size 50.5 x 14.5 x 14.5mm. The four cells are in the bays, and `no_interference(cell_i, case)` and `(cell_i, lid)` pass.
  - The bay is 15.0mm wide and the cavity 56mm long: `"bbox(battery_box.case)"` gives 62.4 x 70 x 18.2mm outside (3.2mm walls), and the whole assembly with the lid is `"bbox(battery_box)"`, 62.4 x 70 x 20.2mm.
- **About 6V in series.**
  - The check "4 cells in series, 6V nominal" passes.
  - `positive_ends()` walks the chain 0, 1, 2, 3.
  - The check "both terminals are at the left end wall, where the wire hole is" passes.
  - The positive buttons rest on their seats and the negative ends on springs:
    - `"distance(battery_box.cell_0.pos, battery_box.case.seat_3_floor)"` = 1.2mm (the contact's thickness).
    - `"distance(battery_box.cell_0.neg, battery_box.case.seat_0_floor)"` = 6.7mm (3mm solid to 8mm free: working spring).
- **Lid snaps on by hand, no tools.**
  - `"bbox(battery_box.lid.post_back)"` gives y 30.4 to 32.2mm; the groove, `"bbox(battery_box.case.groove_back)"`, gives y 31.8 to 32.3mm. The bump enters the groove.
  - The check "the bump's upper flank rests on the groove's, 0.05mm between (0 to 0.1mm)" passes.
  - The check "snap tongue root strain 0.41% under 0.8%" passes. The tongue deflects 0.4mm.
  - The 45deg retaining flank lets it release by hand.
- **Hole for the two wires.** `"bbox(battery_box.case.wire_hole)"` gives 3.5mm across at (-29.6, -16.2, 9.75), centred on the cells' axis height in the left end wall, for two 22AWG wires (2 x 1.6mm = 3.2mm side by side).
- **Nothing rattles.**
  - `"distance(battery_box.cell_0.side, battery_box.case.front_wall)"` = 0.25mm. The same command with `cell_3` and `back_wall` also gives 0.25mm.
  - `"distance(battery_box.cell_1.side, battery_box.case.div_0_back)"` = 0.25mm, and `cell_0.side` to `div_0_front` is also 0.25mm.
  - `"distance(battery_box.cell_0.side, battery_box.lid.pad_tip)"` = 0mm (the pad touches).
  - These are limits on the nominal cell: a cell up to 0.2mm over size still fits, since each side has 0.25mm.
  - Along the cell: the button rests on its contact (1.2mm) and the negative end on a spring, as above.
- **Mass.** `"mass(battery_box)"` = 133.296g in all. Case 30.7g, lid 10.8g, each cell 22.95g.

## Friction

- Wanted: battery and AA dimensions, and a battery-contact catalog item. Had to write: my own constants (14.5 x 50.5mm, a 5.5mm x 1mm button, contacts 1.2mm over all, spring 3 to 8mm), named in the docstring. Fix: a catalog entry for AA/AAA/18650 cells and common battery contacts (`aicad catalog battery` returns "no catalog item matches").
- Wanted: `Extrude(cut=True)` on a Datum to cut in the direction I expected. Had to write: a datum at the far end of the cut, after a first build put the seats in the wrong places (found only from a section render). Fix: say in `aicad help features` and the README that a cut runs back along -n (opposite to a non-cut extrude), and that `Datum.frame(normal=...)` cuts the other way from a face with the same n.
- Wanted: `Holes(...).through(datum)` to place a hole by a point I know, since the face centroid drifts when seats cut into the wall face (the hole landed 0.17mm off the axis height). Had to write: a circle `Extrude(cut=True)` on a `Datum.frame`. Fix: let `Holes.through` take a Datum, or note in `aicad help frames` that a cut face's centre moves.
- Wanted: `Sketch.polygon(points=...)` to accept either winding. Had to write: a `ccw()` helper, because "polygon points run clockwise" is an error when mirroring a profile. Fix: reverse automatically, or add `mirror()` for polygons.
- Wanted: the `gap()` between a cell's end and a wall. Got: the nearest point was the lip of a seat recess cut in that wall (0.25mm), not the face I meant. Had to write: a port on each seat's floor (`seat_k.side[1]`) and an index function to find the right one. Fix: the docs already warn about this in `help frames` ("on a grooved or cut face the nearest point may be a lip"), but a way to say "this face, not its lips" would help.
- Wanted: to state that cells are carried. Had to leave it off the cells (a `load="up"` on the round face made the build list `mounting-and-bracing`, a wall-bracket skill with 8 items almost all not applicable). Fix: list that skill only when a load is across a flat face, not a curved one, or state in `designing-an-object` how a cylinder resting on a floor is to be declared.
- Wanted: `aicad review`'s `walls` item to separate a recess depth from a wall. It measured the 0.6mm, then 1.2mm, recess depth of each contact seat (air) as a "web" under `min_wall`, and a failed review forced me to enlarge seats, walls and the rim to clear it. The same item also called the lid's 1mm crush pad a web. Fix: only measure between opposite faces with material between them, or say in the item's text that a recess depth reads as a web.
- Wanted: the build to list `housing-electronics` or a snap-lid guide for a box with no board. Had to write: the snap from `designing-for-fdm`'s flex rules and the lid ideas from `housing-electronics` by analogy. The skills are silent on a snap-on lid for a box with no board (the lid in `housing-electronics` is a screwed one). Fix: a "snap lid" recipe (tongue in the plate, bump and groove, 45deg flanks, strain formula) in `designing-for-fdm` or a small skill.
- Wanted: to place a part's frame by a plain `at=(x, y, z)`. Learned the Datum's `at` is in the owner's frame, but only by the build result; the README says so, but not that the frame's `u`/`v` differ for each `normal` until you look at `help frames`. Fix: a short worked "plane across the part" example in the README.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/battery_box-1/project/out/battery_box-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/battery_box-1/project/out/battery_box-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/battery_box-1/project/out/battery_box-right-section-yz.png` (yz:0 through the cells, dividers, pads, posts and grooves)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/battery_box-1/project/out/battery_box-iso-section-xz-31.3mm.png` (through a snap post and groove)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/battery_box-1/project/out/battery_box-iso-section-xz-m16.2mm.png` (through the wire hole)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/battery_box-1/project/out/battery_box-top-section-xy-9.75mm.png` (the cells' axis plane: seats, link strips, springs, wire hole)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/battery_box-1/project/out/case/battery_box.case-bottom.png` (the case's bed face)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/battery_box-1/project/out/lid/battery_box.lid-top.png` (the lid's bed face, outside face)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/battery_box-1/project/out/lid/battery_box.lid-bottom.png` (the lid's underside: tongues, slots, posts, pads)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/battery_box-1/project/out/compare/compare.png` and `compare.md` (the two snap options side by side)

The project is `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/battery_box-1/project`: `project.toml`, `parts/battery_box.py`, the compare option `options/battery_box_hooks.py`, and `.gitignore` (`out/` and `.aicad/`).