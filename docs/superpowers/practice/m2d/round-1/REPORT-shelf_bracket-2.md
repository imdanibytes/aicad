# Shelf brackets (shelf_bracket, attempt 2, round 1): SLS, nylon PA12 (shelf: pine, bought in)

## Result

- **Builds:** yes
- **Checks passing:** 19/19 (assembly: shelf rests on both arms by gap(), no interference x2; per bracket x2: min_wall, arm 2/3 to 3/4, gusset meets arm at half length, top screw within 15mm, two screws high and low, head clears the arm and the fillet, heads clear the web, shelf screw length). `uv run aicad test` passes.
- **Warnings:** none. Info only: `unused-port` on the brackets' `wall`, `fixings` (and the right bracket's `shelf`). The wall and fixings ports are not jointed because the wall is not modelled; they exist to state the load. Not allowed or hidden.
- **Edit->build cycles:** 6 (joint called twice on the shelf: bad-joint, fixed by reading the message; joint offset needs three values (u, v, n); top-screw head check failed with a 10mm arm and 4mm fillet, fixed by arm 8mm, fillet 2mm and a formula; joint offset sign found by measuring bbox(shelf); gap check added; render naming).
- **Skills the final build lists:** designing-an-object, fitting-parts, making-joints, mounting-and-bracing
- **Matches the conventional design:** yes. An L bracket, leg on the wall, flat arm under the shelf, solid gusset below the arm, two wall screws in the stud, two screws up into the shelf, one bracket per stud.

## Design

Pieces:
- Bracket x2 (SLS, PA12): leg 8mm, arm 8mm thick, 140mm out, 140mm tall, 46mm wide, one 10mm centred triangular gusset 100 x 100mm (45deg) below the arm. Joined to the wall by two 5mm wood screws through the leg (beside the web), and to the shelf by two screws up through the arm.
- Shelf (pine, process none, bought in): 800 x 200 x 18mm, rests on the arms' tops (jointed to the left arm's shelf port, gap-checked on the right).

Options: (1) L with a gusset (chosen: 200mm deep shelf of books is beyond a bare L), (2) a bare L, (3) a concealed rod bracket (not a bracket the user asked for). Orientation: modelled as mounted (z up); SLS is near-isotropic, so the service chooses the nesting and no print_direction is set.

Departures from a skill's convention: the gusset is centred on the width (the skill's example offsets it to the bed face for FDM); on SLS there is no bridging problem, and the screws sit beside it. The top screw is exactly 15mm below the arm's top (the limit), because the head has to clear the arm and the inside fillet. The shelf overhangs the end brackets by 200mm, exactly the 1/4-of-span guide. The studs, the screw ratings and the screw lengths (50mm into the studs, 20mm into the shelf) are stated in the docstring, not modelled.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake block marks each line given or assumed.
- `designing-an-object/options`: **holds**. Three options and the chosen one in the docstring.
- `designing-an-object/pieces`: **holds**. `Bracket` (sls, pa12), `Shelf` (none, pine); `Shelving` is an Assembly with no body (`aicad inspect`).
- `designing-an-object/loads`: **holds**. `aicad inspect` shows `shelf ... load -z (down)` and `wall ... load +z (up)` on each bracket.
- `designing-an-object/skills-answered`: **holds**. This section.
- `designing-an-object/checks-pass`: **holds**. `uv run aicad build parts/shelf_bracket.py --root P`: ok, 19 checks passed, no warnings.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Design section.
- `fitting-parts/from-mating-part`: **holds**. Every hole is `Holes(clearance(self.screw), ...)` (M5, 5.8mm) for the 5mm wood screws.
- `fitting-parts/plug-envelope`: **not applicable**. No connector.
- `fitting-parts/reach`: **holds**. No opening-too-small warning in the build (no plug).
- `fitting-parts/bearing-seat`: **not applicable**. No bearing.
- `fitting-parts/insert-boss`: **not applicable**. No heat-set insert or self-tapping boss: wood screws pass through clearance holes into the stud and the pine.
- `fitting-parts/press-stated`: **not applicable**. No press fit.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in; the shelf rests on the arms and is screwed.
- `making-joints/corner-joint`: **not applicable**. The shelf is one board; there is no box or carcass corner.
- `making-joints/plywood-corner`: **not applicable**. No plywood.
- `making-joints/bottom-groove`: **not applicable**. No box or drawer.
- `making-joints/shelf-housed`: **not applicable**. The shelf is not fixed into sides; it rests on and is screwed to bracket arms (a named support), see `shelf-fixing`.
- `making-joints/back-rebated`: **not applicable**. No carcass.
- `making-joints/depth-limit`: **holds**. No cut in the model; no bad-joinery error in the build.
- `making-joints/sliding-lid`: **not applicable**. No lid.
- `mounting-and-bracing/load-stated`: **holds**. `self.port("shelf", ..., load="down")`, `self.port("wall", ..., load="up")` (lines 85, 86).
- `mounting-and-bracing/arm-under-shelf`: **holds**. The shelf port is the arm's flat top (`profile.side["top"]`); no port-obstructed or load-on-brace in the build; render `out/section-xz/shelving-iso.png` shows the arm under the shelf.
- `mounting-and-bracing/brace-below`: **holds**. check "the gusset meets the arm at half its length or more from the wall (typical)": leg 8 + run 100 = 108mm >= 70mm.
- `mounting-and-bracing/arm-length`: **holds**. check "the arm is 2/3 to 3/4 of the shelf's depth (typical)": 140mm of 200mm = 70%.
- `mounting-and-bracing/wall-fixing`: **holds**. Two M5 holes in the leg (`wall_screws`), the top one 15mm below the arm's top (check "the top wall screw is within 15mm of the arm's top"); into the studs, 400mm apart, named in the docstring.
- `mounting-and-bracing/shelf-fixing`: **holds**. `shelf_screws`: two holes up through the arm's top.
- `mounting-and-bracing/hanging`: **not applicable**. A shelf on brackets, not a cabinet or rack hung from a cleat.
- `mounting-and-bracing/print-orientation`: **holds**. SLS is near-isotropic, so the service decides the orientation (docstring); no load-across-layers warning (it runs on fdm only).

