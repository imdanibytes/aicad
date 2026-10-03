# Toy box (storage_box, attempt 2, round 2): none (furniture), 12mm plywood

Model: sonnet.

## Result

- **Builds:** yes
- **Checks passing:** 39/39 (`aicad build` and `aicad test`): no_interference between every pair of the 4 walls, bottom, lid and 2 hinges (36 pairs), 4 hinge-leaf-on-mortise `gap()` checks (hinge leaf to the back's mortise floor and to the lid's mortise ceiling, 0.01mm at most), 3 `gap()` checks for the given size (600 x 400 x 400, measured between built faces), and 4 rule checks (groove 4mm or more above the bottom edge, hinges about one hinge length in, leaf fits the 12mm edge, finger notch size)
- **Warnings:** none (an early build had 7 `unused-port` infos on wall ports; I removed the unused `inside` port and used `outside` in gap checks)
- **Edit->build cycles:** 8. (1) missing `__main_part__`: `ambiguous-part`, the message named the fix. (2) four `no_interference` FAILs, hinge knuckle (radius 2mm, centre 1mm behind the back face) overlapped the back wall and lid by 1.6mm³: moved the knuckle's centre to 2mm behind the face (its radius). (3) green. (4) added ports and `gap()` checks for the hinge leaves on the mortises (mortise index [0] turned out to be world +x on the turned back wall and the lid's underside, found with `aicad measure distance(...)`). (5) replaced a tautology and the arithmetic size check with measured gaps; (6) docstring edits; (7) finger notch check; (8) final build, test, renders.
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing
- **Matches the conventional design:** yes. The one gap is the lid stay (named in the bill of materials, not modelled: aicad has no stay part, and the hinges are modelled as small bought-in parts because the catalog has none).

## Design

Pieces (project `process = "none"`, `material = "plywood"`; each part also states both):
- `front`, `back` (Wall, 600 x 388 x 12, plywood): the rebated boards; they keep the full 600mm and are cut by `wood.rebate` at each end. The front has a 60 x 20mm finger notch through its top edge; the back has two 40 x 10 x 1.5mm hinge mortises in its top edge.
- `left`, `right` (Wall, 388 x 388 x 12, plywood): sit in the rebates, 6mm into the front and back (`rebate_depth(12mm)`), glued and pinned.
- `bottom` (584 x 384 x 12, plywood): floats unglued in a groove 4mm deep (`groove_depth`), 12mm wide, 10mm up from the walls' bottom edge, in all four walls, 0.2mm clearance per face.
- `lid` (600 x 400 x 12, plywood): rests on the walls' top edges; two 40 x 10 x 1.5mm mortises in its underside along the back edge.
- `hinge_l`, `hinge_r` (Hinge, brass, bought in): 40mm butt hinges, 12mm leaves (25mm open), 1.5mm leaves, one leaf in the back's mortise, one in the lid's; the knuckle's centre is on the joint line (z = 388) and 2mm behind the back face (its radius, so it clears the wood). Set in from each end by one hinge length (40mm): centres at x = +-240.

Options considered: butt corners with screws (rejected: end grain, split plies), finger joints (rejected: tear plywood veneer), rebates (chosen: the plywood convention, table saw); a piano hinge instead of two butt hinges (the user asked for two hinges, so it is the alternative to offer); the notch alternatives were a lid overhang (would break the 400mm depth) or a scoop in the lid (too shallow for a fingertip), so a notch in the front's top edge.

Departures from a skill's convention: (1) the hinges are small (40mm, 12mm leaves) because the 12mm back edge cannot hold a wider leaf; making-joints gives no hinge size for thin stock. (2) A piano hinge is suggested by making-joints for lids of about 600mm; the user's two hinges are kept. (3) The stay is named, not modelled. (4) The bounding box is 404mm deep because the knuckles stand 4mm behind the back; the wood is 400mm.

