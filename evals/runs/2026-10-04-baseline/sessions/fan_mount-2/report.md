# Electronics case with a 40mm fan (session fan_mount-2): fdm, PETG

## Result

- **Builds:** yes. `aicad build parts/fan_case.py` is ok with no diagnostics. The `--json` reply has `ok: true` and `diagnostics: []`, so there is no deprecated diagnostic either.
- **Checks passing:** 28/28.
  - Project's own checks, unchanged: `min_wall`, the self-tap and insert bosses, the lid's lip `gap`, the board's clearances, the counterbore reach, the screwdriver reach to the feet's screws, and `no_interference` for board, case, lid and plug.
  - New for the fan (14):
    - `no_interference` of the fan with case, board and lid.
    - Fan clears the floor by 1mm or more, the lid's lip by 0.5mm or more, the board's edge by 5mm or more, and the corner bosses by 5mm or more.
    - Fan pitch matches the grille's.
    - Feet's screws stay on the 136 x 66mm pattern (given).
    - Board stays at x = -17.5mm on 72 x 47mm (given).
    - Each fan screw hole keeps a web of 1.2mm or more from the slots.
    - Grille leaves 40% or more of its disc open (52% actual).
    - Grille disc stays inside the fan's square.
    - Lower screw heads clear the feet's tabs.
  - `aicad test` passes: 1 part, 28 checks.
- **Warnings:** none.
- **Edit->build cycles:** 10, five of them failing builds.
  - Main part:
    - `ambiguous-joint` on the fan's square pattern. The message named the fix, `turn=`.
    - A check that multiplied lengths: "aicad has no area quantities yet". The message gave the workaround, so I computed the open fraction in plain mm numbers.
    - The `make_case` / `make_lid` refactor, the docstring and the bill of materials all built clean.
  - Option file `options/fan_case_lid.py`:
    - `reference-cardinality`: `plate.top` is split into 5 faces by the notches.
    - `Holes.through()` refused a Datum (`bad-feature-args`).
    - `bad-port`: `lip_pocket.end` is 5 faces. Fixed by using `lip_pocket.end` for the holes and leaving `face=` off the port. I found these from the error text.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, fitting-parts, housing-electronics, mounting-and-bracing. mounting-and-bracing appeared only once the fan's loaded port existed.
- **Matches the conventional design:** partially.
  - The fan is a bought-in part with its 32mm hole square, M3 screws in from outside, a pointed-slot grille guard, clearance to board, lid lip and floor, and the feet and board untouched.
  - Short of yes because of the guidance: no skill says anything about fans (size, hole spacing, grille and airflow direction, or how to model a bought-in fan). I took those numbers from general knowledge and marked them assumed.
  - The grille is my choice, not a skill convention. It blocks about half the fan's disc, which a bare round opening would not. A bare 34mm opening cannot print here without a flat bridge, because its 45deg point would reach z = 47.

## Design