## Measurements

- Shelf 200 x 800 x 18mm: `uv run aicad measure parts/shelf_bracket.py "bbox(shelf)" --root P` gives `size (200mm, 800mm, 18mm)`, spanning x 0..200, y -400..400 (the shelf is flush to the wall plane x=0 and the leg's back is at x=0).
- Brackets 400mm apart (stud centres): `bbox(left)` at (70, -200, 70), `bbox(right)` at (70, 200, 70): 400mm centre to centre, symmetric about the shelf (200mm overhang each end).
- Arm 140mm: `bbox(left)` size (140mm, 46mm, 140mm); arm is 140/200 of the depth.
- Shelf sits on the arms: gap() check passes (rests within 0.01mm).

## Friction

- Wanted: to say "5mm wood screw". Had to write: `M5` and `clearance(M5)`. Fix: a wood-screw entry in `aicad catalog` (screw gauge, head, a 5mm wood screw's hole).
- Wanted: to place a shelf over two brackets with `joint()` twice. Had to write: one joint plus `.at()` for the brackets, and a `gap()` for the other. Fix: a note in the assembly docs that a part may be placed by only one joint, and an example of two supports for one part.
- Wanted: to know a joint offset's frame (sign of u). Had to write: a guess, then measure the bbox to correct it. Fix: `aicad help frames` showing a worked joint offset.
- Wanted: a render that shows the brackets under a shelf. Had to write: `--views left,bottom` (the iso and front views from above hide the brackets) and a section. Fix: a default view from below for underside-supported things, or a mention in the render help.
- Wanted: renders of sections kept alongside plain ones. Had to write: `--out out/section-xz`, because a section render overwrites the plain file of the same name. Fix: name section files with the section plane.
- Wanted: a top screw within 15mm of the arm's top whose head clears the arm and fillet. Had to write: an arm of 8mm, a fillet of 2mm and exactly 15mm. Fix: the skill's number and the head clearance conflict for a thick arm or a big fillet; say which wins.
- Wanted: the `unused-port` info to be silent for ports that state a load only. Had to write: leave the infos. Fix: do not report `unused-port` on a port that has a load.

## Renders

- `docs/superpowers/practice/m2d/round-1/shelf_bracket-2/out/shelving-iso.png` (from above: the shelf hides the brackets)
- `docs/superpowers/practice/m2d/round-1/shelf_bracket-2/out/shelving-front.png`
- `docs/superpowers/practice/m2d/round-1/shelf_bracket-2/out/shelving-left.png` (the wall side, with the screw holes)
- `docs/superpowers/practice/m2d/round-1/shelf_bracket-2/out/shelving-bottom.png`
- `docs/superpowers/practice/m2d/round-1/shelf_bracket-2/out/section-xz/shelving-iso.png` (section through the left bracket: arm, gusset, shelf)
- `docs/superpowers/practice/m2d/round-1/shelf_bracket-2/out/section-xz/shelving-right.png`