Bill of materials (in the part file's docstring): 2 x 40mm brass butt hinges, 12 x No. 4 x 10mm screws, 1 x soft-close lid stay rated for about 1.7kg, glue and brads, paint.

## Check items

- `designing-an-object/intake`: **holds**. The part file's docstring has an Intake list, each line marked given or assumed (purpose, load, size, material, tools, lid, look, must-it-come-apart).
- `designing-an-object/options`: **holds**. The docstring lists four options (butt corners, finger joints, rebates, piano hinge), the choice and why.
- `designing-an-object/pieces`: **holds**. One Part per piece (`Wall` x4, `Bottom`, `Lid`, `Hinge` x2), each with `process = "none"` and its material (`plywood`, `brass`); `ToyBox` is an `Assembly` placing them with `.at()`.
- `designing-an-object/loads`: **holds**. `uv run aicad inspect parts/storage_box.py --root P`: `toy_box.bottom.floor` load -z (down), `toy_box.lid.top` load -z (down), and the four walls' `foot` ports load up (the floor carries the box). The box has no hole-pattern ports.
- `designing-an-object/skills-answered`: **holds**. This section.
- `designing-an-object/checks-pass`: **holds**. `uv run aicad build parts/storage_box.py --root P`: `ok — 39 checks passed`, no warnings; `uv run aicad test P`: `ok — 1 part passed`.
- `designing-an-object/measured`: **holds**. See Measurements (600 x 400 x 400 measured between faces, 12mm boards).
- `designing-an-object/explained`: **holds**. The docstring's "Departures" list and the Design section here.
- `making-joints/corner-joint`: **holds**. `rfl`, `rfr`, `rbl`, `rbr` are `wood.rebate` (lines under "why = ...", `storage_box.py` ToyBox.build); no `wood.butt`. `aicad measure ... "bbox(toy_box.rfl_meeting)"` = size (12, 6, 388)mm.
- `making-joints/plywood-corner`: **holds**. All four corners are rebates; the reason is on each kit call ("a finger jig tears the veneer").
- `making-joints/bottom-groove`: **holds**. `g_front`, `g_back`, `g_left`, `g_right` are `wood.groove(wall, bottom, clearance=0.2mm, reason="the bottom floats in a groove, unglued")`; `bbox(toy_box.g_front_meeting)` = size (584, 4, 12)mm, z 10 to 22.
- `making-joints/shelf-housed`: **not applicable**. There is no fixed shelf; the bottom is in a groove (above).
- `making-joints/back-rebated`: **not applicable**. A box has no carcass back; its four walls are joined by the rebated corners.
- `making-joints/depth-limit`: **holds**. The build has no `bad-joinery` error; rebate 6mm in 12mm (half, limit two thirds), groove 4mm in 12mm (a third, limit half).
- `making-joints/sliding-lid`: **not applicable**. The lid is hinged, not sliding.
- `making-joints/hinged-lid`: **holds**. Leaf mortises: `bbox(toy_box.back.mortises[0])` = z 386.5 to 388 (back's top edge, 1.5mm deep), y 190 to 200; `bbox(toy_box.lid.mortises[0])` = z 388 to 389.5 (lid's underside), y 190 to 200. The leaves lie on them: `distance(toy_box.back.mortise_0, toy_box.hinge_r.leaf_under)` = 0mm and `distance(toy_box.lid.mortise_0, toy_box.hinge_r.leaf_over)` = 0mm, and four `gap(...)` checks in `ToyBox.checks()`. Knuckle: `bbox(toy_box.hinge_l.knuckle)` = centre (-240, 202, 388): on the joint line z = 388, 2mm behind the back face y = 200. Set in: hinge x from 220 to 260, 40mm from the end (check "each hinge is set in from the box's end by about one hinge length"). No leaf is in the lid's edge: both leaves are in faces. A soft-close lid stay is named in the docstring bill of materials (not modelled).
- `mounting-and-bracing/load-stated`: **holds**. Ports `bottom.floor` and `lid.top` load down; wall `foot` ports load up (inspect lists each load; modelled as used, z up, so "down" is down).
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. No bracket or hook; no `port-obstructed` or `load-on-brace` warning on the loaded ports (none in the build).
- `mounting-and-bracing/brace-below`: **not applicable**. No bracket.
- `mounting-and-bracing/arm-length`: **not applicable**. No shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. Not wall-mounted; it stands on the floor.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. No shelf bracket.
- `mounting-and-bracing/hanging`: **not applicable**. Not hung on a wall.
- `mounting-and-bracing/print-orientation`: **not applicable**. Plywood, not printed.

## Measurements

- 600mm long, outside: `uv run aicad measure parts/storage_box.py "distance(toy_box.left.outside, toy_box.right.outside)" --root P` = 600mm.
- 400mm deep, outside: `"distance(toy_box.front.outside, toy_box.back.outside)"` = 400mm.
- 400mm tall, lid included: `"distance(toy_box.front.foot, toy_box.lid.top)"` = 400mm. (`bbox(toy_box)` is 600 x 404 x 400: the 4mm is the hinge knuckles behind the back.)
- 12mm plywood throughout: `"bbox(toy_box.front)"` size (600, 12, 388)mm, `"bbox(toy_box.left)"` (12, 388, 388), `"bbox(toy_box.bottom)"` (584, 384, 12), `"bbox(toy_box.lid)"` (600, 400, 12).
- Lid mass for the stay: `"mass(toy_box.lid)"` = 1727g; whole box `mass(toy_box)` = 8755g (including the hinges).

## Friction

- Wanted: a hinge (a catalog entry or kit call that cuts the mortises and places the leaves and knuckle). Had to write: a `Hinge` part with two leaf boxes and a knuckle cylinder, brass declared in `project.toml`, two `Extrude(cut=True)` mortises per board, and `gap()` checks. Fix: `aicad catalog hinge` and a `wood.hinge(back, lid, ...)` kit call.
- Wanted: to know what hinge fits a 12mm plywood back edge. Had to write: guessed 40mm hinges with 12mm leaves. Fix: making-joints' hinged-lid section should say leaves must be no wider than the edge is thick (small hinges, or a piano hinge for thin stock).
- Wanted: to put the knuckle's centre on the joint line "just behind the back face" without overlapping the wood. Had to write: a knuckle 2mm behind the face (its radius) to pass `no_interference`, after a 1mm try failed. Fix: say in the skill that a knuckle centred behind the face by its radius clears.
- Wanted: to know which instance is which in a pattern of cuts on a turned board. Had to write: `distance()` measures to find that `mortises[0]` is at world +x on the back (turned 180deg) and on the lid's underside (u is -x). Fix: `aicad inspect` listing each pattern instance's position, or document it in `aicad help frames`.
- Wanted: to use `gap()` between the outside faces of two walls (faces that point away from each other) and for the lid top to the walls' foot. Had to write: tried it; it works (gap = the distance), but nothing said so. Fix: say in `gap()`'s help that it is the distance between the two faces whichever way they face.
- Wanted: `aicad render --section` to write different files. Had to write: `--out` per section, as each section overwrites `out/toy_box-iso.png`. Fix: put the section in the file name.
- Wanted: mounting-and-bracing not to be listed for a floor-standing box. Had to write: answered all eight items, seven not applicable. Fix: list it only for a port with a load that is a bracket, hook or wall-hung object, or let `load="down"` on a floor port not trigger it.
- Wanted: the sliding-lid item not to appear for a hinged lid. Had to write: marked it not applicable. Fix: list lid items by lid kind.

## Renders

- `docs/superpowers/practice/m2d/round-2/storage_box-2/out/toy_box-iso.png`
- `docs/superpowers/practice/m2d/round-2/storage_box-2/out/toy_box-front.png`
- `docs/superpowers/practice/m2d/round-2/storage_box-2/out/section-yz_240/toy_box-iso.png` (through a hinge: the back wall and lid)
- `docs/superpowers/practice/m2d/round-2/storage_box-2/out/section-yz_0/toy_box-iso.png` (front and back walls, the bottom in its grooves, the finger notch)
- `docs/superpowers/practice/m2d/round-2/storage_box-2/out/section-xz_0/toy_box-iso.png` (side walls and the bottom's grooves)
- `docs/superpowers/practice/m2d/round-2/storage_box-2/out/section-xy_200/toy_box-iso.png` (the four rebated corners)
- `docs/superpowers/practice/m2d/round-2/storage_box-2/out/section-xy_10/toy_box-iso.png` (the bottom's grooves in plan)