**Pieces**
- Case (fdm, PETG, project default): the existing tub and four feet, plus on the +x end wall a grille of 7 pointed slots (3mm slots on 2mm webs, each a chord of a 34mm disc) and four 3.7mm `clearance(M3)` holes on a 32mm square. It joins the lid on the rim and the fan by the hole pattern.
- Lid (fdm, PETG): unchanged.
- Board (none, fr4): unchanged, on its standoffs.
- Plug (tool): unchanged.
- **New** Fan (process none, material `fan_body`, 1.25g/cm3 in `project.toml`, so the 40 x 40 x 10mm envelope weighs 19.6g). It has 3mm frame holes on the 32mm square and is joined by `joint(case.fan, fan.mount, turn=0deg)` to the inside of the +x end wall. Its `back` port is `load="up"` in its own axes (the wall's clamp push). The M3 screws come in from outside and thread into the fan's frame.

**Options.** Compared with `aicad compare parts/fan_case.py --option "lid options/fan_case_lid.py"`:
- Fan on the +x end wall (chosen): 156 x 80 x 50mm, 232.1g, 4 parts, 28/28 checks, no lints. The fan has 25.5mm of air to the board and a grille guard.
- Fan under the lid over the board (`options/fan_case_lid.py`, which builds): 156 x 80 x 50mm, 230.4g, 4 parts, 19/19 checks, no lints. The fan sits 7.9mm over the components, and the fan and its lead come off with the lid, which is screwed into inserts and comes off often.
- Fan under the floor was rejected: the floor and the feet lie against the bench.
- I chose the wall so the lid stays a plain lid and the fan stays wired in the tub. The option file is outside `parts/` so `aicad test` does not build it.

**Departures**
- Hole-pattern ports and loads: `case.fan` takes no `load=`, so the clamp load is on the fan's face port `back`, as designing-an-object says.
- mounting-and-bracing is bracket and shelf guidance; its items are not applicable beyond `load-stated`.
- Round-top rule: the 3.7mm screw holes are round in an upright wall, which the 5mm limit allows.
- Orientation assumptions: the +x end is assumed to face open air, and the case is mounted floor-flat to the bench. The bench orientation is not stated, so I did not restate the loads in the assembly.

## Check items

- `designing-an-object/intake`: **holds**. The docstring has "The change asked for (given)", the Intake list and a "the fan:" line, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists the three fan options, with the chosen one and why. Both plausible structures are modelled and the `aicad compare` numbers are cited (232.1g vs 230.4g, 28 vs 19 checks, 25.5mm vs 7.9mm).
- `designing-an-object/pieces`: **holds**. One Part per piece: ControlBoard, Case, Lid, Fan, plus the Plug tool. `FanCase` is the Assembly. `aicad inspect` shows each piece's process and material.
- `designing-an-object/loads`: **holds**.
  - `inspect` shows `fan.back` load +z (up), `case.clamp` -z (down), and `pcb.underside` +z (up).
  - The hole-pattern ports (`case.fan`, `case.board`, `case.mounting`) have none, and the face ports at the same interfaces state them.
  - The build has no load-unsupported, load-unstated or load-on-brace warning.
- `designing-an-object/skills-answered`: **holds**. This section answers every item of the five skills.
- `designing-an-object/checks-pass`: **holds**. The build is ok, 28/28 checks pass, and diagnostics are `[]`.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See Design, "Departures".
- `designing-for-fdm/orientation`: **holds**. The docstring says the base prints floor down with the feet flat, and the lid outside face down with the lip up. The fan adds nothing under the floor. `aicad measure parts/fan_case.py "bbox(fan_case)"` gives min z = 0.
- `designing-for-fdm/layers`: **holds**. No part bends or flexes, and the build has no load-across-layers warning. The clamp load on the feet is a solid column down to the bed.
- `designing-for-fdm/bed-face`: **holds**. The floor and feet bottoms are flat at z = 0 and nothing reaches below; the bbox shows min z 0mm. The fan's lowest point is z = 3.5mm.
- `designing-for-fdm/overhangs`: **holds**. No `potential-overhang` warning and no `allow()`. The grille slots have pointed tops.
- `designing-for-fdm/round-tops`: **holds**.
  - The fan's screw holes are 3.7mm (`aicad measure ... "fan_case.case.fan_holes.wall.diameter"`), under the 5mm limit.
  - The grille is pointed slots instead of a round 34mm hole.
  - The USB opening keeps its 45deg roof.
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof; every opening is pointed or at most 3.7mm round.
- `designing-for-fdm/walls`: **holds**. `min_wall` passes ("thinnest wall is 2mm") and there is no thin-wall warning. The slot webs are 2mm and the holes' webs to the slots are at least 1.2mm (a check).
- `designing-for-fdm/hollow`: **not applicable**. The floor is a wall like the others (`Shell`).
- `designing-for-fdm/corners`: **holds**, unchanged. The feet's roots keep their 1mm fillets (`foot_root_l`, `foot_root_r`). The fan is not on a load path.
- `designing-for-fdm/flex`: **not applicable**. There is no flexing feature.
- `designing-for-fdm/bed-chamfer`: **holds**. The case's `bed_edge` Chamfer(0.4mm) and the lid's are unchanged.
- `designing-for-fdm/standard`: **not applicable**. The case follows no published standard. The fan's 40mm size and 32mm hole spacing are common, assumed practice and are named in the docstring.
- `fitting-parts/from-mating-part`: **holds**.
  - Case fan holes: `Holes(clearance(self.fan_bolt) ...)`, measured 3.7mm.
  - The fan's own 3.0mm frame holes are the bought-in part's size, assumed.
  - Feet: `clearance(M4)`, 4.8mm, unchanged.
  - Lid: `clearance`; USB opening: Plug.
- `fitting-parts/plug-envelope`: **holds**, unchanged. `self.usb = Cut(self.case, by=self.plug)`.
- `fitting-parts/reach`: **holds**. No opening-too-small warning.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **holds**, unchanged. Checks "about 2mm of wall round each insert" and "self-tapping bosses' wall at least the hole's diameter" pass. The fan screws thread into the fan's frame, not a boss.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit.
- `fitting-parts/sliding-fit`: **holds**.
  - Lid lip: `aicad measure ... "distance(fan_case.lid.lip_front, fan_case.case.inside_front)"` = 0.3mm, from the `gap()` check.
  - The fan is screwed, not a drop-in, but its clearances are checked: fan to lid 1mm, fan to board 25.5mm.
  - `no_interference(fan, case)`, `(fan, pcb)` and `(fan, lid)` all pass.
- `housing-electronics/board-part`: **holds**, unchanged. ControlBoard is process "none", material fr4, and `joint(self.case.board, self.pcb.mount, turn=0*deg)`.
- `housing-electronics/standoffs`: **holds**, unchanged. 8mm standoffs on the hole pattern with blind self-tap holes; `pcb.underside` is `load="up"`. No load-unstated warning.
- `housing-electronics/connectors-declared`: **holds**, unchanged. `pcb.usb` is a Datum.frame port with `hardware=USB_C`, jointed to `plug.tip`.
- `housing-electronics/connector-flush`: **holds**. `aicad measure ... "distance(fan_case.pcb.usb, fan_case.case.body.left)"` = 2.5mm, and the Plug counterbores to the mouth (`counterbore=USB_C.tip_length`). The check "counterbore reaches the socket's mouth" passes, with no opening-too-small warning.
- `housing-electronics/board-clearance`: **holds**. The check "board is 0.5mm or more from every inner wall" and `no_interference(pcb, case)` pass. The board's measured bbox is unchanged: (-57.5..22.5, -27.5..27.5).
- `housing-electronics/lid`: **holds**.
  - The lip's `gap` is 0.3mm, and the lid is screwed into inserts in 9mm bosses.
  - `no_interference(lid, pcb)` and `(lid, plug)` pass.
  - `no_interference(lid, fan)` passes, with 1mm from the fan's top to the lip's bottom.
- `housing-electronics/vents`: **holds**. The back-wall pointed slots (2mm on 2mm webs, over the board) are unchanged. The fan's own grille uses 3mm slots on 2mm webs, since it is a fan guard, not a vent.
- `housing-electronics/walls`: **holds**. Same evidence as designing-for-fdm/walls.
- `mounting-and-bracing/load-stated`: **holds**. Every carrying port states `load=` in its own axes (`case.clamp` down, `pcb.underside` up, `fan.back` up). No load-unsupported warning.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. There is no bracket, hook or arm.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no bracket.
- `mounting-and-bracing/arm-length`: **not applicable**. There is no shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**, though the fixings are met. The case is screwed to the bench by 4 M4 screws through the four feet, at 136 x 66mm. They are the user's, unchanged and measured identical. There is no arm, and no stud or anchor question on a workbench.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. There is no shelf.
- `mounting-and-bracing/hanging`: **not applicable**. It is not a wall-hung cabinet.
- `mounting-and-bracing/print-orientation`: **not applicable** as a bracket or hook. The case prints floor down and no load-across-layers warning fires.

## Measurements

- Case outside, 120 x 80 x 50mm (given): `aicad measure parts/fan_case.py "bbox(fan_case.case.body)" "bbox(fan_case.lid)"` gives the body at 120 x 80 x 47.5mm (z 0..47.5) and the lid's top at z = 50. The feet widen the whole assembly to 156mm (`bbox(fan_case)`: 156 x 80 x 50mm), as before.
- Mounting holes unmoved (given): before and after the change, `fan_case.case.mount_holes[i].wall.center` (i = 0..3) is (-68,-33), (-68,33), (68,-33), (68,33) at z = 2.7mm, with `.wall.diameter` 4.8mm. A diff of the old and new measure output is identical. The `foot_pattern` check also holds (136 x 66mm).
- Board unmoved (given): `fan_case.case.board_holes[i].wall.center` is (-53.5,-23.5), (-53.5,23.5), (18.5,-23.5), (18.5,23.5) at z = 7mm before and after, identical. `bbox(fan_case.pcb)` is min (-57.5,-27.5,10), max (22.5,27.5,29.6) before and after.
- 40mm fan: `aicad measure parts/fan_case.py "bbox(fan_case.fan)"` gives min (48,-20,3.5), max (58,20,43.5), size 10 x 40 x 40mm, centre (53,0,23.5). The fan is inside the +x wall, which is at x = 58.
- Fan clearances: `"distance(fan_case.fan, fan_case.lid)"` = 1mm. `"distance(fan_case.fan, fan_case.pcb)"` = 25.5mm. The floor gap is 1.5mm (fan z-min 3.5 against floor top 2).
- Fan screw holes: `"fan_case.case.fan_holes.wall.diameter"` = 3.7mm. `"bbox(fan_case.case.fan_holes)"` has y -17.85..17.85 and z 5.65..41.35, which is the 32mm square plus the hole size. `"fan_case.fan.holes.wall.diameter"` = 3mm, with the fan's own `bbox` extent 35mm, so the patterns match.
- Grille: `"bbox(fan_case.case.grille_0)"` = size 2 x 3 x 8.19mm at (59,-15,23.5) and `grille_3` is 33.9mm long, so the slots lie in the 34mm disc centred on the fan.
- Fan mass: `"mass(fan_case.fan)"` = 19.65g. The whole assembly is 232.1g.

## Friction

- Wanted: a fan to take from the catalog. Had to write: a `Fan` Part with hand-typed 40 / 10 / 32 / 3.0mm numbers and a custom `[materials.fan_body]` density in `project.toml`. `aicad catalog fan` says "no catalog item matches". Fix: a catalog fan (or `Fan(size)`) with standard hole spacings, and a hint on how to model a bought-in envelope's mass.
- Wanted: guidance for "the board gets hot". Had to write: the housing-electronics skill's "it gets warm" row says only "vents". Nothing covered fan size, hole spacing, which wall, airflow direction, a guard, or a fan's lead; I used general knowledge. Fix: a fan section in housing-electronics (resources/decisions.md and numbers.md) with the 25 / 30 / 40mm sizes, 20 / 24 / 32mm hole spacings and a grille convention.
- Wanted: a round fan opening in an upright wall. Had to write: a grille of pointed slots, because a 45deg teardrop on a 34mm opening stands about 24mm above its centre and hits the lid's lip. Fix: a decision rule in designing-for-fdm for large round openings in an upright wall of limited height, for example a grille or chamfered slots.
- Wanted: an area for the grille's open fraction. Had to write: plain-float mm arithmetic with `/ mm`. The error "no area quantities yet" even suggested the workaround. Fix: an area quantity, or a worked example of an open-area check.
- Wanted: `Holes(...).through(self.seat_plane)` in the option lid, because the notches split `plate.top` into 5 faces. Had to write: `through(self.lip_pocket.end)` with the port's `face=` omitted, since `lip_pocket.end` is also 5 faces (`bad-port`). Fix: let `through()` and `face=` take a Datum or a face picked by a point, or document the notch-split workaround (the existing skill text only says "seat it on a Datum.offset").
- Wanted: to measure one fan hole's centre, e.g. `fan_holes[0].wall.center`. Had to write: `.wall.diameter` and `bbox(...)` on the whole feature, because `Holes(at=[...])` is not indexable as `[0]` the way a `.at_each` pattern is (`mount_holes[0]` works, `fan_holes[0]` is `unknown-path`). Fix: make `Holes(at=)` instances indexable, or say so in the error.
- Wanted: to state how the case is oriented on the bench ("the back of my workbench"). Had to write: an assumption in the docstring that the floor lies flat against the bench and the +x end faces open air. Fix: the loads and mounting guidance could say what to do when a part's mounting orientation is unknown, for example "restate the load on a forwarding port or record the assumption".
- Wanted: mounting-and-bracing's items to say which apply to something merely bolted to a surface. Had to write: eight lines, seven of them "not applicable", because the skill is listed for a plain loaded hole-pattern port. Fix: list it only for hooks, brackets and wall-hung objects.
- Wanted: the project's `.gitignore` to hold exactly the two lines the brief says. Had to write: nothing. It came with a third line, `__pycache__/`, which I left because it is the user's file. Fix: reconcile the brief with the shipped start project.
- Wanted: a one-line turn for the fan's square pattern. Had to write: `turn=0*deg` after an `ambiguous-joint` error that named the fix. The message was good.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fan_mount-2/project/out/fan_case-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fan_mount-2/project/out/fan_case-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fan_mount-2/project/out/fan_case-from+x-y+z.png` (the grille end)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fan_mount-2/project/out/fan_case-iso-section-xz.png` (section through the fan, wall and grille at y = 0)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fan_mount-2/project/out/fan_case-iso-section-xz-16mm.png` (section through the fan's screw holes at y = 16)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fan_mount-2/project/out/fan_case-top-section-xy-23.5mm.png` (section at the fan's centre height)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fan_mount-2/project/out/fan_case-iso-section-yz.png` (section through the USB socket)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/fan_mount-2/project/out/compare/compare.png` and `compare.md` (wall vs lid option)

Files changed, all inside the session project: `parts/fan_case.py`, `project.toml` (the `fan_body` material), and the new `options/fan_case_lid.py`. I deleted my scratch files.