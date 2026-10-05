# Battery box (session battery_box-1): fdm, PETG

## Result

- **Builds:** yes. `aicad build parts/battery_box.py` gives "ok — 62 checks passed", with no errors, no warnings and no `deprecated` diagnostic. `aicad test` on the project passes (1 part).
- **Checks passing:** 62/62.
  - 41 are `no_interference` checks: lid, 4 cells and 5 contact strips against the case, lid and each other.
  - 8 are cell-to-web `gap()` checks, 0.05 to 0.2mm.
  - `min_wall` on the case and the lid.
  - 4 snap-tongue checks: root strain, length at least 5 times the root thickness, root fillet at least half the thickness, taper.
  - 11 computed rule checks:
    - lid tongue clearance is 0.2 to 0.3mm;
    - lid slide along x is 0.7mm or less;
    - a bump enters the groove by 0.3 to 0.9mm;
    - four cells in series through the strips;
    - wire hole passes two 1.7mm wires;
    - wire hole is 5mm or less across;
    - springs keep their preload over the cell length tolerance;
    - foam squeeze is 15 to 50%;
    - lane equals cell plus 0.3mm.
- **Warnings:** none.
- **Edit->build cycles:** about 22.
  - Failures, in order:
    - a clockwise polygon (`invalid-sketch`);
    - a Shell floor face split by the bulkhead (`reference-cardinality`; fixed with a `Datum.offset`);
    - ports and features sharing a name (`duplicate-name`) four times;
    - inline datums (`unassigned-feature`);
    - a plain attribute passed as a param (`unknown-param`);
    - `ambiguous-part` (fixed with `__main_part__`);
    - area multiplication in the strain formula (fixed with ratios);
    - a groove that cut the wrong way round (the cut runs against n);
    - a wire hole at the wrong height;
    - lints that pulled in `mounting-and-bracing`.
  - I found each fix from the diagnostic text or from `aicad measure bbox(...)`.
- **Skills the final build lists:** designing-an-object, designing-for-fdm.
- **Matches the conventional design:** partially.
  - Matches: four cells in a row, alternately turned, with strips joining them at alternate ends so both wires leave at one end. Cells sit in lanes between webs, with spring and flat contacts and a foam pad under the lid. The lid snaps on without tools.
  - The contact strips are modelled as bought-in plates with a spring envelope. They are held by a floor slit plus the cell pressure, not clipped or barbed (author and language: no barb or clip feature).
  - The lid is a flat plate with four tongues cut free of it, not a rim latch (guidance and author).
  - No load is stated on any port. Every load I tried either triggered `load-across-layers` or listed `mounting-and-bracing` (guidance gap, see Friction).

## Design

Pieces:
- **Case** (fdm, PETG).
  - Shell with 2.4mm walls and floor, 66.3 x 72 x 19.7mm.
  - 5 webs (1.6mm) form four 14.8mm lanes.
  - A 2mm bulkhead makes a 5mm wire bay at the left end.
  - 5 floor slits hold the contact strips.
  - A 4mm wire hole in the left wall.
  - A 44deg groove in each long wall.
  - 0.5mm bed chamfer.
  - The lid joins it by `joint(case.rim, lid.seat)`.
- **Lid** (fdm, PETG).
  - 2mm plate with four snap tongues.
  - Each tongue is a strip of the plate cut free by slits, 17mm long, tapered 1.8 to 1.2mm, with a 0.9mm root fillet.
  - It carries a 0.8mm bump with 44deg faces.
  - It prints plate down, so the tongues bend in the layers' plane.
  - The tongues click into the case's grooves.
- **Cell x4** (none, "alkaline_aa" material in `project.toml`). Placed in the lanes with `.at()`.
- **Contact x5** (none, steel). 3 bridges and 2 wired singles, each standing in a floor slit, spring envelope 3.5mm x 8mm. The wired singles have a flap over the bulkhead and a leg in the bay for the wire.
- **Bought in, not modelled:** 4.5mm foam sheet under the lid (squeeze computed), 22 AWG wire.

Options:
1. **Friction/bead lid** (`options/battery_box_bead.py`, kept out of `parts/`).
   - `aicad compare parts/battery_box.py --option "bead options/battery_box_bead.py"`: both 66.3 x 72 x 21.7mm, 148.19g against 148.68g, 11 parts each, checks 62/62 against 58/59.
   - The bead lid fails its strain check: 5.6% against PETG's 1.5%, because a 4mm wall is a 4mm beam that bends across the layers.
2. **Four snap tongues (chosen).** Root strain is 0.47%.
3. **Screwed lid.** Needs a tool, which the user ruled out. Not modelled.
4. **2 x 2 block.** 29.6mm tall and needs a divider. Not modelled.

