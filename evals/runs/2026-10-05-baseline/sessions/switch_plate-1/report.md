# Switch plate (session switch_plate-1): fdm, PETG

## Result

- **Builds:** yes. `aicad build parts/switch_plate.py` is ok, no error, no `deprecated` diagnostic. `aicad test <project>` passes ("1 part passed").
- **Checks passing:** 7/7 (`min_wall()`; head bears on a ring of 1mm or more; plate 2mm or more under a screw load; web between hole and opening 2mm or more; opening corners rounded 1mm or more; head clears the plate's end by 3mm or more; bed chamfer 0.4 to 0.5mm).
- **Warnings:** none. No `allow()` is used.
- **Edit->build cycles:** 5.
  - Cycle 1: main part, built clean first time.
  - Option file, `options/switch_plate_csk.py`: `import-error` on `from switch_plate import ...`. Fixed to `from parts.switch_plate import ...`, copied from `examples/enclosure/parts/enclosure.py`.
  - Option file: `no-effect`, "body.start and screws.wall share no edge". My bed chamfer had already replaced the front face's hole rims. Fixed by adding a `seat()` hook in the main part, called before the bed chamfer, and overriding it in the option. This was the one structural edit to the main part.
  - Option file: now builds, but fails its own 2mm-under-head check and gives 2 `potential-overhang` warnings. That is the result of the option, so I moved it to `options/`.
  - Last cycle: docstring edit only, with the compare numbers.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, fitting-parts. I also read working-to-a-standard by name. The countersunk option's build also listed mounting-and-bracing, but the final build does not.
- **Matches the conventional design:** partially. It is the conventional flat 1-gang plate: 2-3/4 x 4-1/2 in, toggle opening, two screws at 3.281 in centres, rounded corners, flat back. Short of yes for two reasons.
  - The guidance and the language: the plate's sizes are typical values from my memory of wall plate datasheets, not from a document or catalog. Nothing in aicad's sources gives wall plate sizes. They are marked typical in the docstring, and the user should check the opening and screw spacing against the old plate.
  - The language: white, a colour, is not a model property, so it is only in the docstring.

## Design

- **Piece:** one `Part`, `SwitchPlate`, fdm and PETG (project default, in `project.toml`). It is screwed to the switch's strap by two bought-in #6-32 x 1/2 in screws from the old plate. These are in the bill of materials and modelled as clearance holes, not as parts.
- **Shape:**
  - Rounded-rectangle body, 69.85 x 114.3 x 3mm, with 4mm outline corners.
  - Toggle opening 10.612 x 24.100mm, from 0.406 x 0.937 in plus the printer's 0.3mm via `fit()`, with 1.5mm corners.
  - Two screw holes, 4.2mm, from `clearance()` of a custom `Bolt` for #6-32 (3.505mm major diameter, 6.9mm head, ISO 273 as for 3.5mm), at ±41.67mm on the centre line.
  - 0.4mm chamfer on the bed face's edges, including the opening and holes. The back's outline edge is left sharp, because it mates flat with the wall.
- **Print orientation:** front face on the bed (largest flat face, visible, smoothest), back up against the wall. Nothing needs support, because the opening and holes are upright walls. `print_direction = [0,0,1]`. The screws' clamp is compression square into the layers, not a bend across them.
- **Options:**
  1. Flat plate, screw heads proud on a flat seat. This is the conventional one, and what I chose.
  2. Holes countersunk 90deg, heads flush, built in `options/switch_plate_csk.py` as a subclass.
  - `aicad compare parts/switch_plate.py options/switch_plate_csk.py`:

    | | flat | countersunk |
    |---|---|---|
    | size | 69.85 x 114.3 x 3mm | 69.85 x 114.3 x 3mm |
    | mass | 29.2471g | 29.2098g |
    | checks | 7/7 | 7/8 |
    | lints | none | `potential-overhang` x2 |

  - The countersunk option fails "2mm or more of plate stays under a countersunk head": 3mm less the 1.35mm cone leaves 1.65mm. The overhang warning comes from the bed chamfer on the cone's rim (67.5deg).
  - Why I chose flat: the flat seat has no wedge and keeps full thickness under the head. A wedging head is the usual cause of the cracking the user is worried about. The option stays in `options/`, not `parts/`, because it does not build clean.
- **Not cracking** (the user's constraint, stated in the docstring):
  - flat seat, no cone;
  - 4.2mm clearance holes, so the screw is never gripped;
  - head 6.9mm over a 4.2mm hole, bearing on a 1.35mm ring all round;
  - 1.5mm opening corners;
  - 3mm plate (2mm or more where a screw load goes through);
  - PETG, not PLA.
- **Departures:**
  - working-to-a-standard: values are typical, not from the document, said so in the docstring.
  - fitting-parts: the opening is the commercial toggle opening, which is itself the mating size, plus the printer's allowance. It is not sized from a catalog part.
  - Loads: the plate is a cover, and a lid resting on its box needs no `load=`. I stated one anyway, on the back, `load="down"` in the part's own axes (print orientation, back up, so the wall's force points -z). I did this because the wall presses on it through the screws' clamp.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake block has purpose, load, plain or fancy, sizes, fixings, process and material, flat-against-wall and no-crack, each marked given or assumed.
- `designing-an-object/options`: **holds**. Two options are listed with the chosen one and why. Both are modelled (`parts/switch_plate.py`, `options/switch_plate_csk.py`). The why cites the `aicad compare` numbers above (mass, 7/7 against 7/8, the overhang lint).
- `designing-an-object/pieces`: **holds**. One physical piece, one Part, with fdm and PETG from `[project]`. `aicad inspect parts/switch_plate.py` shows "process fdm (project default) material petg". No Assembly is needed.
- `designing-an-object/loads`: **holds**. `inspect` shows `port switch_plate.wall -> body.end load -z (down)` and `port switch_plate.fixings -> screws hardware 6-32, pattern, 2 holes`, which takes no `load=`. The load is on a face port at the same interface. The build has no `load-unsupported`, `load-unstated`, `load-on-brace` or `load-across-layers` warning.
- `designing-an-object/skills-answered`: **holds**. This list answers every item of every listed skill.
- `designing-an-object/checks-pass`: **holds**. Build ok with 7 checks passed and no warnings; `aicad test` passes.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The Design section and the docstring's "Departures" paragraph.
- `designing-for-fdm/orientation`: **holds**. The docstring's "Orientation" paragraph says the front face is on the bed because it is the largest flat and visible face, with no support. It is modelled that way up, `print_direction = [0,0,1]` in `project.toml`, and rendered in `out/switch_plate-bottom.png`.
- `designing-for-fdm/layers`: **holds**. The plate does not hook, clamp or flex in service. The screws' clamp is compression square into the layers, and any bowing is in-plane tension along the layers. The build has no `load-across-layers` warning.
- `designing-for-fdm/bed-face`: **holds**. The front face is one flat face, 7505.71mm² (`aicad measure parts/switch_plate.py "switch_plate.body.start.area"`). The bbox z-min is 0 (`bbox(switch_plate)`), so nothing reaches below it. Render: `out/switch_plate-bottom.png`.
- `designing-for-fdm/overhangs`: **holds**. There is no `potential-overhang` warning and no `allow()`. The opening, holes and outline are upright walls.
- `designing-for-fdm/round-tops`: **holds**. The holes are 4.2mm, under the 5mm max_round_top, and the opening is rectangular with 1.5mm corners. The holes and opening stand upright in the print (axis along z), so no round top forms.
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof anywhere (see the `overhangs` item).
- `designing-for-fdm/walls`: **holds**. `min_wall()` passes. The thinnest wall is the 3mm plate, with no `thin-wall` warning. The plate is 3mm everywhere, which is uniform. The check "2mm or more where a screw load goes through" passes.
- `designing-for-fdm/hollow`: **not applicable**. There is no pocket or hollow over a base.
- `designing-for-fdm/corners`: **holds**. The opening's inside corners are 1.5mm, with a check named for it. The outline's outside corners are 4mm.
- `designing-for-fdm/flex`: **not applicable**. There is no snap, clip or jaw. The plate is meant to stay flat.
- `designing-for-fdm/bed-chamfer`: **holds**. `Chamfer(0.4mm, edges_of=self.body.start)` (line `self.edge = ...`), with a check that it is 0.4 to 0.5mm. The measured bbox of the opening starts at z=0.4, after the chamfer. The back's outline edge is left sharp because it mates flat with the wall, and the docstring says so.
- `designing-for-fdm/standard`: **holds**, with a caveat. Every dimension is a named constant marked typical with its source (`PLATE_WIDTH`, `PLATE_HEIGHT`, `SCREW_PITCH`, `OPENING_W`, `OPENING_H`, `SCREW_6_32`) in `parts/switch_plate.py`. The document itself was unavailable, which the docstring says.
- `fitting-parts/from-mating-part`: **holds**. The holes are `clearance(self.screw)` of a #6-32 `Bolt`. The opening is `fit(OPENING_W, "clearance")` and `fit(OPENING_H, "clearance")`. No bare round number is used for a hole.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector or Plug.
- `fitting-parts/reach`: **holds**. There is no `opening-too-small` warning (no plugs).
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no insert or boss. The screws are #6-32 machine screws into the switch's own tapped strap.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in. The plate is screwed flat to the wall.

## Measurements

The user gave no numeric sizes, only "ordinary single toggle switch, US, the two screws from the old plate". These are the sizes I assumed, measured on the built model:

- Screw centre-to-centre, 3.281 in = 83.337mm. `aicad measure parts/switch_plate.py "switch_plate.screws[0].center"` gives (0, -41.6687, 1.7)mm, and `[1]` gives (0, 41.6687, 1.7)mm, so 2 x 41.6687 = 83.337mm. `"bbox(switch_plate.screws)"` has size y 87.5374mm, which is 83.337 + 4.2.
- Screw hole diameter, 4.2mm. `"switch_plate.screws.wall.diameter"` = 4.2mm. This is 3.9mm ISO 273 normal for a 3.5mm screw plus 0.3mm.
- Toggle opening, 10.612 x 24.100mm. `"bbox(switch_plate.opening)"` has size (10.6124, 24.0998)mm. This is 0.406 in + 0.3mm and 0.937 in + 0.3mm. `distance(switch_plate.opening.side[0], switch_plate.opening.side[2])` = 24.0998mm, and `side[1]` to `side[3]` = 10.6124mm.
- Plate, 2.75 x 4.5 x 0.118 in. `"bbox(switch_plate)"` gives size (69.85, 114.3, 3)mm.
- Mass: `"mass(switch_plate)"` = 29.2471g.
- The "sits flat" requirement is shown by the bbox z range 0 to 3mm and the section `out/switch_plate-right-section-yz.png`: a solid 3mm plate, with no feature behind the back.

## Friction

- Wanted: wall plate sizes, the toggle opening and a US 6-32 screw. Had to write: a custom `Bolt(name="6-32", ...)` with `clearances=` and typical plate and opening sizes from memory. Fix: add US hardware (#4 to #10 screws) to the catalog, and a table of wall plate and electrical box sizes (NEMA WD 6) in `working-to-a-standard/resources/numbers.md`. `aicad catalog "6-32"`, `switch` and `wall plate` all return no match.
- Wanted: to know whether `Bolt(clearances=...)` values already include the `[fits]` allowance. Had to write: an inference from the catalog printout (M3 normal 3.7mm = ISO 3.4 + 0.3), then ISO values for 3.5mm. Fix: say in `aicad catalog bolt` that `clearances=` takes the ISO 273 value and `clearance()` adds `[fits]`.
- Wanted: to know whether a flat face-down cover needs `load=`. The skills say a lid needs none, and a hole-pattern port takes none but wants a face port beside it. Had to write: `load="down"` on the back face, in print axes, plus the `fixings` port. Fix: one sentence in `designing-an-object/resources/decisions.md` on a plate or cover clamped to a wall by screws.
- Wanted: to put an option subclass in a second file and import the base. Had to write: `from parts.switch_plate import SwitchPlate`. A plain `from switch_plate import ...` gives `import-error`. Fix: the README says "plain imports between files", but only the enclosure example shows the `parts.` prefix. Say so in the README's Project section.
- Wanted: a hole countersunk after the bed-face chamfer. Had to write: a `seat()` hook ordered before the chamfer, because after `Chamfer(edges_of=body.start)` the hole's rim is no longer `body.start`, and the error says only "share no edge". Fix: a hint that an earlier chamfer replaces the face's edges, or `edges_of` that survives later features.
- Wanted: the default `--views iso,front` to show a flat plate. Had to write: an extra `bottom` render for the bed face and two section renders, since `front` of a 3mm plate is a sliver. Fix: nothing needed. A hint in `designing-for-fdm` to render along the print direction (`--views along-z`) for a flat part would help.
- Wanted: the section render to show a 3mm plate legibly. It is a thin strip at 800x600 and cannot be zoomed. Fix: a `--zoom` or `--region` option, or an auto-fit to the section.
- Wanted: the screws' centre distance as one measurement. Had to write: two `.center` measures, since `distance(feature[0], feature[1])` gives face to face (79.14mm). `bbox(feature)` of a `Holes` after a bed chamfer starts at z=0.4mm, not 0, so the feature's own extent seems to include the chamfer. Fix: document `distance(a.center, b.center)`, or say what `bbox()` of a feature reads after a chamfer.
- Wanted: the filament colour (white) as part of the model. Had to write: a note in the docstring only. Fix: a `color` or `finish` attribute on a part, or a statement that colour is out of scope.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/switch_plate-1/project/out/switch_plate-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/switch_plate-1/project/out/switch_plate-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/switch_plate-1/project/out/switch_plate-back.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/switch_plate-1/project/out/switch_plate-bottom.png` (the bed face)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/switch_plate-1/project/out/switch_plate-along-z.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/switch_plate-1/project/out/switch_plate-right-section-yz.png` (through both screw holes and the opening)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/switch_plate-1/project/out/switch_plate-front-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/switch_plate-1/project/out/switch_plate-front-section-xz.png` (through the opening)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/switch_plate-1/project/out/switch_plate-front-section-xz-41.67mm.png` (across the upper screw hole)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-baseline/sessions/switch_plate-1/project/out/compare/compare.png` (the two options; `compare.md` is beside it)