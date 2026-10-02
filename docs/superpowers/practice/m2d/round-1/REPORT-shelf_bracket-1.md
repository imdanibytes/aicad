# Shelf bracket (shelf_bracket, attempt 1, round 1): SLS, nylon (PA12)

## Result

- **Builds:** yes
- **Checks passing:** 7/7 (min_wall, arm 2/3 to 3/4 of the shelf depth, brace meets arm at half its length or more, top wall screw within 15mm of the arm top, top screw head clears the arm underside, screw heads clear the web, arm >= 6mm); `uv run aicad test` passes
- **Warnings:** none
- **Edit->build cycles:** 0 (the first build was clean; the design follows `examples/wall_bracket.py`)
- **Skills the final build lists:** designing-an-object, fitting-parts, mounting-and-bracing
- **Matches the conventional design:** yes. An L with a solid gusset below the arm, two wall screws and two shelf screws, arm 145mm of a 200mm shelf.

## Design

One part (sls, nylon): a 6mm wall leg 120mm tall, an 8mm arm 145mm long (0.725 of 200mm), 40mm wide, with a 4mm inside fillet and a solid triangular gusset web (8mm thick, 100mm run, 90mm rise) on one side face. Two 5mm-screw holes through the leg (top one 14mm below the arm's top, the other 30mm up from the foot) and two up through the arm for the shelf, all `clearance(M5)` beside the web. Make two, at the studs 400mm apart.

Options: (1) L plus solid gusset (chosen: shelf deeper than 150mm with books); (2) a bare L (bends at the corner); (3) a slim strut (wrong for the load). SLS is near-isotropic, so no print orientation is chosen; the service decides how it is packed. The part is modelled with +y up in use.

Departures from a skill's convention: none. The gusset is off-centre on a side face, as in the wall_bracket example; for SLS this is not needed for printing, only to keep the screws clear.

## Check items

- `designing-an-object/intake`: **holds**. The docstring of `parts/shelf_bracket.py` lists each constraint, marked given or assumed.
- `designing-an-object/options`: **holds**. Three options and the choice are in the docstring.
- `designing-an-object/pieces`: **holds**. One physical piece, one Part; `process = "sls"`, `material = "nylon"` in project.toml.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows shelf load -y and wall load +y.
- `designing-an-object/skills-answered`: **holds**. This section.
- `designing-an-object/checks-pass`: **holds**. Build: ok, 7 checks passed, no warnings.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Design section.
- `fitting-parts/from-mating-part`: **holds**. Every hole is `Holes(clearance(self.screw))`, with `screw: Bolt = M5` (M5 clearance for a 5mm wood screw).
- `fitting-parts/plug-envelope`: **not applicable**. No connector.
- `fitting-parts/reach`: **not applicable**. No plug; no opening-too-small warning in the build.
- `fitting-parts/bearing-seat`: **not applicable**. No bearing.
- `fitting-parts/insert-boss`: **not applicable**. No heat-set insert or self-tapping boss; the screws are wood screws in clearance holes.
- `fitting-parts/press-stated`: **not applicable**. No press fit.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in.
- `mounting-and-bracing/load-stated`: **holds**. `port("shelf", ..., load="-y")` and `port("wall", ..., load="+y")`.
- `mounting-and-bracing/arm-under-shelf`: **holds**. The shelf port is the arm's top face; nothing stands on it; no port-obstructed or load-on-brace warning. Render: `out/shelf_bracket-iso.png`, `-front.png`.
- `mounting-and-bracing/brace-below`: **holds**. check "the brace meets the arm at half its length or more from the wall": leg+run = 106mm >= 72.5mm.
- `mounting-and-bracing/arm-length`: **holds**. check: 145mm is within 133.3 to 150mm.
- `mounting-and-bracing/wall-fixing`: **holds**. Two holes in the leg, the top 14mm below the arm's top (check); the docstring says studs at 400mm centres.
- `mounting-and-bracing/shelf-fixing`: **holds**. Two holes up through the arm (`shelf_screws`).
- `mounting-and-bracing/hanging`: **not applicable**. A bracket, not a cabinet or rack.
- `mounting-and-bracing/print-orientation`: **holds**. SLS is near-isotropic; the service decides the orientation (stated in the docstring); no load-across-layers warning.

## Measurements

- Shelf depth 200mm, arm 145mm: `uv run aicad measure parts/shelf_bracket.py "bbox(shelf_bracket)" --root P` gives size (145mm, 120mm, 40mm).
- Arm thickness: `distance(shelf_bracket.profile.side[top], shelf_bracket.profile.side[under])` = 8mm.
- The 18mm shelf thickness and 800mm length are not part of the bracket; stated in the docstring only.

## Friction

- Wanted: a section render saved under its own name. Had to write: `--section xy:23` rendered, but wrote the same `shelf_bracket-iso.png`, replacing the plain iso. Fix: name section files by the plane, or print the path distinct.
- Wanted: the pine shelf in the model to check the shelf-to-arm fit (an assembly with a Plank). Had to write: only the bracket; the shelf dimensions are in the docstring. Fix: an example of a bought-in or wooden mating part in a one-bracket project.
- Wanted: no example for an SLS part; wall_bracket is FDM. Had to write: copied it and changed the process. Fix: the SLS note in mounting-and-bracing is good; an SLS minimum wall guide would help (no number was found for nylon wall thickness).

## Renders

- `docs/superpowers/practice/m2d/round-1/shelf_bracket-1/out/shelf_bracket-iso.png`
- `docs/superpowers/practice/m2d/round-1/shelf_bracket-1/out/shelf_bracket-front.png`
- `docs/superpowers/practice/m2d/round-1/shelf_bracket-1/out/shelf_bracket-top.png`
