# Shelf brackets (shelf_bracket, attempt 2, round 2): SLS, nylon (PA12)

Model: sonnet.

## Result

- **Builds:** yes
- **Checks passing:** 30/30 (`uv run aicad build parts/shelf_bracket.py --root P`: ok, 30 checks passed; `uv run aicad test P`: 1 part passed). The checks are, per bracket (x2, as instances): `min_wall`, arm 2/3 to 3/4 of the shelf depth, brace meets the arm at half its length or more, brace about 45deg, top wall screws within 15mm of the arm's top, screw heads clear the web, shelf screws between leg and tip, shelf screws do not break through the shelf, shelf screws bite 12mm or more, bracket on one 45mm stud; and in the assembly: `no_interference` bracket/shelf and bracket/stud (x2), `gap` shelf to arm and bracket back to stud face (x2, at most 0.1mm), spacing 800mm or less, studs 400mm apart.
- **Warnings:** none. Four `unused-port` infos (the two hole-pattern ports on each bracket, `fixings` and `shelf_fixings`) are allowed narrowly with `self.allow("unused-port", ..., on=port)`: the screws are bought in, so no part is jointed to the holes.
- **Edit->build cycles:** 2. The first build was clean (all 28 checks, four unused-port infos). The second added the allows, made the shelf-screw position and length parameters, and replaced a duplicate check with checks computed from them. No failures; the first build needed no fix (the skill's example and the `aicad help frames` rules for u/v were enough).
- **Skills the final build lists:** designing-an-object, fitting-parts, making-joints, mounting-and-bracing
- **Matches the conventional design:** yes, apart from one departure forced by the user's layout (below). A right-angled L with a solid gusset web under the arm, arm 140mm (0.7 of 200mm), a 130mm leg with four screws, two screws up through the arm.

## Design

Pieces (parts/shelf_bracket.py, the assembly `ShelfOnBrackets`, modelled as mounted: z up, x out of the wall, the wall at x = 0):

- `Bracket` x 2: sls, nylon (PA12). One `Sketch.path` L profile with a key on each edge (`top`, `back`, ...), 40mm wide, 8mm leg and arm, a 4mm fillet in the inside corner; a second `Extrude` is the 8mm solid gusset web (100mm along the arm, 90mm down the leg), centred across the width. Four M5 clearance holes through the leg, either side of the web (two high, two low), two up through the arm. Ports: `shelf` (the arm's flat top, `load="down"`), `wall` (the leg's back, `load="up"`), and the hole patterns `fixings` and `shelf_fixings` (`hardware=M5`).
- `Shelf`: none, pine, 800 x 200 x 18mm; rests on the arms and is screwed up into from below. Ports `underside` (`load="up"`) and `books` (`load="down"`).
- `Stud` x 2: none, pine, 45 x 95mm, 400mm apart (the user's), the brackets' backs against their faces.
- Bought in, named in the docstring: 8 x 5 x 40mm wood screws into the studs, 4 x 5 x 25mm wood screws into the shelf.

Options: (1) an L with a solid gusset web, chosen (the conventional bracket; a 200mm shelf with books is beyond light decor); (2) a bare L, rejected (the inside corner carries all the bending); (3) a slim diagonal strut, rejected (a printed brace is a solid web, per the skill).

Departure from a convention: the end overhang of about a quarter of the span or less (`mounting-and-bracing/resources/numbers.md`, not a Check item). The user said two brackets on studs 400mm apart under an 800mm shelf, which makes the overhang 200mm at each end, half the span. I kept the user's layout and said so in the docstring; shortening the shelf to about 600mm would meet the rule. No other departure. Print orientation: the part is SLS, so it is modelled as it hangs, with no `print_direction`, and the docstring says the service decides its orientation.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake lists purpose, load, shelf, wall, fixings, process and material, looks, each marked given or assumed (parts/shelf_bracket.py, lines 3 to 17).
- `designing-an-object/options`: **holds**. Three options and the chosen one with its reason, in the docstring.
- `designing-an-object/pieces`: **holds**. `Bracket` (sls, nylon), `Shelf` and `Stud` (none, pine) each set `process` and `material`; `aicad inspect` shows them; `ShelfOnBrackets` is an `Assembly` placing them with `.at()`.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows `bracket_a.shelf` load -z (down), `bracket_a.wall` load +z (up), `shelf.underside` +z (up), `shelf.books` -z (down), `stud_a.face` -z (down). The two hole-pattern ports (`fixings`, `shelf_fixings`) take no `load=`; the same interfaces are stated on the face ports `wall` and `shelf`.
- `designing-an-object/skills-answered`: **holds**. This section.
- `designing-an-object/checks-pass`: **holds**. `uv run aicad build ...`: ok, 30 checks passed; `uv run aicad test P`: 1 part passed; no warnings; the four `unused-port` infos are allowed on their ports with a reason.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Design section above (the overhang departure).
- `fitting-parts/from-mating-part`: **holds**. Every hole is `Holes(clearance(self.screw), ...)` with `screw: Bolt = M5`; `aicad measure parts/shelf_bracket.py "bracket_a.wall_screws.wall.diameter"` gives 5.7mm, and the same for `shelf_screws`.
- `fitting-parts/plug-envelope`: **not applicable**. No connector or Plug.
- `fitting-parts/reach`: **holds**. No `opening-too-small` warning in the build (no Plug).
- `fitting-parts/bearing-seat`: **not applicable**. No bearing.
- `fitting-parts/insert-boss`: **not applicable**. No heat-set insert; the holes are through clearance holes for wood screws that screw into the pine, not into the nylon.
- `fitting-parts/press-stated`: **not applicable**. No press fit.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in; the shelf rests on the arms and is screwed.
- `making-joints/corner-joint`: **not applicable**. No box or carcass corner: a single board on two brackets, two studs.
- `making-joints/plywood-corner`: **not applicable**. No plywood.
- `making-joints/bottom-groove`: **not applicable**. No box or drawer.
- `making-joints/shelf-housed`: **holds**, on a named support. The shelf is not fixed into a carcass; it rests on and is screwed to the brackets' arms (`gap(bracket_a.shelf, shelf.underside, at_most=0.1mm)`, same for bracket_b: passes).
- `making-joints/back-rebated`: **not applicable**. No carcass.
- `making-joints/depth-limit`: **holds**. The build has no `bad-joinery` error; no groove, dado or rebate is cut.
- `making-joints/sliding-lid`: **not applicable**. No lid.
- `making-joints/hinged-lid`: **not applicable**. No lid.
- `mounting-and-bracing/load-stated`: **holds**. Each carrying or carried port states its load (see `loads` above; `aicad inspect`).
- `mounting-and-bracing/arm-under-shelf`: **holds**. The shelf port is the arm's flat top (`profile.side["top"]`, `load="down"`); no `port-obstructed` or `load-on-brace` in the build; `iso` render of the bracket alone: `out/bracket/shelf_on_brackets.bracket_a-iso.png`.
- `mounting-and-bracing/brace-below`: **holds**. The gusset is the triangle below the arm underside (`self.gusset`); the check "the brace meets the arm at half its length or more from the wall" passes (leg 8 + run 100 = 108mm against half of 140 = 70mm); section `out/section-xz-y-200-front.png`.
- `mounting-and-bracing/arm-length`: **holds**. Check "the arm is 2/3 to 3/4 of the shelf's depth (typical)": 140mm of 200mm; `aicad measure ... "bbox(bracket_a)"` size 140 x 40 x 130mm.
- `mounting-and-bracing/wall-fixing`: **holds**. Four screws in the leg (`wall_screws`, `aicad inspect`: pattern, 4 holes), the top two within 15mm of the arm's top: check "the top wall screws are within 15mm of the arm's top (typical)" passes (14.75mm). Into studs: the studs are the wall (`Stud`), 45mm wide, the bracket is 40mm wide (check "the bracket sits on one 45mm stud"); `gap(bracket_a.wall, stud_a.face)` passes. No anchors needed; the BOM says so.
- `mounting-and-bracing/shelf-fixing`: **holds**. Two holes up through the arm (`shelf_screws`, 4 + 2 holes in `aicad inspect`); the 25mm screws bite 17mm into the 18mm board (checks "do not break through" and "bite 12mm or more" pass).
- `mounting-and-bracing/hanging`: **not applicable**. A shelf on brackets, not a wall-hung cabinet or rack.
- `mounting-and-bracing/print-orientation`: **holds**. The part is SLS: near-isotropic, the service decides its orientation (said in the docstring); no `load-across-layers` warning (the lint runs only on fdm).

## Measurements

- Shelf 200mm deep, 18mm thick, about 800mm long: `uv run aicad measure parts/shelf_bracket.py "bbox(shelf)" --root P` gives size (200mm, 800mm, 18mm).
- Brackets 400mm apart (the stud spacing): `"bbox(bracket_a)"` at (70, -200, 65) and `"bbox(bracket_b)"` at (70, 200, 65): centres 400mm apart; their edges: `"distance(bracket_a.shelf, bracket_b.shelf)"` = 360mm (40mm wide each).
- Arm 140mm (0.7 of the depth): `"bbox(bracket_a)"` size (140mm, 40mm, 130mm).
- Screw holes 5mm wood screws: `"bracket_a.wall_screws.wall.diameter"` = 5.7mm; `"bracket_a.shelf_screws.wall.diameter"` = 5.7mm.
- Shelf on the arms: `"distance(shelf.underside, bracket_a.shelf)"` = 0mm.
- Bracket mass: `"mass(bracket_a)"` = 119.9g.

## Friction

- Wanted: to joint the bought-in screws (or the shelf) to the bracket's hole-pattern ports, so that `fixings` and `shelf_fixings` are used. Had to write: two `self.allow("unused-port", ...)` per bracket, on each port, because screws are not modelled as parts. Fix: say in the skills (`fitting-parts` or `mounting-and-bracing`) what to do with a hole-pattern port whose screws are bought in, in an assembly: allow it, or leave the port out.
- Wanted: a check that the end overhang is a quarter of the span or less (`mounting-and-bracing/resources/numbers.md`). Had to write: nothing; the user's answers (two brackets 400mm apart, shelf about 800mm) give half the span, and the skill does not say whether the user's layout or the rule wins, and no Check item carries it. Fix: a Check item or a line in the skill's decisions for "the user's layout breaks a rule of thumb".
- Wanted: to model the studs as the wall in a real stud wall (a plasterboard sheet in front of the studs, a shelf flush on the board). Had to write: two bare timber `Stud` parts the brackets' backs touch, with no plasterboard. Fix: none needed; stated in the docstring.
- Wanted: to know the hole diameter `clearance(M5)` returns under a `[fits] clearance = "0.2mm"` for an SLS part (it gave 5.7mm, not the catalog's 5.8mm normal). Had to write: a measure to find out. Fix: `aicad catalog M5` could show the project's resulting `clearance()` hole.
- Wanted: to see the web and screw holes from below, without the shelf hiding the brackets. Had to write: renders of the bracket alone (`--part bracket_a`) and a `--section xz:-200` that overwrote the `front` render (same file name; I renamed it). Fix: a section render should have its own file name.

## Renders

- `docs/superpowers/practice/m2d/round-2/shelf_bracket-2/out/shelf_on_brackets-iso.png`
- `docs/superpowers/practice/m2d/round-2/shelf_bracket-2/out/shelf_on_brackets-front.png`
- `docs/superpowers/practice/m2d/round-2/shelf_bracket-2/out/shelf_on_brackets-right.png`
- `docs/superpowers/practice/m2d/round-2/shelf_bracket-2/out/shelf_on_brackets-bottom.png`
- `docs/superpowers/practice/m2d/round-2/shelf_bracket-2/out/section-xz-y-200-front.png` (a section `--section xz:-200` through the middle of bracket_a: the L, the gusset web, the shelf on the arm, the stud)
- `docs/superpowers/practice/m2d/round-2/shelf_bracket-2/out/sec/shelf_on_brackets-iso.png` (a section `yz:60`)
- `docs/superpowers/practice/m2d/round-2/shelf_bracket-2/out/bracket/shelf_on_brackets.bracket_a-iso.png` and `.../shelf_on_brackets.bracket_a-bottom.png` (one bracket alone)