Departures from a skill's convention:
- **`hollow`:** the case is a Shell, because its floor is a wall like the others.
- **`loads`:** no port states a load, because every attempt backfired.
  - A load on the floor datum listed `mounting-and-bracing`.
  - A load "up" on the underside gave a `load-across-layers` warning.
  - The loads item is answered "free-standing, none stated".
- **Tongue clearance** is checked by a param check plus `aicad measure`, not a `gap()`. The face ports for a `gap()` are obstructed by the parts standing on them, and `port-obstructed` lists `mounting-and-bracing`.
- **Contact strips** stand in floor slits, not wall pockets, because a pocket's flat roof would be an overhang.

## Check items

- `designing-an-object/intake`: **holds**. The docstring has an Intake block with purpose, what it holds, 6V, lid, no-rattle, plain or fancy, process and sizes, each marked given or assumed, plus a bill of materials.
- `designing-an-object/options`: **holds**. The docstring lists 4 options and the choice. The two plausible lid structures are both modelled, and the why cites `aicad compare`: 62/62 against 58/59, strain 0.47% against 5.6%. The compare sheet is `out/compare/compare.png`.
- `designing-an-object/pieces`: **holds**. Case, Lid, Cell and Contact are separate Parts, each with a process (fdm, or none for bought-in parts) and a material. `BatteryBox` is an Assembly that places them.
- `designing-an-object/loads`: **holds**, as free-standing with none stated. The box rests on the bench with its cells inside and has no bracket, hook or cleat. The lid rests on the rim, a closure, so it needs no load. There are no ports with a load, so no `load-unsupported` warning.
- `designing-an-object/skills-answered`: **holds**. This section answers every item of both skills.
- `designing-an-object/checks-pass`: **holds**. 62/62 pass, no warnings, no `allow()`.
- `designing-an-object/measured`: **holds**. The user gave four AA cells, about 6V, one wire hole and a snap lid. See Measurements.
- `designing-an-object/explained`: **holds**. The Departures paragraph above and the docstring's departures section.
- `designing-for-fdm/orientation`: **holds**. The docstring says the case prints open side up on its floor and the lid plate down with its tongues up; both are modelled that way up with `print_direction` +z. The cells' weight is compression along the layers.
- `designing-for-fdm/layers`: **holds**. Only the tongues flex. Each is a strip of the plate in the layers' plane (bbox of `tongue_back_r`: z 15.7 to 21.7mm, y 30 to 33.3mm), so it bends along the layers, and there is no `load-across-layers` warning.
- `designing-for-fdm/bed-face`: **holds**. `bbox(battery_box.case)` minimum z is 0mm and the floor's outside is flat, 66.3 x 72mm. Render: `out/battery_box-bottom.png`. The slits are cut from the top and stop 1.4mm above the bed.
- `designing-for-fdm/overhangs`: **holds**. There is no `potential-overhang` warning and no `allow()`. The groove and bump faces are 43.7deg, the slits are open at the top, the webs stand on the floor, and the wire hole is round.
- `designing-for-fdm/round-tops`: **holds**. The wire hole is 4mm (`battery_box.case.wire_hole.wall.diameter` = 4mm), under `max_round_top` 5mm. The check "wire hole is round and 5mm or less" passes.
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof.
- `designing-for-fdm/walls`: **holds**. The case wall is 2.4mm, the webs 1.6mm, the bulkhead 2mm, the lid plate 2mm and the tongues 1.2 to 1.8mm. `min_wall` passes on case and lid, and there is no `thin-wall` warning.
- `designing-for-fdm/hollow`: **not applicable**. The case floor is a wall like the others, so a Shell is correct.
- `designing-for-fdm/corners`: **not applicable**. There is no load path. The only inside corner that matters, the tongue root, has a 0.9mm fillet (see `flex`).
- `designing-for-fdm/flex`: **holds**.
  - The tongues flex in the plane of the layers.
  - They taper (check "snap tongue tapers") from 1.8 to 1.2mm.
  - The root fillet is 0.9mm, half of 1.8mm (check "root fillet is at least half the root thickness").
  - Length is 17mm, over 5 times the root thickness (check passes).
  - Strain is 0.47% against 1.5% (check "snap tongue root strain ... = 0.47%").
  - The material is PETG.
- `designing-for-fdm/bed-chamfer`: **holds**. `Chamfer(0.5mm, edges_of=self.body.bottom)` on the case, and four `bed_edge_*` chamfers on the lid plate. The internal slit edges are not chamfered.
- `designing-for-fdm/standard`: **not applicable**. AA cell dimensions are a published standard, but they are only used as sizes (`CELL_D`, `CELL_L`, cited in the docstring). No part is made to a standard's shape.

