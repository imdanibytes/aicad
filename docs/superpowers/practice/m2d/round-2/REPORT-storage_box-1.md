# Toy box (storage_box, attempt 1, round 2): none (furniture, table saw and router), plywood

## Result

- **Builds:** yes
- **Checks passing:** 19/19 (no_interference for the 15 pairs of the six boards, groove 4mm or more above the bottom edge, hinge leaf fits the 12mm edge, hinge set-in about its own length, mortise as deep as the leaf)
- **Warnings:** none (an `unused-port` info on two ports was removed by deleting the ports I did not need)
- **Edit->build cycles:** 3 (1: `unknown-param`, a `bool` param on `Wall` is refused, found from the diagnostic's parameter list, fixed by a `BackWall(Wall)` subclass; 2: removed two unused ports and a trivially true check; 3: clean)
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing
- **Matches the conventional design:** partially. A rebated plywood box with a grooved bottom and a lid on two butt hinges, as the skill says. Short of yes: the hinges' knuckles and the lid stay are not modelled (the language has no hinge or stay part; the skill says to name them); the lid has no finger lift or handle (author: I assumed the child lifts it by its front edge); a 600mm lid conventionally takes a piano hinge, but the user asked for two.

## Design

Pieces (all 12mm plywood, `process = "none"`):
- front, back: 600 x 12 x 388, run the full length; rebated at each end (`wood.rebate`), grooved for the bottom (`wood.groove`);
- left, right: 388 x 12 x 388, reach 6mm into the rebates; grooved for the bottom;
- bottom: 584 x 384 x 12, floats in a groove in all four walls, 10mm up, unglued;
- lid: 600 x 400 x 12 on top of the walls (walls 388 + lid 12 = 400); two 50mm butt hinges: a 10 x 50 x 1.5mm mortise each in the back's top edge and in the lid's underside, 225mm from the middle (50mm in from each end).
Bought in, named in the docstring: two 50mm butt hinges, a soft-close lid stay, short screws, glue and brads, paint.

Options: butt-jointed screwed walls (screws in end-on plies), finger joints (a jig tears plywood veneer), rebated corners (chosen). Departures from a skill's convention: none; the knuckle (just behind the back face, on the joint line) and the stay exist only as hardware named in the docstring.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake list, each line marked given or assumed.
- `designing-an-object/options`: **holds**. Three options and the choice, in the docstring.
- `designing-an-object/pieces`: **holds**. One `Part` per board (`Wall`, `BackWall`, `Bottom`, `Lid`), each `material = "plywood"`, `process = "none"` from `project.toml`; `ToyBox` is an `Assembly` placing them with `.at()`.
- `designing-an-object/loads`: **holds**. `aicad inspect`: `bottom.floor` load -z (down), `bottom.feet` load +z (up), `lid.top` load -z (down). No other port exists.
- `designing-an-object/skills-answered`: **holds**. This section.
- `designing-an-object/checks-pass`: **holds**. `aicad build`: ok, 19 checks passed, no warning; `aicad test`: 1 part passed.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The Design section.
- `making-joints/corner-joint`: **holds**. Four `wood.rebate` joints (`fl`, `fr`, `bl`, `br`), none a butt.
- `making-joints/plywood-corner`: **holds**. Every corner is a rebate (`wood.rebate(self.front, self.left, ...)` and three more).
- `making-joints/bottom-groove`: **holds**. `wood.groove` on front, back, left and right (`gf`, `gb`, `gl`, `gr`), `reason=GLUE` (unglued).
- `making-joints/shelf-housed`: **not applicable**. No shelf; the bottom is in grooves.
- `making-joints/back-rebated`: **not applicable**. A box, not a carcass; there is no back panel (the back is a wall).
- `making-joints/depth-limit`: **holds**. The build has no `bad-joinery` error; the rebate is t/2 = 6mm, the groove t/3 = 4mm.
- `making-joints/sliding-lid`: **not applicable**. The lid is hinged, not sliding.
- `making-joints/hinged-lid`: **holds**, with the knuckle and stay not modelled. Mortises: `BackWall.mortise_0/1` on the back's top edge and `Lid.mortise_0/1` on the lid's underside (section `out/section-yz_225-right.png` shows both at the back, top right), centred in the back's 12mm so the lid's back edge is flush with the back's face and the knuckle sits on the joint line just behind it; check "each hinge is set in from its end by about its own length" and "a hinge leaf fits the 12mm edge" pass; no leaf goes in the lid's edge; the lid stay (a soft-close stay) and the hinges are named in the docstring's bill of materials.
- `mounting-and-bracing/load-stated`: **holds**. Same three ports as `loads`, in the part's own axes with z up.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. No bracket or hook arm.
- `mounting-and-bracing/brace-below`: **not applicable**. No bracket.
- `mounting-and-bracing/arm-length`: **not applicable**. No shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. Not wall-mounted; it stands on the floor.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. No shelf bracket.
- `mounting-and-bracing/hanging`: **not applicable**. Not wall-hung.
- `mounting-and-bracing/print-orientation`: **not applicable**. Plywood, not printed.

## Measurements

- Outside 600 x 400 x 400: `uv run aicad measure parts/storage_box.py "bbox(toy_box)" --root docs/superpowers/practice/m2d/round-2/storage_box-1` gives size (600mm, 400mm, 400mm).
- 12mm plywood throughout: `bbox(toy_box.back)` gives size (600, 12, 388); `bbox(toy_box.lid)` gives (600, 400, 12); `bbox(toy_box.bottom)` gives (584, 384, 12).
- Lid on two hinges along the back: the mortises are at x = +-225, y 189 to 199 (the back's centre line 194), by construction; seen in the yz:225 section.
- Inside height `distance(toy_box.lid.top, toy_box.bottom.feet)` = 390mm (top of lid to the bottom's underside, 10mm up).

## Friction

- Wanted: a boolean or any non-Length param on a Part (`hinge_mortises: bool`). Had to write: a `BackWall(Wall)` subclass. Fix: say in the README or `help features` that params must be typed quantities (or accept bool/int).
- Wanted: a hinge (and a lid stay) as a part with ports, so the knuckle position and the leaf mortises are measured, not by construction. Had to write: two rect cuts and a docstring BOM. Fix: a hardware kit for butt hinges and stays, or an example of a measured hinge check.
- Wanted: `aicad render --section` to write to its own file names; each section overwrites `toy_box-iso.png`, `toy_box-right.png`. Had to write: a separate `--out` dir per section and a rename. Fix: put the section's plane and offset in the file name.
- Wanted: to be told which skill items are about a hinged lid's lid stay in a way `check()` can verify. Had to write: named hardware only. Fix: none needed (the skill says so).
- `mounting-and-bracing` is listed for a toy box only because it has loaded ports; its eight Check items are all not applicable. Fix: list it only when the load is on a bracket, hook or wall fixing.

## Renders

- `docs/superpowers/practice/m2d/round-2/storage_box-1/out/toy_box-iso.png`
- `docs/superpowers/practice/m2d/round-2/storage_box-1/out/toy_box-front.png`
- `docs/superpowers/practice/m2d/round-2/storage_box-1/out/section-yz_225-right.png` (through a hinge)
- `docs/superpowers/practice/m2d/round-2/storage_box-1/out/section-yz_225-iso.png`
- `docs/superpowers/practice/m2d/round-2/storage_box-1/out/section-xz_0-right.png` and `-iso.png` (through the middle)
- `docs/superpowers/practice/m2d/round-2/storage_box-1/out/section-xy_200-right.png` and `-iso.png`
