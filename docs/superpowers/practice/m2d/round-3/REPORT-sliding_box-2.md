# Pencil box with a sliding lid (sliding_box, attempt 2, round 3): none (hand and table-saw woodwork), birch plywood

Model: sonnet.

## Result

- **Builds:** yes
- **Checks passing:** 24/24 (15 `no_interference` pairs over the six boards; 7 `gap()` checks: the lid's top and underside to each of the three grooved walls' `inside` (6, 0.1 to 0.25mm) and the lid's underside to the lowered wall's top (1, at least 1mm); 2 `check()`s: finger notch depth <= half the lid thickness, lowered wall's top at or below the grooves' bottom). `uv run aicad test` passes (1 part).
- **Warnings:** none. The first build had four `unused-port` infos (ports on walls that nothing used); fixed by giving only the walls that use a port that port (`GroovedWall` has `inside`, `LoweredWall` has `top`).
- **Edit->build cycles:** 2 (the first build was clean with 24 checks passing; the second removed the unused-port infos, found by reading the build output).
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing (the last because I stated `load=` on the walls' feet and the bottom's floor).
- **Matches the conventional design:** yes. A plywood box with rebated corners (long walls full length, short walls 91mm reaching into the rebates), a 4mm bottom floating in grooves in all four walls, a 4mm lid in grooves in three walls (front, back, left) with the right end wall lowered, and a finger notch.

## Design

Pieces (each `process = "none"`, material `birch_plywood`, declared in `project.toml`: 0.68g/cm3, typical for birch ply; all `Part`s in one `SlidingBox` assembly):
- front and back walls (`GroovedWall`, 150 x 70 x 9mm): rebated at both ends by the short walls, bottom groove and lid groove;
- left end wall (`GroovedWall`, 91 x 70 x 9mm): sits in the long walls' rebates, bottom groove and lid groove (the lid stops against it);
- right end wall (`LoweredWall`, 91 x 60 x 9mm): sits in the rebates, bottom groove only; its top is below the lid groove so the lid slides out over it;
- bottom (138 x 88 x 4mm): floating unglued in four grooves, 5mm up from the bottom edge;
- lid (143 x 88 x 4mm, with a 30 x 8 x 1.5mm finger slot across the grain near the open end): in three grooves, unglued.

Options considered: (1) finger-jointed corners with a 9mm lid in a tongue and groove (a finger jig tears plywood veneer; a 9mm lid is heavy); (2) butt-glued corners (end grain, rejected); (3) rebated corners, floating 4mm bottom, a flat 4mm lid in three grooves with the fourth wall lowered. Chose (3): it is the convention for plywood, uses the 4mm sheet the user has, and the rebates and grooves are table-saw or router-table cuts, which the user has.

Departures from a skill's convention: none that I know of. Specifics: the groove is 3mm deep (a third of 9mm, `wood.groove_depth`), 4.3mm wide (4mm lid plus 0.15mm clearance each face), the lip above the lid is 4mm tall, and the lid's top sits 4mm below the rim (a flat lid in a groove cannot be flush; a rebated lid would be a different joint). The lid stops 1mm short of the left groove's floor so it does not jam as the plywood moves. Not modelled: glue, pins, grain direction (the lid's and bottom's face grain runs along x, the way the lid slides), finish. Given-size consequence: the inside is 132 x 82mm, so a full-length pencil (175 to 190mm) does not fit, only stubs and short pens; to tell the user.

## Check items

