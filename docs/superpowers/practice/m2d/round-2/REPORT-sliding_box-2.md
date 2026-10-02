# Pencil box with a sliding lid (sliding_box, attempt 2, round 2): woodworking (process none), 9mm and 4mm birch plywood

Model: sonnet.

## Result

- **Builds:** yes
- **Checks passing:** 25/25 (no_interference for all 15 pairs of the six boards; 7 `gap()` checks: each lid face to the inside face of each of the three grooved walls (six), 0.15mm each, and the lid's underside to the lowered wall's top, 0.15mm; and three `check()`s: the bottom's groove is 4mm or more above the walls' bottom edge, no joint deeper than the kit allows, the finger notch no deeper than half the lid)
- **Warnings:** none (the first build had four `unused-port` infos on ports I declared on every wall; fixed by declaring `inside` only on the grooved walls and `rim` only on the lowered one)
- **Edit->build cycles:** 3 builds. The first failed with `unit-mismatch` (a leftover `(...) * 0 * mm` expression in the lid's placement, multiplying two lengths; the message said what was wrong). The second built clean with 25 checks and four `unused-port` infos. The third (ports split between `GroovedWall` and `LowWall`, plus `load=` ports) was clean.
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing (the last only because I declared `load=` ports on the bottom and the walls' feet)
- **Matches the conventional design:** yes. Rebated corners (plywood), a bottom floating in a groove in all four walls, a lid in grooves in exactly three walls with the fourth wall lowered below the grooves' bottom, a finger notch. Not modelled (no kit call, said in the docstring): the pins or glue on the corners, the grain direction.

## Design

Pieces (each a `Part`, birch plywood, `process = "none"`, declared in `project.toml` as `[materials.birch]`, 0.67g/cm3 typical, since birch is not built in):
- `front`, `back`: 150 x 70 x 9mm, the long walls, `GroovedWall`; they run the full outside length, take the end walls in rebates, and are grooved for the bottom and the lid;
- `left`: 91 x 70 x 9mm end wall, `GroovedWall`, in rebates in front and back, grooved for the bottom and the lid;
- `right`: 91 x 60.85 x 9mm end wall, `LowWall`, in rebates in front and back, grooved for the bottom only, its top at the lid grooves' bottom (60.85mm) so the lid slides over it;
- `bottom`: 138 x 88 x 4mm, floating in a groove in all four walls, 5mm up from the walls' bottom edge;
- `lid`: 144 x 88 x 4mm, in a groove in front, back and left; grain along x; a slot-shaped finger notch 2mm deep near the open end.

Options considered: (1) a hinged lid (not what was asked); (2) a lid sliding across the 100mm width (short and wide, pencils 150mm long); (3) a lid sliding along the length, the open end showing the pencils' whole length. Chosen: 3. For corners: finger joints in plywood tear the veneer, so `wood.rebate`; a table saw and a router table make every cut (rebates, 3mm grooves).

Departures from a skill's convention: the bottom's groove is 5mm up, not about 6mm (still over the 4mm minimum). The lid recess is 5mm below the walls' top (a lip of 4.85mm of wall above the groove holds the lid down). No dado or hinge is used. No other departures.

## Check items

designing-an-object:
- `designing-an-object/intake`: **holds**. The docstring of `parts/sliding_box.py` lists purpose, what it holds, size, material, tools, plain or fancy and fixings, each marked given or assumed.
- `designing-an-object/options`: **holds**. Three options and the chosen one with its reason are in the docstring.
- `designing-an-object/pieces`: **holds**. Six `Part`s (one per board), each with material birch and process none from `project.toml`; `SlidingBox` is an `Assembly` placing them with `.at()`; `aicad inspect` shows each part's process and material.
- `designing-an-object/loads`: **holds**. `Wall.foot` (the walls' bottom edges, `load="up"`: the desk holds the box up) and `Bottom.floor` (`load="down"`: the pencils lie on it) state loads; `aicad inspect parts/sliding_box.py --root ...` shows `port sliding_box.front.foot -> ...  load +z (up)`. The other ports (`inside`, `rim`, `upper`, `underside`) carry nothing: they are measuring faces for `gap()`.
- `designing-an-object/skills-answered`: **holds**. This section answers every item of all three listed skills.
- `designing-an-object/checks-pass`: **holds**. `uv run aicad build parts/sliding_box.py --root <P>` gives "ok - 25 checks passed", no warnings or infos; `uv run aicad test <P>` gives "ok - 1 part passed".
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The Design section above and the docstring's "Departures" say where the design differs from a convention and why.

making-joints:
- `making-joints/corner-joint`: **holds**. Four `wood.rebate` calls (`rfl`, `rfr`, `rbl`, `rbr`, lines 139-142), no butt; the section `out/section-xy_35/sliding_box-top.png` shows each end wall in a step in the long walls.
- `making-joints/plywood-corner`: **holds**. The corners are rebates, with the reason "a finger jig tears the veneer" in each kit call.
- `making-joints/bottom-groove`: **holds**. `wood.groove(front|back|left|right, bottom, clearance=0.15mm)` on each of the four walls (`gbf`, `gbb`, `gbl`, `gbr`), reason "floats in its groove, unglued"; `out/section-yz_0/sliding_box-right.png` and `out/section-xz_0/sliding_box-front.png` show it in its grooves.
- `making-joints/shelf-housed`: **not applicable**. The box has no shelf.
- `making-joints/back-rebated`: **not applicable**. It is a box, not a carcass: there is no back panel (the "back" wall is a corner-rebated wall of the box).
- `making-joints/depth-limit`: **holds**. The build has no `bad-joinery` error; the grooves are `wood.groove_depth(9mm)` = 3mm (limit half = 4.5mm) and the rebates `wood.rebate_depth(9mm)` = 4.5mm (limit two thirds = 6mm); the `check()` "a groove or rebate is no deeper than the kit allows" computes this and passes.
- `making-joints/sliding-lid`: **holds**. `wood.groove(front|back|left, lid, clearance=0.15mm)` (`glf`, `glb`, `gll`: exactly three walls); the fourth wall (`right`, a `LowWall`) is 60.85mm tall, the grooves' bottom being at 60.85mm: `gap(lid.underside, right.rim, 0.1..0.25mm)` passes, measured 0.15mm. The tongue is 0.3mm thinner than its groove (4mm lid in a 4.3mm groove, clearance 0.15mm per face), measured by `gap()` from each lid face (`upper`, `underside`) to each of the three grooved walls' `inside` face, 0.1 to 0.25mm: six `gap()` checks in `checks()`, all pass; `aicad measure parts/sliding_box.py "distance(sliding_box.lid.upper, sliding_box.front.inside)"` = 0.15mm, and the same for the other faces and walls (see Measurements). The section `out/section-yz_0/sliding_box-right.png` shows the lid and the bottom in their grooves in front and back.
- `making-joints/hinged-lid`: **not applicable**. The lid slides; it has no hinges.

mounting-and-bracing:
- `mounting-and-bracing/load-stated`: **holds**. The two ports that carry or are carried (`foot` on each wall, `floor` on the bottom) state `load=` ("up" and "down", in the box's own axes, modelled upright).
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. There is no bracket, hook or shelf. (No `port-obstructed` or `load-on-brace` fires on `foot` or `floor`.)
- `mounting-and-bracing/brace-below`: **not applicable**. No bracket or brace.
- `mounting-and-bracing/arm-length`: **not applicable**. No shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. The box stands on a desk; nothing is wall-mounted.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. No shelf bracket.
- `mounting-and-bracing/hanging`: **not applicable**. Not a wall-hung cabinet or rack.
- `mounting-and-bracing/print-orientation`: **not applicable**. Nothing is printed: plywood boards, process none.

## Measurements

All with `uv run aicad measure parts/sliding_box.py "<expr>" --root docs/superpowers/practice/m2d/round-2/sliding_box-2`:
- 150 x 100 x 70mm outside (given): `bbox(sliding_box)` = size (150mm, 100mm, 70mm), min (-75, -50, 0), max (75, 50, 70).
- 9mm walls (given): `bbox(sliding_box.right)` = size (9mm, 91mm, 60.85mm): thickness 9mm along x. The 4mm panels: `bbox(sliding_box.lid)` = size (144mm, 88mm, 4mm).
- Lid tongue's clearance to each groove: `distance(sliding_box.lid.upper, sliding_box.front.inside)` = 0.15mm; `distance(sliding_box.lid.underside, sliding_box.front.inside)` = 0.15mm; `distance(sliding_box.lid.upper, sliding_box.back.inside)` = 0.15mm; `distance(sliding_box.lid.upper, sliding_box.left.inside)` = 0.15mm; `distance(sliding_box.lid.underside, sliding_box.left.inside)` = 0.15mm.
- Lowered wall: `distance(sliding_box.lid.underside, sliding_box.right.rim)` = 0.15mm.
- `mass(sliding_box)` = 250.346g (birch ply at 0.67g/cm3).

## Friction

- Wanted: to know which face `gap(face, wall.inside)` measures to when the wall is grooved (the inside face is split by the groove). Had to write: the skill's example, then confirm by `aicad measure ... distance(...)`, which gave the nearest distance (0.15mm, across the groove's edge). Fix: one line in `making-joints` saying the gap is the nearest distance to the inside face's remaining edge, so it equals the groove's clearance.
- Wanted: a render of a section to land under its own name. Had to write: `--out out/section-xz_0` for each section, since a section render overwrites `sliding_box-iso.png`. Fix: put the plane in the file name (`sliding_box-iso-xz_0.png`), or say it in `render --help`.
- Wanted: the front view of `--section xz:0` to show the cut face. Had to write: `--flip` (found only by trying, since `--help` gives it one clause). Fix: say in `render --help` which side a section keeps and what `--flip` does.
- Wanted: a material "birch plywood". Had to write: `[materials.birch]` in `project.toml` with 0.67g/cm3 from my own knowledge, since `plywood` is built in but the skill list matches `birch`. Fix: name in `making-joints` whether to use the built-in `plywood` or define `birch` for birch ply; either lists the skill, but nothing says which.
- Wanted: a ready way to say "this lid's recess is 5mm below the walls' top" or the lid's expected position as a param tied to the groove. Had to write: arithmetic (`groove_floor = h - lid_top_below - PANEL - CLEAR`) by hand. Fix: none needed, but a `wood.sliding_lid` helper would remove it.
- Declaring `load=` ports (for the loads item) added the `mounting-and-bracing` skill to the build, with eight items that do not apply to a box. Fix: the `loads` item of `designing-an-object` could say that a box standing on a desk may leave `load=` off, or that the listing follows from it.

## Renders

- `docs/superpowers/practice/m2d/round-2/sliding_box-2/out/sliding_box-iso.png`
- `docs/superpowers/practice/m2d/round-2/sliding_box-2/out/sliding_box-front.png`
- `docs/superpowers/practice/m2d/round-2/sliding_box-2/out/sliding_box-top.png`
- `docs/superpowers/practice/m2d/round-2/sliding_box-2/out/section-xz_0/sliding_box-front.png` (flipped: the lid in the left groove, over the lowered right wall, the bottom in its grooves, the finger notch)
- `docs/superpowers/practice/m2d/round-2/sliding_box-2/out/section-yz_0/sliding_box-right.png` (the lid and the bottom in the front and back grooves)
- `docs/superpowers/practice/m2d/round-2/sliding_box-2/out/section-xy_35/sliding_box-top.png` (the rebated corners)
