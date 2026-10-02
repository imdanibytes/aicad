# Pencil box with a sliding lid (sliding_box, attempt 1, round 1): none (woodwork), birch plywood

## Result

- **Builds:** yes
- **Checks passing:** 19/19 (6 no_interference pairs, 4 groove-in-wall style kit checks run by the kit, the lid tongue 0.2 to 0.5mm thinner than its groove, the front wall at or below the grooves' bottom, the bottom groove 4mm or more up, the notch at most half the lid)
- **Warnings:** none
- **Edit->build cycles:** 3 builds, 2 edit cycles (1: `measure` is not importable from `aicad`, found from the ImportError; 2: `abs()` of a Quantity raised in a check, I deleted that check and measured the box instead)
- **Skills the final build lists:** designing-an-object, making-joints
- **Matches the conventional design:** yes. Rebated plywood corners, a 4mm floating bottom in grooves in all four walls, a 4mm lid in grooves in three walls with a lowered front, and a finger notch. Not modelled (the language has no such thing): glue, grain direction, the pins or brads that fix rebates.

## Design

Pieces (each in `parts/sliding_box.py`, material `birch_plywood`, declared in `project.toml` at density 0.68g/cm3 typical, process `none`):
- left, right walls: 9mm, 100 x 70, run full depth; the corner rebates are cut in their inner half, glued to the ends.
- front wall: 9mm, 141 x 60 (lowered below the lid grooves); back wall: 9mm, 141 x 70.
- bottom: 4mm, 138 x 88, in a groove in all four walls, 6mm up, unglued.
- lid: 4mm, 138 x 94, in 3mm grooves (0.15mm per face) in left, right and back walls, flush with the front outside face, 2mm deep finger notch.

Options: finger joints (a jig tears plywood veneer), rebates (chosen), mitres; a flat lid in grooves (chosen) against a tongued lid (needs thicker stock). Departure from convention: none of substance; the lid and bottom use the user's 4mm ply as offered. Inside is 132 x 82mm, so a pencil longer than 132mm will not lie flat; the user's outside size was kept.

## Check items

- `designing-an-object/intake`: **holds**. The docstring of `parts/sliding_box.py` lists purpose, load, look, size, material, tools, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring's Options paragraph names finger joints, rebates, mitres and two lid styles, the choice and why.
- `designing-an-object/pieces`: **holds**. Six Parts (`Wall` x4, `Panel`, `Lid`) placed by one `Assembly`; project.toml gives process none and material birch_plywood to all.
- `designing-an-object/loads`: **not applicable**. The box carries pencils only and has no port; `aicad build` shows 0 ports on every part.
- `designing-an-object/skills-answered`: **holds**. This section.
- `designing-an-object/checks-pass`: **holds**. `aicad build` ok, 19 checks passed, no warnings; `aicad test` ok, 1 part passed.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Design section above.
- `making-joints/corner-joint`: **holds**. `wood.rebate` for all four corners (`rf_l`, `rf_r`, `rb_l`, `rb_r`); no butt.
- `making-joints/plywood-corner`: **holds**. Every corner is a rebate; `out/section-xy-z30/sliding_box-top.png` shows the steps at all four corners.
- `making-joints/bottom-groove`: **holds**. `gb_f`, `gb_b`, `gb_l`, `gb_r` each `wood.groove(wall, bottom, ...)` with reason "floats, unglued"; `out/section-xz/sliding_box-front.png` and `section-yz` show it seated.
- `making-joints/shelf-housed`: **not applicable**. No fixed shelf.
- `making-joints/back-rebated`: **not applicable**. A box, not a carcass with a back panel.
- `making-joints/depth-limit`: **holds**. The build has no bad-joinery error; depths are `wood.rebate_depth(9mm)` 4.5mm and `wood.groove_depth(9mm)` 3mm.
- `making-joints/sliding-lid`: **holds**. Grooves `gl_b`, `gl_l`, `gl_r` (three walls only); front wall 60mm, grooves' lower edge 60.85mm, check "the front wall's top is at or below the lid grooves' bottom" passes; check "the lid's tongue is 0.2 to 0.5mm thinner than its groove" passes (groove 4.3, lid 4.0, 0.3mm).

## Measurements

- Outside box 150 x 100 x 70mm: `aicad measure parts/sliding_box.py "bbox(sliding_box)" --root P` -> size (150mm, 100mm, 70mm).
- 9mm walls: `bbox(left)` -> size (9mm, 100mm, 70mm); `bbox(front)` -> (141, 9, 60); `bbox(back)` -> (141, 9, 70).
- 4mm lid: `bbox(lid)` -> size (138, 94, 4), z 61 to 65; 4mm bottom: `bbox(bottom)` -> (138, 88, 4), z 6 to 10.
- Lid sits 5mm below the rim: `distance(lid.board.top, left.board.top)` -> 5mm.

## Friction

- Wanted: to compute the tongue-vs-groove check from the built geometry. Had to write: a check on the constants (`THIN + 2 * CLEARANCE`), since I could not tell what to call to read the groove's width. Fix: an example `check()` that measures a groove from a joint's cut faces.
- Wanted: to know which board gets the rebate step and how long the end board must be. Had to write: trial and a section render. Fix: `wood.rebate`'s help should give a dimensioned worked corner (side full length, end board shortened by the depth each side).
- Wanted: to render several sections with one command without overwriting. Had to write: separate `--out` directories per section. Fix: name section renders by plane and offset.
- Wanted: `abs()` and other arithmetic on lengths in a `check()`. Had to write: a `<=` comparison chain instead (`abs(Quantity)` raises TypeError). Fix: document or support `abs`.
- Wanted: a section render at `xy:0` to show something. Had to write: `xy:30` (an empty image comes back at an empty plane with no warning). Fix: say "the section plane misses the model".

## Renders

- `docs/superpowers/practice/m2d/round-1/sliding_box-1/out/sliding_box-iso.png`
- `docs/superpowers/practice/m2d/round-1/sliding_box-1/out/sliding_box-front.png`
- `docs/superpowers/practice/m2d/round-1/sliding_box-1/out/section-xz/sliding_box-front.png` (section xz:0, through the lid and bottom grooves)
- `docs/superpowers/practice/m2d/round-1/sliding_box-1/out/section-yz/sliding_box-left.png` (section yz:0, the lid in the back groove, notch)
- `docs/superpowers/practice/m2d/round-1/sliding_box-1/out/section-xy-z30/sliding_box-top.png` (section xy:30, the four rebated corners)
