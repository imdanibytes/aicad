# Pencil box with a sliding lid (sliding_box, attempt 1, round 2): none (woodwork, `process = "none"`), birch plywood

Model: sonnet (practice agent).

## Result

- **Builds:** yes
- **Checks passing:** 24/24 (15 `no_interference` pairs; 6 `gap()` checks of the lid's faces to the three grooved walls; 1 `gap()` of the lid's underside to the lowered wall's top; the bottom groove's height; the finger notch's depth)
- **Warnings:** none. The build has no warning and no `deprecated` diagnostic. `uv run aicad test` passes (1 part passed).
- **Edit->build cycles:** 3. (1) First build ok, 17 checks. Added the skill's `gap()` checks and a `grooved: bool` param to `Wall`: `unknown-param` error, params must be units (the error lists the allowed ones; found from the message). (2) Replaced the bool by a `LoweredWall` subclass: ok, but three `unused-port` info lines for a `top` port on every wall. (3) Moved the `top` port to the lowered wall only: clean.
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing
- **Matches the conventional design:** yes. Rebated corners in plywood, bottom floating in grooves in all four walls, lid in grooves in three walls with the fourth wall lowered, tongue 0.3mm thinner than its groove, finger notch half the lid's thickness deep.

## Design

Pieces, one Part each, all birch plywood (defined in `project.toml` as `birch_plywood`, 0.68g/cm3, typical; `process = "none"`):

- `front`, `back`: 150 x 9 x 70mm long walls; they take the rebates and the grooves (bottom and lid).
- `left`: 91 x 9 x 70mm end wall, its ends in the long walls' rebates, grooved for the bottom and the lid.
- `right`: 91 x 9 x 62.7mm lowered end wall (`LoweredWall`), its top at the lid grooves' bottom so the lid slides out over it; grooved for the bottom only.
- `bottom`: 138 x 88 x 4mm, floats unglued in grooves in all four walls, its lower edge 5mm above the walls' bottom edge.
- `lid`: 144 x 88 x 4mm, floats unglued in grooves in front, back and left, with a 16 x 6mm slot finger notch 2mm deep near its pulled end.

Joints: four `wood.rebate` (4.5mm, half a wall), four `wood.groove` for the bottom, three for the lid (clearance 0.15mm a face, 3mm deep, a third of the wall). The groove for the lid has a 3mm lip of wall above it.

Options: finger-jointed corners (tears plywood's face veneer, rejected); mitres with splines (needs a jig, shows the core if off, rejected); rebates (chosen, the plywood convention, cut on the user's table saw and router table). For the lid: a hinged lid (hinges and a stay, not asked for) against a lid in grooves (asked for, chosen). The lid slides along the box's 150mm length, out of the right end.

Departures from a skill's convention: none that matter. The `mounting-and-bracing` skill is listed only because the build has loaded ports; it is about brackets and hooks (see the not-applicable items).

## Check items

- `designing-an-object/intake`: **holds**. The docstring of `parts/sliding_box.py` lists purpose, what it carries, size, material, tools, looks, finish, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists finger joints, splined mitres and rebates (chosen, with why), and hinged against sliding lids.
- `designing-an-object/pieces`: **holds**. Six Parts (front, back, left, right, bottom, lid), each `material = "birch_plywood"` and the project's `process = "none"`; `SlidingBox` is an Assembly that places them with `.at()`.
- `designing-an-object/loads`: **holds**. `uv run aicad inspect parts/sliding_box.py --root P` shows `front.foot`, `back.foot`, `left.foot`, `right.foot` at `load +z (up)` (the desk carries the walls) and `bottom.seat` at `load -z (down)` (the pencils lie on it).
- `designing-an-object/skills-answered`: **holds**. Every item of the three skills is answered here.
- `designing-an-object/checks-pass`: **holds**. `uv run aicad build parts/sliding_box.py --root P` gives `ok — 24 checks passed`, no warnings; `uv run aicad test P`: `ok — 1 part passed`.
- `designing-an-object/measured`: **holds**. See Measurements: the box is 150 x 100 x 70mm exactly.
- `designing-an-object/explained`: **holds**. The Design section and the docstring's departures line.
- `making-joints/corner-joint`: **holds**. Four `wood.rebate` calls (`rfl`, `rfr`, `rbl`, `rbr`), no butt; lines `self.rfl = wood.rebate(...)` and the next three.
- `making-joints/plywood-corner`: **holds**. Every corner is a `wood.rebate`, `reason="a plywood corner"`; the section `out/section-xy35/sliding_box-top.png` shows the four steps.
- `making-joints/bottom-groove`: **holds**. `wood.groove` on `front`, `back`, `left` and `right` (`gf`, `gb`, `gl`, `gr`), `reason` says unglued. `out/section-yz0/sliding_box-right.png` and `out/section-xz0/sliding_box-back.png` show the bottom in its grooves.
- `making-joints/shelf-housed`: **not applicable**. A box with no shelf.
- `making-joints/back-rebated`: **not applicable**. A box, not a carcass; it has no back panel (the back is a wall, cornered by rebates).
- `making-joints/depth-limit`: **holds**. The build has no `bad-joinery` error; the grooves are 3mm in 9mm walls (limit 4.5mm), the rebates 4.5mm (limit 6mm).
- `making-joints/sliding-lid`: **holds**. Grooves in exactly `front`, `back`, `left` (`lf`, `lb`, `ll`); `right` is 62.7mm tall, the grooves' bottom edge. `gap()` checks in `checks()`: `gap(face, wall.inside, at_least=0.1mm, at_most=0.25mm)` for the lid's top and underside against each of the three walls, and `gap(self.lid.underside, self.right.top, ...)` for the lowered wall. Measured: `aicad measure parts/sliding_box.py "distance(sliding_box.lid.top, sliding_box.front.inside)" --root P` = 0.15mm; likewise `lid.underside` and `back.inside`, `left.inside` all 0.15mm; `distance(sliding_box.lid.underside, sliding_box.right.board.top)` = 0.15mm. The tongue is therefore 0.3mm thinner than its groove (0.2 to 0.5mm).
- `making-joints/hinged-lid`: **not applicable**. The lid slides; there is no hinge.
- `mounting-and-bracing/load-stated`: **holds**. The ports where the box is carried and where it carries (the walls' feet, the bottom's seat) state `load=`; see `designing-an-object/loads`.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. The box has no arm; `bottom.seat` is the flat face the pencils lie on and nothing stands on it (the build has no `port-obstructed` or `load-on-brace`).
- `mounting-and-bracing/brace-below`: **not applicable**. A box, not a bracket.
- `mounting-and-bracing/arm-length`: **not applicable**. A box, not a shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. The box stands on a desk; it is not wall-mounted.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. No shelf bracket.
- `mounting-and-bracing/hanging`: **not applicable**. Not wall-hung.
- `mounting-and-bracing/print-orientation`: **not applicable**. Not printed: plywood with `process = "none"`.

## Measurements

- Outside size, 150 x 100 x 70mm: `uv run aicad measure parts/sliding_box.py "bbox(sliding_box)" --root P` = size (150mm, 100mm, 70mm).
- 9mm walls, 4mm lid and bottom: `bbox(sliding_box.lid)` = size (144mm, 88mm, 4mm); `bbox(sliding_box.bottom)` = size (138mm, 88mm, 4mm); `bbox(sliding_box.right)` = size (9mm, 91mm, 62.7mm).
- Lid grooves: lid z from 62.85 to 66.85mm; lowered wall top 62.7mm; lid tongue clearance 0.15mm a face (see `making-joints/sliding-lid`).
- Mass: `mass(sliding_box)` = 255.0g.

## Friction

- Wanted: a `bool` param on `Wall` to leave off one port. Had to write: a `LoweredWall` subclass. Fix: the part docs or `aicad help features` could say params are unit-typed only (the `unknown-param` message hides that the cause is the type; it says only "unknown parameter(s) ['grooved']").
- Wanted: to write one plain `Wall` with all its ports and use them where needed. Had to write: separate ports per wall so that no `unused-port` info appears. Fix: the skill could say whether `info` lines count as warnings for "every warning is fixed" (I treated them as to be fixed).
- Wanted: a render of a section to land beside the plain renders. Had to write: `--out` into one directory per section, because `--section` overwrites `sliding_box-<view>.png`. Fix: `aicad render --help` could say the section changes no file name, and `--out` is the way to keep both.
- Wanted: to see the `xz` section from the cut side. Had to write: `--views back`, since `--views front` shows the box's outer face. Fix: the render help could say which view looks at which side of a section.
- Wanted: to name my board "birch plywood" so the build lists `making-joints` for the "birch" material. Had to write: `birch_plywood` in `[materials]`; the skill was listed anyway (from the kit and process none). Fix: the `making-joints` listing line names `plywood`/`birch` but not whether a custom material name such as `birch_plywood` matches.
- The skills' note that `gap(self.lid.top, self.left.inside)` is a measure of the groove's clearance was not obvious: `inside` is a wall's inner face, yet the distance came out 0.15mm to the groove's roof. It worked as the skill says; a line saying the cut face is what is measured would have helped.

## Renders

- `docs/superpowers/practice/m2d/round-2/sliding_box-1/out/sliding_box-iso.png`
- `docs/superpowers/practice/m2d/round-2/sliding_box-1/out/sliding_box-front.png`
- `docs/superpowers/practice/m2d/round-2/sliding_box-1/out/section-yz0/sliding_box-right.png` (the bottom and the lid in the front and back grooves)
- `docs/superpowers/practice/m2d/round-2/sliding_box-1/out/section-yz0/sliding_box-iso.png`
- `docs/superpowers/practice/m2d/round-2/sliding_box-1/out/section-xz0/sliding_box-back.png` (the lid over the lowered wall, in the left groove, and the bottom in all four walls)
- `docs/superpowers/practice/m2d/round-2/sliding_box-1/out/section-xy35/sliding_box-top.png` (the four rebated corners)
- `docs/superpowers/practice/m2d/round-2/sliding_box-1/out/section-xy65/sliding_box-top.png` (the lid in its grooves, the finger notch)