- `designing-an-object/intake`: **holds**. Docstring "Intake:" lists purpose, load, size, material, tools, plain-or-fancy, each marked given or assumed.
- `designing-an-object/options`: **holds**. Docstring "Options considered" lists three, the chosen one, and why.
- `designing-an-object/pieces`: **holds**. One Part per board (`GroovedWall`, `LoweredWall`, `Bottom`, `Lid`), process and material from `project.toml` (`uv run aicad inspect parts/sliding_box.py`); an `Assembly` places them with `.at()`.
- `designing-an-object/loads`: **holds**. `uv run aicad inspect parts/sliding_box.py` shows `load +z (up)` on each wall's `foot` (the box stands on its walls' bottom edges) and `load -z (down)` on `bottom.floor` (the pencils, a payload); no `load-unsupported` warning in the build. The lid is a closure, no `load=`.
- `designing-an-object/skills-answered`: **holds**. This section.
- `designing-an-object/checks-pass`: **holds**. `uv run aicad build parts/sliding_box.py --root docs/superpowers/practice/m2d/round-3/sliding_box-2`: "ok — 24 checks passed", no warnings; `uv run aicad test` passes.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Design section above (no departures; the lid-top-below-rim point and the pencil length are said).
- `making-joints/corner-joint`: **holds**. All four corners are `wood.rebate` (`self.fl`, `fr`, `bl`, `br`); no `wood.butt`.
- `making-joints/plywood-corner`: **holds**. Every corner is a rebate with the reason "plywood corner: a rebate, glued and pinned (a finger jig tears plywood's veneer)".
- `making-joints/bottom-groove`: **holds**. `wood.groove` on all four walls (`gbf`, `gbb`, `gbl`, `gbr`), reason "the bottom floats in a groove, unglued"; render `out/section-yz_0/sliding_box-right.png` (bottom in both side grooves) and `out/section-xz_0/sliding_box-front.png`.
- `making-joints/shelf-housed`: **not applicable**. No fixed shelf or carcass; the bottom is a box bottom in grooves.
- `making-joints/back-rebated`: **not applicable**. A box, not a carcass; no back panel.
- `making-joints/depth-limit`: **holds**. The build has no `bad-joinery` error; rebate 4.5mm (`wood.rebate_depth(9mm)`, half), grooves 3mm (a third), under the kit's limits.
- `making-joints/sliding-lid`: **holds**. Grooves in exactly three walls (`glf`, `glb`, `gll`: front, back, left); right wall is 60mm tall, groove bottom at 61.7mm, checked by `check("the right wall's top is at or below the lid grooves' bottom ...")` and measured `distance(sliding_box.lid.underside, sliding_box.right.top)` = 1.85mm. Tongue clearance measured, not constant: `gap(face, wall.inside, at_least=0.1mm, at_most=0.25mm)` for the lid's top and underside against each of the three walls, 6 checks pass; `aicad measure ... "distance(sliding_box.lid.top, sliding_box.front.inside)"` = 0.15mm, `lid.underside` to `front.inside` = 0.15mm (so the tongue is 0.3mm thinner than its groove, in the 0.2 to 0.5mm range). Also `check` on the finger notch: 1.5mm deep, no more than half the 4mm lid.
- `making-joints/hinged-lid`: **not applicable**. A sliding lid, not hinged.
- `making-joints/front-rail`: **not applicable**. No rail.
- `mounting-and-bracing/load-stated`: **holds**. `load="up"` on each wall's `foot` and `load="down"` on `bottom.floor`, in the parts' own axes (the walls stand upright, the bottom lies flat); no `load-unsupported` or `load-on-brace` warning in the build.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. No bracket or hook; nothing hangs.
- `mounting-and-bracing/brace-below`: **not applicable**. No brace.
- `mounting-and-bracing/arm-length`: **not applicable**. No shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. Not wall-mounted; a desk box.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. No shelf bracket.
- `mounting-and-bracing/hanging`: **not applicable**. Not wall-hung.
- `mounting-and-bracing/print-orientation`: **not applicable**. Plywood, not printed.

## Measurements

