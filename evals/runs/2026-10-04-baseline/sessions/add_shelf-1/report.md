# Bookcase, third shelf added (session add_shelf-1): none (workshop furniture), pine with a plywood back

## Result

- **Builds:** yes. No error and no `deprecated` diagnostic. `aicad test` reports "ok — 1 part passed".
- **Checks passing:** 16/16. These are 4 `no_interference` pairs per side (shelves, top and back against each side), an equal-openings check, a dado-cut-in-both-sides check for every housed shelf, a 240mm-book opening check, the 750mm span check, the skirt check, and the wall-strap check.
- **Warnings:** none.
- **Edit->build cycles:** 2. The first edit made the shelf count a parameter, spaced the shelves evenly, and updated the docstring and the checks. The second replaced a clumsy `isinstance` check with `all(hasattr(...))`. Neither cycle had a failure.
- **Skills the final build lists:** designing-an-object, making-joints
- **Matches the conventional design:** yes. The new shelf is the same thing as the existing two: a `Shelf` part in a 6mm dado in both sides. The back stays in rebates and the top stays in rebates. The outside size is unchanged.

## Design

**Starting project.** It was a casework bookcase. Two pine sides run from the floor to the top. A bottom shelf sits on a 60mm skirt, with one more shelf halfway up. A pine top is in rebates across the sides' top ends. A 6mm plywood back is in rebates on the sides' back edges.

**Pieces and joints.**
- Two sides (pine): the dado housings and rebates are cut into them, and they stand on the floor.
- Three shelves (pine): each is 576 x 244 x 18mm, housed in a dado 6mm deep in each side. This is `wood.dado`, six calls (`housing_{0..2}_{l,r}`), and the shelves are carried on the sides' own material.
- Top (pine): 582 x 244 x 18mm, in rebates across each side's top end.
- Back (plywood): 582 x 840 x 6mm, in rebates on each side's back edge.

**Options.**
- **Placement, rejected.** The new shelf could go in the middle of the biggest opening, leaving the old shelf where it was. The 393mm openings would become 393mm plus two of about 187mm, and a 240mm hardback does not fit a 187mm opening.
- **Placement, chosen.** Three shelves evenly spaced, which moves the old middle shelf. The user said the wood is not cut yet, so moving it costs nothing. This gives three 256mm openings that all take a 240mm hardback. The bottom shelf stays on its 60mm skirt.
- **Joint, rejected.** Adjustable pins would be a different method from the other shelves, and the user asked for "the same way".
- **Case size, rejected.** A taller case would not fit "the same spot in the hall", so the outside size stays 600 x 250 x 900mm.
- **`aicad compare`.** I did not use it. The new shelf has only one plausible structure (the dado), so there are no two structures to compare. This is stated in the docstring as the rejected pins option.

**Code change.**
- `Bookcase.undersides()` now takes a `housed = 3` plain class attribute, which counts the fixed shelves including the bottom one. It computes equal openings: `(space - (housed-1)*board)/housed`.
- The docstring's intake, options, casework convention and bill of materials now say three shelves. They record that the user gave "add one shelf", "same spot", "same way", and "uncut wood".
- The even spacing is marked assumed.
- Two new checks were added: the openings are equal to 1mm, and every housed shelf has a dado in both sides.
- `project.toml` is untouched, as are the Side, Shelf and Back parts.

