# Pencil box with a sliding lid (sliding_box, attempt 2, round 1): none (hand-made), birch plywood

## Result

- **Builds:** yes
- **Checks passing:** 21/21 (15 `no_interference` pairs of the six boards; the lid tongue 0.2 to 0.5mm thinner than its groove; the front wall's top at or below the lid grooves' bottom; the lid passes over the front; the bottom's groove 4mm or more above the bottom edge; the finger notch no deeper than half the lid; 3mm or more of wall above the lid's groove). `uv run aicad test` passes (1 part).
- **Warnings:** none
- **Edit->build cycles:** 3 (1: a probe of `wood.rebate(left, front)` with a 150mm front was `bad-joinery`, "overlap by wood.rebate_depth(9mm) = 4.5mm", so the front and back walls are 141mm; 2: `Lid().depth` made a throwaway Lid in `build()`, `bad-feature-args`, so a module constant; 3: clean)
- **Skills the final build lists:** designing-an-object, making-joints
- **Matches the conventional design:** yes. Rebated plywood corners, a 4mm bottom floating in a groove in all four walls, a 4mm lid in grooves in three walls with the front wall lowered, and a finger notch. Not modelled: glue, pins, the grain (plywood).

## Design

Pieces (project `material = "birch_ply"`, 0.68g/cm3 defined in `project.toml` since only `plywood` is built in; `process = "none"`):
- `left`, `right`: 9mm, 100 x 70mm, full depth and height; rebated 4.5mm on both ends for the front and back walls (glued, pinned).
- `front`: 9mm, 141 x 62mm, lowered below the lid's groove, rebated into the sides.
- `back`: 9mm, 141 x 70mm, in the sides' rebates; grooved for the lid and the bottom.
- `bottom`: 4mm, 138 x 88mm, in a 3mm groove in all four walls, 6mm up, unglued (0.15mm clearance per face).
- `lid`: 4mm, 138 x 94mm, in a 3mm groove in the left, right and back walls (groove 4.3mm, tongue 0.3mm thinner), z 62.5 to 66.5mm, front edge flush with the front's outside, with a 24 x 8mm slot finger notch 1.5mm deep.

Options: finger-jointed corners (a jig tears plywood veneer), a hinged lid (no hardware given), or rebates, a grooved bottom and a three-groove sliding lid. Chosen the last, from `making-joints`. Departures: the groove is 3mm (a third of 9mm, `wood.groove_depth`), and the back wall's end grain is covered by the sides (the rebate is cut in the sides, the walls between them being 141mm).

## Check items

- `designing-an-object/intake`: **holds**. The docstring of `parts/sliding_box.py`, each line marked given or assumed.
- `designing-an-object/options`: **holds**. Three options and the choice in the docstring.
- `designing-an-object/pieces`: **holds**. One `Wall`/`Bottom`/`Lid` Part per board (six), each with the project's `birch_ply` and process `none` (`aicad inspect`); `SlidingBox` is an Assembly.
- `designing-an-object/loads`: **not applicable**. No port: nothing is carried or carried by a fixing; the box stands on a desk.
- `designing-an-object/skills-answered`: **holds**. This section.
- `designing-an-object/checks-pass`: **holds**. `aicad build`: "ok — 21 checks passed", no warnings; `aicad test` passes.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Design section.
- `making-joints/corner-joint`: **holds**. Four `wood.rebate(side, end)` corners (`corner_fl`, `corner_fr`, `corner_bl`, `corner_br`), no butt.
- `making-joints/plywood-corner`: **holds**. All four corners are rebates (line `wood.rebate(side, end, reason=RABBET)`).
- `making-joints/bottom-groove`: **holds**. `wood.groove` on front, back, left and right (`floor_front`... `floor_right`), unglued (reason `FLOATS`); render `out/sec_iso/sliding_box-iso.png` and `out/sec_yz_iso/sliding_box-iso.png` show it in the left/right and front/back walls; `measure sliding_box.floor_left_meeting.volume` = 1056mm3.
- `making-joints/shelf-housed`: **not applicable**. No shelf.
- `making-joints/back-rebated`: **not applicable**. A box, not a carcass; there is no back panel (the back wall is a wall, rebated into the sides).
- `making-joints/depth-limit`: **holds**. The build has no `bad-joinery` error; rebate 4.5mm (half of 9mm), grooves 3mm (a third).
- `making-joints/sliding-lid`: **holds**. Grooves in exactly `back`, `left`, `right` (`slide_back`, `slide_left`, `slide_right`); the front's top is 62mm and the groove's bottom 62.35mm (`bbox(sliding_box.slide_left_left)` min z 62.35mm; `distance(front.board.end, lid.board.start)` = 0.5mm); the tongue is 0.3mm thinner than the 4.3mm groove (4.3 - 4mm; bbox z size of the lid 4mm vs the groove 4.3mm), by the check named "the lid's tongue is 0.2 to 0.5mm thinner than its groove (typical)" and "the front wall's top is at or below the lid grooves' bottom".

## Measurements

- Outside size 150 x 100 x 70mm: `uv run aicad measure parts/sliding_box.py "bbox(sliding_box)" --root P` gives size (150mm, 100mm, 70mm).
- Lid, 4mm: `bbox(sliding_box.lid)` gives min (-69, -50, 62.5), max (69, 44, 66.5), size (138, 94, 4)mm.
- Front wall: `bbox(sliding_box.front)` gives 141 x 9 x 62mm.
- Bottom: `bbox(sliding_box.bottom)` gives 138 x 88 x 4mm, z 6 to 10mm.
- Lid groove in the left wall: `bbox(sliding_box.slide_left_left)` gives 3.15mm deep (3mm plus the 0.15mm clearance), 4.3mm wide.
- Mass: `mass(sliding_box)` = 253.44g.

## Friction

- Wanted: to read which of the two boards is rebated and by how much before writing it. Had to write: a probe, and read the refusal. Fix: `making-joints` or `aicad help features` could say that `wood.rebate(a, b)` cuts the step in a, wants b to overlap a's thickness by half, so a plywood box's end walls run full and the other two are shorter by two rebate depths.
- Wanted: a 4mm "birch plywood" and a birch material. Had to write: a `[materials.birch_ply]` entry in `project.toml`. Fix: a built-in `birch_plywood`, or say in the skill that `plywood` is the generic.
- Wanted: to get a part's dimension from an assembly (`Lid().depth`). Had to write: a module constant, after `bad-feature-args`. Fix: say in `designing-an-object` that params are read through the placed child.
- Wanted: a section through the front wall or the end walls (`--section yz:0 --views left/right`). Got: the outside face, with no cut visible. Fix: `aicad render --help` could say which views show a section (use `iso`).

## Renders

- `docs/superpowers/practice/m2d/round-1/sliding_box-2/out/sliding_box-iso.png`
- `docs/superpowers/practice/m2d/round-1/sliding_box-2/out/sliding_box-front.png`
- `docs/superpowers/practice/m2d/round-1/sliding_box-2/out/sec_xz/sliding_box-front.png`
- `docs/superpowers/practice/m2d/round-1/sliding_box-2/out/sec_iso/sliding_box-iso.png`
- `docs/superpowers/practice/m2d/round-1/sliding_box-2/out/sec_yz_iso/sliding_box-iso.png`
