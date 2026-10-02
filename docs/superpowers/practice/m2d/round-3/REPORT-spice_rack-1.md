# Spice rack (spice_rack, attempt 1, round 3): furniture (process none), pine

## Result

- **Builds:** yes
- **Checks passing:** 45/45 (assembly checks: no_interference of every board against both sides and of the cleat strips, the sides' inside gap, a gap() from each end jar to the rail, the back and the board above, jar-to-jar gaps, the bevels' nesting, and check()s for the rail's height, the skirt, the span, the fixings); `uv run aicad test` passes (1 part)
- **Warnings:** none (no `unused-port` infos left either; ports that nothing used were removed or used in a gap())
- **Edit->build cycles:** 6 (1: `ambiguous-part`, read the message, added `__main_part__`; 2: `unknown-param` for a `bool` param on a Part, read the message, split `Top` and `Shelf` classes; 3: a gap() on a feature face refused, the message said to declare a port on the child, added `bevel` ports; the rest were additions of checks and ports that built first time)
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing
- **Matches the conventional design:** yes. A pine carcass: two 12mm sides with a skirt, two shelves in dados, a top in rebates, a rail on each shelf in a rebate on the sides' front edges, a 6mm plywood back in rebates, hung on a French cleat. The one departure is where the cabinet strip is screwed (below).

## Design

Pieces (every one a Part with its process and material; `project.toml` sets process none, material pine):

- `left`, `right`: pine, 12 x 70 x 291mm; the lower shelf's underside is 15mm above their feet (skirt); each takes the shelves in dados, the top and the back in rebates, the rails in rebates on the front edge.
- `shelf_low`, `shelf_high`: pine, 12mm, 308 x 64mm, each in a `wood.dado` in each side (4mm deep); the sides carry the jars.
- `top`: pine, 12mm, in a `wood.rebate` across each side's top end (carries nothing).
- `rail_low`, `rail_high`: pine, 28mm tall x 12mm, each in a `wood.rebate` on each side's front edge, glued on its shelf's top.
- `back`: plywood 6mm, in a `wood.rebate` on each side's back edge, glued and pinned to the shelves.
- `cabinet_strip`, `wall_strip`: pine French cleat, 12mm thick, 45mm tall, 300mm long; the bevels nest. The wall strip has three M4 clearance holes (`clearance(M4)`); the cabinet strip is glued to the back's rear face at the top.
- twelve `Jar`s: bought-in, material `full_jar` (1.05g/cm3 in `project.toml`, so a 45 x 90mm jar weighs 150g), stood on the shelves with `.on(shelf.top, offset=...)`.

Options considered (also in the docstring): (1) the carcass above with a cleat (chosen); (2) rails as dowels or a rod through the sides (fiddlier, no stronger); (3) butt-jointed open shelves hung by screws through the back (the shortcut). The cleat was chosen over a hanging rail or screws through the back, per `mounting-and-bracing`; plasterboard has no studs known, so the wall fixings are named cavity anchors.

Departures from a skill's convention:
- `mounting-and-bracing`'s bracket items (arm, brace, shelf fixing, print orientation) do not apply to a cleat-hung rack; marked not applicable below.
- The cabinet strip's flat face sits on the plywood back's rear face and is screwed through the back into the top board's back edge, with glue, not into every shelf. The skill says "not screws through a thin back alone": the screws grip the top board's edge as well, but a top board 12mm thick is a modest hold; stated in the docstring rather than hidden. A stronger design would tie the strip to two boards or use a thicker top.
- Pine 12mm throughout (the skill's numbers are for 18mm); the dado and rebate depths follow t/3 and t/2 of 12mm (4mm, 6mm).

## Check items

designing-an-object:
- `designing-an-object/intake`: **holds**. The docstring's Intake lists purpose, load, rail, wall, material, tools, looks and the sizes the jars decide, each marked given or assumed.
- `designing-an-object/options`: **holds**. Three options and the choice with its reason are in the docstring.
- `designing-an-object/pieces`: **holds**. One Part per board, strip and jar; `aicad inspect` shows process none and the material of each (pine, plywood, full_jar); `SpiceRack` is an Assembly with no body.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows: `shelf_low.top` and `shelf_high.top` load -z (down); `back.rear` load +z (up); `cabinet_strip.flat` load -z (down); `wall_strip.wall` load +z (up); each jar's `foot` load up. The top board has no loaded port (carries nothing). The build has no `load-unsupported` warning.
- `designing-an-object/skills-answered`: **holds**. Every item of the three skills is answered here.
- `designing-an-object/checks-pass`: **holds**. `uv run aicad build parts/spice_rack.py --root docs/superpowers/practice/m2d/round-3/spice_rack-1`: "ok - 45 checks passed", no warnings.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Design section and docstring state the departures.

making-joints:
- `making-joints/corner-joint`: **holds**. Carcass corners are all named kit joints: top in rebates (`top_l`, `top_r`), rails in rebates (`rail_*_l/r`), shelves in dados; no `wood.butt` anywhere (grep of the file).
- `making-joints/plywood-corner`: **not applicable**. The only plywood is the 6mm back, which sits in rebates (`back_l`, `back_r`); no plywood corner.
- `making-joints/bottom-groove`: **not applicable**. A carcass with no box bottom: the lowest board is a loaded fixed shelf in dados (see shelf-housed).
- `making-joints/shelf-housed`: **holds**. `shelf_low` and `shelf_high` each in `wood.dado` in each side (`dado_low_l/r`, `dado_high_l/r`); the lowest one carries the jars and has a 15mm skirt below it (`check "a fixed bottom shelf has the sides 10 to 20mm past it"`; `foot` = 15mm), not an end rebate. `aicad measure ... "bbox(spice_rack.left.cut_by[dado_low_l_meeting])"` = 4 x 64 x 12mm at z 15 to 27.
- `making-joints/back-rebated`: **holds**. `wood.rebate(side, back)` on both sides: `bbox(spice_rack.left.cut_by[back_l_meeting])` = 6 x 6 x 291mm at the back edge.
- `making-joints/depth-limit`: **holds**. No bad-joinery diagnostic; dado 4mm in 12mm (a third), rebates 6mm (a half).
- `making-joints/sliding-lid`: **not applicable**. No lid.
- `making-joints/hinged-lid`: **not applicable**. No lid.
- `making-joints/front-rail`: **holds**. Rail 28mm: `check "a front rail is a quarter to a third of the jar's height (typical, 22.5 to 30mm)"` (JAR_H/4 <= rail <= JAR_H/3). Jar lift: a `gap(jar.crown, board.underside, at_least=self.rail)` per shelf (end jars of each) measures the headroom, 30mm >= 28mm: `aicad measure ... "distance(spice_rack.jar_low_0.crown, spice_rack.shelf_high.underside)"` = 30mm. The rail is flush with the sides' front edge, so a rebate (`wood.rebate(side, rail)`).

mounting-and-bracing:
- `mounting-and-bracing/load-stated`: **holds**. Ports with loads as listed under loads above; each on a face that bears (jars on the shelf tops; the strips on each other through the back; the wall face at the outside). No `load-unsupported`, no `load-on-brace`.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. No bracket or hook arm; the jars stand on the shelves, whose tops are the loaded ports with nothing standing on them but jars (no port-obstructed).
- `mounting-and-bracing/brace-below`: **not applicable**. No bracket; the sides carry the shelves in dados.
- `mounting-and-bracing/arm-length`: **not applicable**. No bracket arm; the shelf depth is the jar's (64mm for a 45mm jar behind a 12mm rail).
- `mounting-and-bracing/wall-fixing`: **holds**. Three M4 clearance holes in the wall strip (`WALL_FIXINGS`, `check "two or more fixings in the wall strip (typical)"`); the screws sit 11mm below the strip's wall-side top (`check "the top wall fixing is within 15mm of the wall strip's top, the wall face (typical)"`). Plasterboard, so 3 rated cavity anchors are named in the docstring's bill of materials (into a stud instead if one is found).
- `mounting-and-bracing/shelf-fixing`: **not applicable**. No shelf sits on a bracket; the shelves are housed in dados.
- `mounting-and-bracing/hanging`: **holds**. Hung on a French cleat: the wall strip is low at the wall and high at the front, its bevel rising 12mm (its thickness) over its 12mm; `bbox(spice_rack.wall_strip)` = y 35 to 47, z 213 to 258; the cabinet strip is its profile turned over (`bbox(spice_rack.cabinet_strip)` z 246 to 291). The wall face is `load="up"` and the cabinet strip's flat face `load="down"`; the bevels have ports with no load, used only by `gap(cabinet_strip.bevel, wall_strip.bevel, at_most=0.5mm)`, which passes (they nest), so no `load-on-brace`. Render: `out/section/spice_rack-right.png`.
- `mounting-and-bracing/print-orientation`: **not applicable**. Nothing is printed: wood, process none.

## Measurements

- Twelve jars, two shelves of six, a jar 45mm across and 90mm tall: `aicad measure parts/spice_rack.py "bbox(spice_rack.jar_low_0)"` = size 45 x 45 x 90mm; `"bbox(spice_rack.jar_high_5)"` = size 45 x 45 x 90mm, z 159 to 249. Six per shelf at a 50mm pitch: `"distance(spice_rack.left.inside, spice_rack.right.inside)"` = 300mm (six jars of 45mm with 5mm each between: `"distance(spice_rack.jar_low_0.side, spice_rack.jar_low_1.side)"` = 5mm).
- About 150g each: `"mass(spice_rack.jar_low_0)"` = 150.296g.
- A rail along the front: `"bbox(spice_rack.rail_low)"` = 312 x 12 x 28mm at z 27 to 55; `"distance(spice_rack.jar_low_0.side, spice_rack.rail_low.inner)"` = 3.5mm.
- Jar lift: `"distance(spice_rack.jar_low_0.crown, spice_rack.shelf_high.underside)"` = 30mm (>= rail 28mm).
- Shelf to shelf: `"distance(spice_rack.shelf_low.top, spice_rack.shelf_high.underside)"` = 120mm.
- Overall: `"bbox(spice_rack)"` = 324 x 82 x 291mm (82mm = the 70mm carcass plus the 12mm cleat behind it). `"mass(spice_rack)"` = 3032.88g with the twelve jars.

## Friction

- Wanted: a `bool` or `int` parameter on a Part (`carries=True`). Had to write: two classes (`Top`, `Shelf(Top)`). Fix: the docs list `Length` params only; say which param types a Part accepts (the error, `unknown-param ... (parameters: depth, width)`, does not say why `carries` was refused).
- Wanted: `gap()` between two faces of a child by path (`self.cabinet_strip.profile.side["bevel"]`). Had to write: a port on each bevel. Fix: the refusal said to declare a port, which was clear; the French cleat item says "no port on a bevel", which reads as contradicting it, so say that a load-less bevel port to measure a gap is fine.
- Wanted: the iso render to show the front of the rack. Had to write: nothing; the iso view looks at the wall side (the cleat and the back), so the jars are only visible in `front` and in a section. Fix: say in `aicad render --help` which way the iso looks, or add a `front_iso` view.
- Wanted: to apply the cleat's bill of materials to the model (screws, anchors). Had to write: three `Holes` in the wall strip plus names in the docstring. Fix: none needed; an `unused-port` for a hole-pattern with `hardware=` would have been cleaner than a bare `Holes`, but the skill says such a port needs a joint, and a wall is not a part.
- Wanted: to know where `--section` keeps the material (a `left` view shows the exterior, `right` or `--flip` shows the cut). Had to write: three renders to find a view that shows the cut face. Fix: say in `aicad render --help` that a section is seen from the side the plane's normal points to.
- Wanted: the skill's "headroom" to be one measured number. Had to write: `gap(jar.crown, shelf.underside, at_least=rail)` with a `crown` port on the jar. Fix: none; it worked, worth showing in the making-joints example.

## Renders

- `docs/superpowers/practice/m2d/round-3/spice_rack-1/out/spice_rack-iso.png`
- `docs/superpowers/practice/m2d/round-3/spice_rack-1/out/spice_rack-front.png`
- `docs/superpowers/practice/m2d/round-3/spice_rack-1/out/spice_rack-back.png`
- `docs/superpowers/practice/m2d/round-3/spice_rack-1/out/spice_rack-left.png`
- `docs/superpowers/practice/m2d/round-3/spice_rack-1/out/section/spice_rack-right.png` (section yz:0, through the shelves, rails, jars and the cleat)
- `docs/superpowers/practice/m2d/round-3/spice_rack-1/out/section/spice_rack-front.png` (section xz:0)
- `docs/superpowers/practice/m2d/round-3/spice_rack-1/out/section/spice_rack-top.png` (section xy:60, through a shelf's jars)
