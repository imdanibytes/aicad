# Shelf brackets (shelf_bracket, attempt 1, round 2): SLS, nylon (PA12)

## Result

- **Builds:** yes
- **Checks passing:** 19/19 (bracket: min_wall, arm 2/3 to 3/4 of the shelf's depth, web meets the arm at half its length or more, top screw within 15mm of the arm's top, screw heads and shelf screws clear the web, shelf screw length; assembly: no_interference x3, gap shelf-to-each-arm; per bracket instance). `uv run aicad test` passes (1 part).
- **Warnings:** none. Four `info` unused-port notes (`fixings`, `shelf_fixings` on each bracket): they are the screw patterns, whose mating part (studs, shelf) is not modelled; left as they are.
- **Edit->build cycles:** 3 (1: `bad-joint`, the offset needs three lengths (u, v, n), the message said so; 2: ok; 3: added assembly checks and the second joint).
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing
- **Matches the conventional design:** partially. The bracket is the conventional L with a web below the arm, wall screws in studs and shelf screws up through the arm. Short of yes: the brackets are 400mm apart on a 800mm shelf, so each end overhangs 200mm, over the typical 1/4 of the span. The user fixed both numbers (the author's choice was to keep them and say so, not to change the shelf). Not marked a failed check, since both sizes are given.

## Design

- ShelfBracket (x2): nylon, SLS. Leg screwed to a stud (4 x 5mm wood screws, 2 rows of 2, either side of the web), arm 140mm out (0.7 of 200mm), 8mm thick, a solid 8mm web below the arm (100mm along it, 80mm down the leg), 3mm inside-corner round, 40mm wide. The shelf is screwed down to the arm with 2 screws per bracket up through the arm.
- Shelf: pine 200 x 800 x 18mm, process none, rests on the two arms (joint of `shelf` to `underside`).
- Shelving: the assembly; brackets 400mm apart (one per stud).
- Options: (1) L with a solid web (chosen: shelf deeper than 150mm with books), (2) a bare L or slim strut (rejected: the inside corner carries the whole bending).
- SLS is near-isotropic, the service orients the part, so it is modelled as mounted with no print direction.
- Departures: the end overhang (above). The 5mm wood screw is not in the catalog, so it is a custom `Bolt` (WOOD5, 5.5mm hole). The web is one central rib (not full width) so the screw heads and driver have room either side.

## Check items

- `designing-an-object/intake`: **holds**. Docstring intake, each line given or assumed.
- `designing-an-object/options`: **holds**. Two options, the chosen one, why (docstring).
- `designing-an-object/pieces`: **holds**. ShelfBracket (sls, nylon from project.toml), Shelf (none, pine), Shelving assembly.
- `designing-an-object/loads`: **holds**. `aicad inspect`: `shelf load -z (down)`, `wall load +z (up)`; the `fixings` and `shelf_fixings` hole patterns carry no load, the face ports at the same interfaces do.
- `designing-an-object/skills-answered`: **holds**. This section.
- `designing-an-object/checks-pass`: **holds**. `aicad build`: ok, 19 checks passed, no warnings.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Design section, departures.
- `making-joints/corner-joint`: **not applicable**. No box or carcass; the only wood is one board on two brackets.
- `making-joints/plywood-corner`: **not applicable**. No plywood.
- `making-joints/bottom-groove`: **not applicable**. No box or drawer.
- `making-joints/shelf-housed`: **holds**. The shelf is not fixed in a dado; it sits on a named support, the two brackets' arms.
- `making-joints/back-rebated`: **not applicable**. No carcass.
- `making-joints/depth-limit`: **holds**. No groove, dado or rebate; no bad-joinery error in the build.
- `making-joints/sliding-lid`: **not applicable**. No lid.
- `making-joints/hinged-lid`: **not applicable**. No lid.
- `mounting-and-bracing/load-stated`: **holds**. `shelf` load="down", `wall` load="up" (inspect output, lines 103-104 of the part).
- `mounting-and-bracing/arm-under-shelf`: **holds**. The shelf is on the arm's flat top (`gap(left.shelf, shelf.underside, at_most=0.01mm)` passes); no port-obstructed or load-on-brace diagnostic. Render `out/section-xz0/shelving.left-iso.png`.
- `mounting-and-bracing/brace-below`: **holds**. Check "the web meets the arm at half its length or more from the wall": leg 8 + run 100 = 108 >= 70.
- `mounting-and-bracing/arm-length`: **holds**. Check "the arm is 2/3 to 3/4 of the shelf's depth": 140/200 = 0.7.
- `mounting-and-bracing/wall-fixing`: **holds**. Four holes in the leg, check "the top wall screw is within 15mm of the arm's top": 14.5mm; studs named in the docstring (4 x 5 x 40mm screws a bracket... 8 in the BOM).
- `mounting-and-bracing/shelf-fixing`: **holds**. `shelf_screws` holes up through the arm (port `shelf_fixings`), 25mm screws named in the BOM.
- `mounting-and-bracing/hanging`: **not applicable**. Not a cabinet or rack.
- `mounting-and-bracing/print-orientation`: **holds**. SLS: near-isotropic, the service decides the orientation (docstring); no load-across-layers warning.

## Measurements

- Shelf 200 deep, 800 long, 18 thick: `uv run aicad measure parts/shelf_bracket.py "bbox(shelving.shelf)" --root P` gives size (200mm, 800mm, 18mm).
- Arm 140mm (0.7 of the depth): `"bbox(shelving.left)"` gives size (140mm, 40mm, 110mm).
- Two brackets 400mm apart: `"bbox(shelving.left)"` centre y 0, `"bbox(shelving.right)"` centre y 400.
- Shelf sits on the arms: shelf bbox min z 110mm = the arms' top (bracket max z 110mm).

## Friction

- Wanted: to place two brackets on one shelf by joint. Had to write: the first joint with the bracket as anchor and the second with the shelf as anchor, offsets in the anchor's frame, found by measuring bboxes. Fix: a worked example of one part carried on two supports.
- Wanted: a 5mm wood screw from the catalog (`aicad catalog "wood screw"` finds nothing; M5 is a machine screw). Had to write: a custom `Bolt` with guessed head and clearance numbers. Fix: wood screws in the catalog, or a skill note on which numbers to use.
- Wanted: the `fixings` hole patterns to not show as `unused-port` info when the mating wall is not modelled. Had to write: nothing (left). Fix: say in the skill whether a stud or wall stand-in part is expected.
- Wanted: a section render with a different name per section. `--section` overwrote `shelving-iso.png`; had to use `--out` per section. Fix: put the section plane in the file name.

## Renders

- `docs/superpowers/practice/m2d/round-2/shelf_bracket-1/out/shelving-iso.png`
- `docs/superpowers/practice/m2d/round-2/shelf_bracket-1/out/shelving-front.png`
- `docs/superpowers/practice/m2d/round-2/shelf_bracket-1/out/section-xz0/shelving.left-iso.png`
- `docs/superpowers/practice/m2d/round-2/shelf_bracket-1/out/section-xz0/shelving.left-left.png`
- `docs/superpowers/practice/m2d/round-2/shelf_bracket-1/out/section-yz100/shelving-iso.png`