## Measurements

- Four AA cells: the lanes are 14.8mm wide for 14.5mm cells.
  - `aicad measure parts/battery_box.py "distance(battery_box.cell_0.side, battery_box.case.lane0_a)"` = 0.15mm. `lane0_b`, `lane1_a` and the rest also come out at 0.15mm.
  - `mass(battery_box.cell_0)` = 23.3g.
- Series, about 6V: the check "four cells in series" follows the current through the strips and passes. The strips join lanes [0, 1, 2, 3] from the left - wire to the left + wire.
- Wire hole for the two wires: `battery_box.case.wire_hole.wall.diameter` = 4mm, at (-31.95, 0, 8.4). That is 0.6mm over two 1.7mm wires.
- Snap lid:
  - `distance(battery_box.lid.tongue_back_r.side[outer], battery_box.case.cavity.inner[battery_box.case.body.back])` = 0.3mm. The front tongue also reads 0.3mm.
  - `distance(battery_box.lid.bump_back_r.side, battery_box.case.groove_back.side)` = 0.043mm (the bump's upper flank against the groove's, so the lid cannot rattle).
- Overall: `bbox(battery_box)` is 66.3 x 72 x 21.7mm, and `mass(battery_box)` is 148.2g (the case is 34.2g and the lid 12.3g).
- Foam squeeze under the lid: 20% (13.7mm cell) to 38% (14.5mm cell), from the check.

## Friction

- Wanted: a load on the cells' resting face, as `designing-an-object/loads` implies. Had to write: no load, justified as free-standing. A datum floor port with `load="down"` lists `mounting-and-bracing` ("load across"), and a face-port "up" on the underside gives `load-across-layers`. Fix: let a load that points into its face on a flat horizontal port of a free-standing box be read as square. Or say in the skill what a box of cells should state.
- Wanted: a `gap()` from a lid tongue's face to the case wall, per `fitting-parts` and `housing-electronics`. Had to write: a param check plus `aicad measure distance(...)`. A `Datum.frame` port is refused by `gap()` ("expected a face"), and a face port on the wall is `port-obstructed` because the webs stand on it. Fix: let `gap()` accept frame ports, or exempt ports that are used only by a `gap()` from `port-obstructed`. Also, `port-obstructed` lists `mounting-and-bracing` even when the warning is allowed, which drags in an irrelevant skill.
- Wanted: `Holes(..., at=[(0, v)]).through(cavity.inner(face))` with v measured from the inner face's centre. Had to write: v measured from half the box's height, 9.85mm. `.center` of the inner face is 11.09mm but the hole landed at 9.85mm. Fix: have the hole offset use the face frame that `aicad measure ...center` and `aicad help frames` describe, or document it.
- Wanted: a cut Extrude along +x from a frame at -x. Had to write: the frame at +x with the cut running against n (-x). The docs do say a cut runs against n, but it cost a build. Fix: an example showing a cut on a `Datum.frame` along an axis.
- Wanted: `gap()` or `distance()` on a cell's curved side from the Assembly, then `Cell.port("side", body.side)`. This works, but a port with nothing joined reports `unused-port` info for the cells not used in a gap. Fix: none needed; noted.
- Wanted: a polygon in any winding. Had to write: counterclockwise points, reversed for the mirrored side. Fix: normalise the winding, or mention it in `help features`.
- Looked for and did not find:
  - **Contact strip and spring dimensions.** I looked for a 4 x AA holder's published contact and spring dimensions (Keystone 2476 and similar). The RS Online page returned 403, and the Printables 4 x AA holder page returned 403. I only found 0.010in spring steel. SPRING_C, SPRING_D, SPRING_FREE and FOAM are assumptions, labelled as such.
  - **PETG snap strain.** Sources disagree: 1.5 to 2% against 3 to 5%. I used the conservative 1.5%.
  - **A print-in-place lid and snap-tongue example.** The skills only describe a lid lip with screws.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-1/project/out/battery_box-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-1/project/out/battery_box-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-1/project/out/battery_box-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-1/project/out/battery_box-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-1/project/out/battery_box-iso-section-yz-7mm.png` (through the snap bump and groove)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-1/project/out/battery_box-iso-section-xz.png` (through the wire hole and the bay, y=0)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-1/project/out/battery_box-iso-section-xz-m8.2mm.png` (through a cell lane, contacts)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-1/project/out/battery_box-iso-section-xy-9mm.png` (cells, springs, strips, bay)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-1/project/out/battery_box-iso-section-xy-16.5mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-1/project/out/battery_box.lid-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-1/project/out/battery_box.lid-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/battery_box-1/project/out/compare/compare.png` (snap-tongue lid against bead lid)