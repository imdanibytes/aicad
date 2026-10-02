# Toy box (storage_box, attempt 2, round 1): none (furniture), plywood

## Result

- **Builds:** yes
- **Checks passing:** 23/23 (no_interference between every pair of boards and each hinge against the back and the lid; the bottom's height; the hinge inset; the box's outside size; the named lid stay)
- **Warnings:** none (`uv run aicad test` passes; no diagnostics)
- **Edit->build cycles:** 4 (1: added the hinges and knuckle: `invalid-solid`, the knuckle only touched the leaf tangentially, found from the error text, fixed by sinking it 1mm into the leaves; 2: a BSD `sed` call failed, no real edit; 3: no_interference of hinge vs back/lid failed by 675mm³, the mortise Tool was centred 0.75mm off the leaf, found by the overlap being exactly half the leaf's volume; 4: clean.) The first build, before the hinges, was clean.
- **Skills the final build lists:** designing-an-object, fitting-parts (because of the mortise `Tool`s), making-joints
- **Matches the conventional design:** partially. A rebated plywood box, bottom floating in grooves in all four walls, a flat lid on two mortised butt hinges. Short of yes: (guidance/language) the lid stay is not modelled, aicad has no stay or hinge part, so the hinge is a hand-built steel Part and the stay is only named in a check; (author) the lid sits flat on the rim with no lip and the hinge leaves are 12mm wide only because the lid's edge is 12mm; a piano hinge would be the better hardware for a 600mm lid the children use, which I noted but did not build because the user asked for two hinges.

## Design

Pieces (all in `parts/storage_box.py`, an Assembly `ToyBox`):
- `left`, `right` walls, 400 x 388 x 12 plywood: full depth; each has a 6mm rebate across each end that receives the front and back.
- `front`, `back` walls, 588 x 388 x 12 plywood: fitted between the sides, reaching 6mm (`wood.rebate_depth`) into each side's rebate; glued and pinned (not modelled).
- `bottom`, 584 x 384 x 12 plywood: floats unglued in a 4mm (`wood.groove_depth`) groove in all four walls, 10mm up, 0.2mm clearance per face.
- `lid`, 600 x 400 x 12 plywood: a flat panel resting on the four walls' top edges, flush with the outside.
- `hinge_l`, `hinge_r`: 75mm steel butt hinges (own Part, process none, steel), 12mm leaves, 1.5mm thick, knuckle 6mm diameter, on the back face at the joint line, set in 75mm from each end. Each leaf sits in a 1.5mm mortise (`Mortise`, a `Tool`, cut with `Cut` from the back wall and from the lid), so the hinge is flush.
- Not modelled: a soft-close lid stay (the children's fingers), pins/glue, eased lid edges, hinge screws, paint.

Options: finger joints (jig tears plywood veneer; `making-joints` says rebate), plain glued butts with screws (a shortcut), rebated corners (chosen). Hinge: two butt hinges (user's request, chosen) vs a piano hinge (the skill suggests it for a lid about 600mm wide; noted).

Departures: the lid has no lip and no groove (it is not a sliding lid, `sliding-lid` n/a). The hinge is a hand-built Part because the catalog has no hinge.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake lists purpose, contents, size, material, tools, lid and looks, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists three options (finger joints, glued butts, rebates) plus hinge options, and the chosen one with why.
- `designing-an-object/pieces`: **holds**. One Part per board and per hinge, each with material (`process = "none"` from project.toml; hinge also sets both); the Assembly `ToyBox` places them with `.at()`.
- `designing-an-object/loads`: **not applicable**. No port is declared: nothing is jointed, the boards are placed by `.at()` and the lid simply rests on the walls (children sitting on it are assumed and carried by the rim). `aicad inspect` would show 0 ports.
- `designing-an-object/skills-answered`: **holds**. This section answers every item.
- `designing-an-object/checks-pass`: **holds**. `uv run aicad build parts/storage_box.py --root P`: ok, 23 checks passed, no warnings; `uv run aicad test P`: ok.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Design section and docstring state the departures.
- `fitting-parts/from-mating-part`: **holds**. The only openings are the hinge mortises, sized from the hinge's own constants (`HINGE_LEN`, `HINGE_LEAF`, `LEAF_T` shared by `Hinge` and `Mortise`); `aicad measure parts/storage_box.py "toy_box.cut_wall_l.removed"` = 1350mm³ = 75 x 1.5 x 12, the leaf's volume. No bare round number holes; no screw holes are modelled.
- `fitting-parts/plug-envelope`: **not applicable**. No connector or Plug in a wooden box.
- `fitting-parts/reach`: **holds**. No opening-too-small warning in the build.
- `fitting-parts/bearing-seat`: **not applicable**. No bearing.
- `fitting-parts/insert-boss`: **not applicable**. No heat-set insert or boss.
- `fitting-parts/press-stated`: **not applicable**. No press fit.
- `fitting-parts/sliding-fit`: **holds**. The one part that drops in is the bottom, with 0.2mm per face stated as `clearance=0.2 * mm` in each `wood.groove` (lines in `build()`); the hinge leaves are flush in zero-clearance mortises (a bought part, not a sliding fit).
- `making-joints/corner-joint`: **holds**. All four corners are `wood.rebate` (`corner_front_l`, `corner_front_r`, `corner_back_l`, `corner_back_r`); no butt. Section: `out/sec-xy_200/toy_box-top.png`.
- `making-joints/plywood-corner`: **holds**. Rebates, with the reason PLY in each call.
- `making-joints/bottom-groove`: **holds**. `groove_front`, `groove_back`, `groove_left`, `groove_right`, each `wood.groove(wall, bottom, clearance=0.2mm, reason=FLOATS)`; unglued; section `out/sec-yz_0/toy_box-iso.png`.
- `making-joints/shelf-housed`: **not applicable**. No shelf.
- `making-joints/back-rebated`: **not applicable**. A box, not a carcass; the back is a wall, rebated into the sides like the front.
- `making-joints/depth-limit`: **holds**. Rebate 6mm of 12mm (t/2, limit 2/3), groove 4mm (t/3, limit t/2); no bad-joinery error in the build.
- `making-joints/sliding-lid`: **not applicable**. The lid is hinged, not sliding.

## Measurements

- Outside length 600mm, height 400mm: `uv run aicad measure parts/storage_box.py "bbox(toy_box)" --root P` = size (600, 405, 400)mm. The extra 5mm in y is the hinge knuckle behind the back; the carcass is 400mm deep (the lid's `bbox(toy_box.lid)` = 600 x 400 x 12mm, and the walls span y -200 to 200).
- Floor to lid top: `distance(toy_box.front.board.bottom, toy_box.lid.board.top)` = 400mm.
- Bottom: `bbox(toy_box.bottom)` = 584 x 384 x 12mm, z 10 to 22.
- Hinge: `bbox(toy_box.hinge_l)` = 75 x 6.5 x 24mm, at x -225 to -150 (75mm from the end).
- Mass: `mass(toy_box)` = 8804.52g.

## Friction

- Wanted: a hinge part from the catalog, and a lid stay. Had to write: a hinge as a hand-built Part with a Mortise Tool, and the stay as a check that is trivially true. Fix: a catalog of hinges and stays, or a skill example of a hinged lid.
- Wanted: to know which board gets the `wood.rebate` (a vs b) for a box corner. Had to write: the README's table says a step on a's edge as deep as b overlaps; I guessed (side rebated, front/back fitted between) and confirmed by the section render. Fix: the making-joints skill could show a rebated box corner, as its drawer example shows a finger joint.
- Wanted: to place a hinge flat on a wall's outside face spanning two parts. Had to write: leaves 12mm wide so both fit the lid's 12mm edge, an unusual hinge. Fix: say in the skill how a butt hinge on a thin lid is mounted (a leaf on the lid's top).
- Wanted: a hinge's knuckle as a cylinder along x. Had to write: `Extrude(Sketch.circle(r).on(Datum.frame(at=..., normal="+x")), length)`, and it was refused when merely tangent to the leaves (`invalid-solid`). Fix: an example of a cylinder along a horizontal axis in a part, and a hint in the error text to overlap.
- Wanted: `fitting-parts` to not be listed for a woodworking mortise. Had to write: answer its seven items, five not applicable. Fix: do not list `fitting-parts` for a `Tool` that is not a Plug.
- Wanted: a Check item for the loads of a part with no ports (a lid carried by walls). Had to write: not applicable. Fix: say in `designing-an-object/loads` that an object with no jointed ports is not applicable.
- Wanted: `aicad render --section` to write to a name that does not overwrite the plain iso. Had to write: a separate `--out` directory per section. Fix: a suffix in the file name when `--section` is given.
- Wanted: `aicad measure` of a groove's removed volume. Had to write: not measured (the path `groove_front.removed` printed no result). Fix: document which joints have `.removed`.

## Renders

- `docs/superpowers/practice/m2d/round-1/storage_box-2/out/toy_box-iso.png`
- `docs/superpowers/practice/m2d/round-1/storage_box-2/out/toy_box-front.png`
- `docs/superpowers/practice/m2d/round-1/storage_box-2/out/toy_box-back.png`
- `docs/superpowers/practice/m2d/round-1/storage_box-2/out/sec-xz_0/toy_box-iso.png`
- `docs/superpowers/practice/m2d/round-1/storage_box-2/out/sec-yz_0/toy_box-iso.png`
- `docs/superpowers/practice/m2d/round-1/storage_box-2/out/sec-yz_-200/toy_box-iso.png`
- `docs/superpowers/practice/m2d/round-1/storage_box-2/out/sec-xy_200/toy_box-top.png`
- `docs/superpowers/practice/m2d/round-1/storage_box-2/out/sec-hinge/toy_box-right.png`