**Departures from a skill's convention.** None.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake block records the purpose, the load (about 20kg a shelf), plain or painted, the constraints and the tools. It also records the change itself, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists the placement options (middle of the big opening, rejected, against three evenly spaced, chosen, with numbers) and the joint options (dado against pins). Dado against pins is not a structural fork needing a model, so no `aicad compare` was run.
- `designing-an-object/pieces`: **holds**. Side, Shelf and Back are each a Part. The Bookcase Assembly places them with `.at()` and `.at_each()`. Process is `none` from project.toml, and each part has its own material: pine for the sides, shelves and top, plywood for the back.
- `designing-an-object/loads`: **holds**. `Side.foot` has `load="up"` on `panel.bottom`. `Shelf.books` has `load="down"` on `board.top`, and the top uses the same Shelf class. The build shows no `load-unsupported` warning.
- `designing-an-object/skills-answered`: **holds**. This section answers every item of both listed skills.
- `designing-an-object/checks-pass`: **holds**. `aicad build parts/bookcase.py` gives "ok — 16 checks passed" and no warnings. `aicad test` passes.
- `designing-an-object/measured`: **holds**. See Measurements: 600 x 250 x 900mm, and every opening 256mm.
- `designing-an-object/explained`: **holds**. See Design: no departure from a skill's convention.
- `making-joints/corner-joint`: **holds**. Every carcass corner is a named kit joint: the dado, `wood.dado`, for the shelves (6 calls) and the rebate, `wood.rebate`, for the top (2 calls) and the back (2 calls). No butt is used.
- `making-joints/plywood-corner`: **holds**. The only plywood piece is the back, and it sits in `wood.rebate` on both sides (`back_l`, `back_r`).
- `making-joints/bottom-groove`: **not applicable**. A bookcase has no box or drawer bottom. The bottom shelf is a loaded fixed shelf, covered by shelf-housed.
- `making-joints/shelf-housed`: **holds**. All three shelves are in `wood.dado` on both sides (`housing_0..2_l/r`, shown by `aicad inspect`). The bottom shelf's underside is 60mm off the floor, so the sides run past it by the skirt. Check: "the sides run 10mm or more past the bottom shelf" passes. `aicad measure parts/bookcase.py "bbox(bookcase.shelves[0])"` gives z 60 to 78mm. It is in a dado, not an end rebate. The top is in the rebate and carries no load.
- `making-joints/back-rebated`: **holds**. The back sits in `wood.rebate` on both sides (`back_l`, `back_r`).
- `making-joints/depth-limit`: **holds**. The build has no `bad-joinery` error. The dado depth is `wood.dado_depth(18mm)` = 6mm and the rebate depth is `wood.rebate_depth(18mm)` = 9mm. Both use the kit's typical depths. The build reports no error.
- `making-joints/sliding-lid`: **not applicable**. The bookcase has no lid.
- `making-joints/hinged-lid`: **not applicable**. The bookcase has no lid.
- `making-joints/front-rail`: **not applicable**. The bookcase has no front rail.

## Measurements

- 900mm tall, 600mm wide and 250mm deep, the same spot in the hall. `aicad measure parts/bookcase.py "bbox(bookcase)" --root <project>` gives min (-300, -125, 0), max (300, 125, 900), size (600mm, 250mm, 900mm). It matches.
- Three fixed shelves. `bbox(bookcase.shelves[0])`, `[1]` and `[2]` give underside z 60, 334 and 608mm, each 18mm thick, 576 x 244mm. The shelf count is also checked by `aicad inspect`, which lists `housing_0..2_l/r`.
- Equal openings, so the new shelf is like the others:
  - `distance(bookcase.shelves[0].board.top, bookcase.shelves[1].board.bottom)` = 256mm
  - `distance(bookcase.shelves[1].board.top, bookcase.shelves[2].board.bottom)` = 256mm
  - `distance(bookcase.shelves[2].board.top, bookcase.top.board.bottom)` = 256mm
  - Each takes the 240mm hardback, and the `check()` for it passes.
- The shelf span is 564mm between the sides, within the 750mm limit for an 18mm pine shelf under books.
- `mass(bookcase)` = 11614.7g.

## Friction

- Wanted: to know whether a plain integer class attribute (`housed = 3`) on an Assembly is the intended way to parametrise a count. Had to write: I tried it and it built, but the README and skills say nothing about non-Length params. Fix: one line in the README or the designing skill saying whether an int attribute is a param, and that `-o` cannot override it.
- Wanted: a `yz` section through a side to see the dado depth. Had to write: I ran `--section yz:-291` and got a thin grey sliver that shows nothing, because the plane runs through the side's own face. I used `xz:0` for the dados' depth and `xy:343` for the back's rebate. Fix: the render help or `making-joints` could say which plane and offset show a dado in a side, for example `xz:0` for a carcass.
- Wanted: for `aicad inspect`, a listing of the joints for a given part with a count. Had to write: I counted the `housing_*` lines by eye. Fix: a count line per joint kit call in inspect, or in the build summary.
- Wanted: to see the dado cuts in the sides in the iso render. Had to write: the default iso shows the plywood back and the sides' outsides only, so the shelves are not visible. Fix: a default iso view from the front, or a note in the render help that `--views` takes a rear or front iso.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/add_shelf-1/project/out/bookcase-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/add_shelf-1/project/out/bookcase-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/add_shelf-1/project/out/bookcase-front-section-xz.png` (the three dados in both sides, the top rebates and the 256mm openings)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/add_shelf-1/project/out/bookcase-iso-section-xz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/add_shelf-1/project/out/bookcase-top-section-xz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/add_shelf-1/project/out/bookcase-top-section-xy-343mm.png` (through the middle shelf, with the dados and the back's rebate)