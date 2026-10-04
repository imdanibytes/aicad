# Bookcase with an added shelf (session add_shelf-2): none (workshop), pine with a plywood back

## Result

- **Builds:** yes (`bin/aicad build parts/bookcase.py --root .../project`: "ok — 16 checks passed", no deprecated diagnostic).
- **Checks passing:** 16/16 (`aicad test` also passes: "ok — 1 part passed"). They are: 14 `no_interference` checks (left and right sides against each of 3 shelves, the top and the back); every opening takes a 240mm book; three fixed shelves in all; openings equal within 0.1mm; shelf span 564mm <= 750mm; skirt >= 10mm; tall case is strapped (the strap is in the BOM).
- **Warnings:** none.
- **Edit->build cycles:** 3. None failed. The first edit (the third shelf, even levels, docstring) was followed by a tidy-up of one clumsy expression before it was ever built, so that build was cycle 1. Cycle 2 added the compare option file and ran compare. Cycle 3 added the two new `check()`s and refreshed the docstring with the compare numbers.
- **Skills the final build lists:** designing-an-object, making-joints
- **Matches the conventional design:** yes. Three fixed shelves in 6mm dados in both 18mm pine sides (like the user's two), the top in a rebate, the 6mm plywood back in rebates, a 60mm skirt under the bottom shelf, and the outside size unchanged at 600 x 250 x 900mm.

## Design

Pieces (every part names its process through `project.toml` `process = "none"` and its own material):
- Left and right sides, pine 18 x 250 x 900mm. Each runs floor to top and has a dado for each of the 3 shelves, a rebate for the top and a rebate for the back. `foot` port `load="up"`.
- 3 shelves (`Shelf`, pine 576 x 244 x 18mm), each in a 6mm dado in both sides (`wood.dado`) and `load="down"` on its top. The new shelf is the same `Shelf` pattern and the same dado as the user's two.
- Top, pine 582 x 244 x 18mm, in a rebate across each side's top end.
- Back, plywood 582 x 840 x 6mm, in a rebate along each side's back edge, glued and pinned to the back edge of each shelf and the top.
- The `Bookcase` Assembly places them. The part file keeps the docstring's intake (given or assumed), the options, the casework convention and the bill of materials.
- Bought-in items are named in the BOM only: wood glue, 25mm panel pins, an anti-tip wall strap.

What changed from the user's project:
- `count: int = 3` and `undersides()` now space the shelves evenly (underside 60, 334 and 608mm; each opening 256mm).
- The docstring has a "The change" block, and the intake lists the user's words as given.
- I added two checks and the option file `options/bookcase_keep_levels.py`.
- Nothing else changed: the sides, top, back, skirt and joints are as the project had them.

Options for where the third shelf goes (both modelled; `aicad compare parts/bookcase.py options/bookcase_keep_levels.py`):
- **(a) Keep the two old levels** (60mm and 471mm) and split the 393mm opening above the upper shelf. The openings come out 393, 187.5 and 187.5mm. Compare: 600 x 250 x 900mm, 11614.7g, 7 parts, 13/14 checks, and it fails "every opening takes a 240mm book".
- **(b) Space all three evenly (chosen).** Openings are 256, 256 and 256mm. Compare: the same size, mass and part count, 14/14 checks at that point (16/16 now with the two checks I added).
- Why (b): the user owns hardbacks as well as paperbacks (the docstring's purpose), and moving a shelf is free while the wood is uncut. The dado, rebate and back are identical in both, so only the levels differ. `compare` reported "differences: none" in parts, params and joints, so the only difference is the failed check. Sheet: `out/compare/compare.md` and `.png`.

Departures from a skill's convention: none. The levels are assumed (the user gave none); the existing middle shelf moves up as a result.

## Check items

- `designing-an-object/intake`: **holds**. The docstring of `parts/bookcase.py` has the intake (purpose, load of about 20kg a shelf, plain and painted, sizes, pine, board sizes, tools), each line marked given or assumed. A "The change" block quotes the user's words, with the third shelf and same-spot size marked given and the even spacing marked assumed.
- `designing-an-object/options`: **holds**. The docstring lists the options: adjustable pins vs dados, a nailed vs rebated back, dowels vs a rebated top, and the third shelf's levels (a) vs (b). The choice and the why are there. Both level options are modelled and cited from `aicad compare` (13/14 vs 14/14 checks, same size and mass). The structural options (dado, rebate, back) are the existing project's choices, kept; there is no second structure for the new shelf, because it is "made the same way".
- `designing-an-object/pieces`: **holds**. One Part per board (`Side` x2, `Shelf` x3, a `Shelf` used as the top, `Back`). Each has a material (pine or plywood) and the project process is `none`. `Bookcase` is an Assembly and has no body of its own.
- `designing-an-object/loads`: **holds**. `aicad inspect` shows the `foot` ports on both sides at `load +z (up)`, and `shelves[0..2].books` at `load -z (down)`. The build has no load-unsupported warning. The top and back carry nothing, so they have no port.
- `designing-an-object/skills-answered`: **holds**. Every item of both skills is answered in this section.
- `designing-an-object/checks-pass`: **holds**. `aicad build` gives "ok — 16 checks passed" with no warnings, and `aicad test` gives "ok — 1 part passed". No `allow()` is used.
- `designing-an-object/measured`: **holds**. See Measurements: 600 x 250 x 900mm.
- `designing-an-object/explained`: **holds**. This report and the docstring say what changed and that there is no departure from a convention. The two assumptions are the even levels and the load.
- `making-joints/corner-joint`: **holds**. Every corner is a named kit joint: `wood.rebate` for the top and the back, `wood.dado` for the shelves (`inspect` lists `top_l`, `top_r`, `back_l`, `back_r`, `housing_0..2_l/r`). There is no `wood.butt`.
- `making-joints/plywood-corner`: **holds**. The only plywood board is the back, and its corners are rebates (`wood.rebate(self.left, self.back)` and the right one, lines 143 and 144).
- `making-joints/bottom-groove`: **not applicable**. A bookcase has no box or drawer bottom. Its lowest shelf is a loaded fixed shelf, covered under `shelf-housed`.
- `making-joints/shelf-housed`: **holds**. All three fixed shelves are in a dado in each side: `housing_{0,1,2}_{l,r}` = `wood.dado(side, shelf)` (6 joints, `aicad inspect`). The dado is 6mm deep, measured: `bbox(bookcase.left.cut_by[housing_2_l_meeting])` has size (6, 244, 18)mm at z 608 to 626mm. The bottom shelf is a dado shelf with a skirt: `distance(bookcase.shelves[0].board.bottom, bookcase.left.panel.bottom)` = 60mm (>= 10mm, and `check "the sides run 10mm or more past the bottom shelf"`). No shelf is in an end rebate.
- `making-joints/back-rebated`: **holds**. `back_l` and `back_r` are `wood.rebate(side, back)`. `bbox(bookcase.back)` = x -291 to 291mm, y 119 to 125mm, z 60 to 900mm, so it reaches 9mm into each side's rebate. Section `out/bookcase-top-section-xy-480mm.png` shows it.
- `making-joints/depth-limit`: **holds**. The build has no bad-joinery error. The dado is 6mm in 18mm (a third, `wood.dado_depth`) and the rebates are 9mm (half, `wood.rebate_depth`).
- `making-joints/sliding-lid`: **not applicable**. There is no lid.
- `making-joints/hinged-lid`: **not applicable**. There is no lid or hinge.
- `making-joints/front-rail`: **not applicable**. There is no front rail.

## Measurements

All run as `bin/aicad measure parts/bookcase.py "<expr>" --root .../project`:
- Outside size (900 tall, 600 wide, 250 deep, "the same spot in the hall"): `bbox(bookcase)` = size (600mm, 250mm, 900mm), min (-300, -125, 0), max (300, 125, 900). This matches. `bbox(bookcase.left)` = size (18, 250, 900)mm.
- Three shelves, openings equal: `distance(bookcase.shelves[0].board.top, bookcase.shelves[1].board.bottom)` = 256mm; `distance(bookcase.shelves[1].board.top, bookcase.shelves[2].board.bottom)` = 256mm; `distance(bookcase.shelves[2].board.top, bookcase.top.board.bottom)` = 256mm (a 240mm hardback clears each).
- Shelf underside heights: 60, 334 and 608mm (`inspect`: placed at z 60, 334, 608). `bbox(bookcase.shelves[2])` = size (576, 244, 18)mm at z 608 to 626mm.
- Skirt: `distance(bookcase.shelves[0].board.bottom, bookcase.left.panel.bottom)` = 60mm.

## Friction

- Wanted: to read the dado's depth and position straight off the joint, e.g. `bbox(bookcase.housing_2_l...)`. Had to write: `bbox(bookcase.left.cut_by[housing_2_l_meeting])`, and it took two failed tries (`housing_2_l.cut_by[0]`, then `left.cut_by[housing_2_l_left]`) before the error's "keys:" list gave the right name. Fix: say in the making-joints skill that a side's cuts are keyed `<joint>_meeting` and give a measure line for a dado or rebate, as it does for a hinge's mortise.
- Wanted: to compare two layouts of the same case, i.e. a Length-only change in the level of one shelf. Had to write: a second file, `options/bookcase_keep_levels.py`, a subclass that overrides `undersides()`, because levels are computed, not Length params, and `-o` takes only Length and Angle. Fix: an example in `designing-an-object` of a layout option as a subclass in an `options/` folder, with the import line (`from parts.bookcase import Bookcase` works from `--root`). The skill says only "a second file".
- Wanted: to render a section through a shelf joint. `--views right --section xz:0` gave a misleading edge-on slab (a view along x of a plane perpendicular to it) with no warning. Had to write: `--views front --section xz:0`, and `--views right --section yz:-285`. Fix: warn when a section plane is edge-on to the view, or list the sensible view for each plane (xz: front, yz: right, xy: top) in `render --help`.
- Wanted: an integer count param (`count: int = 3`) shown in the build's header. Had to write: nothing special, it builds, but the header line omits it and `-o count=4` is probably not allowed. Fix: say in the README whether non-Length attributes are params and whether `-o` can reach them.
- Wanted: the docs to say how to add a shelf to a case with computed levels. Had to write: my own formula (`opening = (space - (count-1)*board)/count`). The skill's "Levels from params" mentions `Datum.offsets`, but the project used a computed list. Fix: a worked "n evenly spaced shelves" example in `resources/decisions.md`.
- `aicad compare` printed "differences: none" for two options whose shelf levels differ, because it lists parts, params and joints only. Fix: include placed positions, or say what "differences" covers.

## Renders

All paths are in `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/add_shelf-2/project/out/`:
- `bookcase-iso.png`
- `bookcase-front.png`
- `bookcase-front-section-xz.png` (section at y=0, through the shelves)
- `bookcase-right-section-yz-m285mm.png` (section through the left side's dados, showing all three shelves and the top housed, with the back's rebate)
- `bookcase-top-section-xy-617mm.png` (through the new top shelf: the shelf in both sides' dados and the back's rebate)
- `bookcase-top-section-xy-480mm.png` (through the back's rebates, between shelves)
- `compare/compare.png` and `compare/compare.md` (the two level options)

Project files: `parts/bookcase.py` (edited) and `options/bookcase_keep_levels.py` (new, outside `parts/` so `aicad test` does not build it). `project.toml` and `.gitignore` are unchanged.