- Outside 150 x 100 x 70mm: `uv run aicad measure parts/sliding_box.py "bbox(sliding_box)" --root docs/superpowers/practice/m2d/round-3/sliding_box-2` = min (-75, -50, 0)mm, max (75, 50, 70)mm, size (150, 100, 70)mm.
- 9mm walls: `bbox(sliding_box.right)` = 9mm along x (66 to 75), 91 x 60mm otherwise (the front and back are 150 x 70 by the same build).
- Lid: `bbox(sliding_box.lid)` size (143, 88, 4)mm, z 61.85 to 65.85, x -68 to 75 (flush with the open end).
- Lid clearance in the groove: `distance(sliding_box.lid.top, sliding_box.front.inside)` = 0.15mm; `distance(sliding_box.lid.underside, sliding_box.front.inside)` = 0.15mm; `distance(sliding_box.lid.underside, sliding_box.left.inside)` = 0.15mm; `distance(sliding_box.lid.underside, sliding_box.back.inside)` = 0.15mm.
- Lid over the lowered wall: `distance(sliding_box.lid.underside, sliding_box.right.top)` = 1.85mm.
- `mass(sliding_box)` = 253.4g.

## Friction

- Wanted: to port the groove's faces so that `gap()` says which face it measures to. Had to write: ports on the wall's `inside` face, and `gap(lid.top, wall.inside)`. Surprise: `inside` is a plain face with no groove in it, yet the gap came back 0.15mm and the closest points land on the groove's roof or floor (z 66 and 61.7), so aicad measures to the face after the groove cut. For the left wall, `distance(lid.top, left.inside)` landed on the groove's side (y 44.15), not its roof, so the same check can be satisfied by a different gap than the one the check's name implies. Fix: say in `making-joints` that the port's face is measured after the cut, and what to port to measure the roof and floor of a groove specifically.
- Wanted: a section render of the box's two planes in separate files. Had to write: a separate `--out DIR` per section, because each render overwrites `sliding_box-<view>.png` in `out/` (the plain iso is overwritten by a section's iso), and `--flip` to see an `xz` cut from the front (otherwise the front wall hides the cut face). Fix: name files with the section (`sliding_box-front-xz0.png`), and say in the render help that a section needs the view to look at the cut face (`right` for `yz`, `--flip` for `xz` from the front).
- Wanted: to size a lid from its groove. Had to write: arithmetic by hand (lid length from the wall rebate and groove depth, width = inside plus two groove depths), checked by building. `wood.groove` cuts the groove to the lid's size, not the other way round, so the lid size is the author's sum. Fix: a helper, or an example in `making-joints` of a sliding-lid box (the example is a drawer).
- Wanted: the `making-joints` skill to say how high the lid's lip should be above the groove and where the groove sits in the wall; I chose a 4mm lip and 5mm for the bottom from the numbers table's "about 6mm" and the guidance that it be at least 4mm. Fix: a sliding-lid row in `numbers.md` (lip height, groove height) from a source.
- Wanted: a plain 4mm sheet and a 9mm sheet of "birch plywood" to be built-in material names. Had to write: `[materials.birch_plywood]` with a density I guessed (0.68g/cm3). The skill still matched (`making-joints` listed by process `none`). Fix: a `birch_plywood` built-in, or a note that `plywood` is the built-in and a custom entry is optional.

## Renders

- `docs/superpowers/practice/m2d/round-3/sliding_box-2/out/sliding_box-iso.png`
- `docs/superpowers/practice/m2d/round-3/sliding_box-2/out/sliding_box-front.png`
- `docs/superpowers/practice/m2d/round-3/sliding_box-2/out/sliding_box-top.png`
- `docs/superpowers/practice/m2d/round-3/sliding_box-2/out/section-yz_0/sliding_box-right.png` (the lid and bottom in their grooves in the front and back walls)
- `docs/superpowers/practice/m2d/round-3/sliding_box-2/out/section-xz_0/sliding_box-front.png` (the lid passing over the lowered right wall, the finger notch, the bottom in the end walls' grooves)
- `docs/superpowers/practice/m2d/round-3/sliding_box-2/out/section-xz_0/sliding_box-iso.png`
- `docs/superpowers/practice/m2d/round-3/sliding_box-2/out/section-yz_20/sliding_box-right.png`
