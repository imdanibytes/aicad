# Spice rack (spice_rack, attempt 1, round 1): none (furniture), pine

## Result

- **Builds:** yes
- **Checks passing:** 47/47 (no_interference between every board and each side, and cleat strip against wall strip; no_interference of each of 12 jars against the back and its rail; jar pitch, clear height, rail height, shelf depth, span, cleat 45deg, wall-fixing rules)
- **Warnings:** none. Only `unused-port` info lines (ports `seat`, `hook`, `back`, `wall` are declared for loads, no joint uses them).
- **Edit->build cycles:** 5 (1: `unassigned-feature`, the cleat's `Datum.frame` was a local variable: fixed by assigning it to `self.plane`; 2: `bad-joinery` for the rails housed as dados in the side's front edge: the message said "a housing at the end is a rebate", used `wood.rebate`; 3: `no_interference(cleat, wall_strip)` FAIL, the cabinet strip's profile starts at the wall strip's top, so it is placed at +45mm; 4: added the wall-fixing and hanging checks; 5: a sanity re-run after the rail edit.)
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing
- **Matches the conventional design:** partially. The carcass (sides, two shelves in dados, rebated top and back, front rails) and the French cleat are conventional. Short of yes: (author) the cleat's cabinet strip is a butt glued and screwed to the back, with no screw holes modelled; the wall strip's anchors are named in the docstring only; (guidance) no wall-anchor or screw is in the catalog (`aicad catalog "wood screw"` finds nothing), so the holes are an M4 clearance hole.

## Design

Pieces (one line each):
- `left`, `right`: pine sides, 12 x 75 x 266mm; the shelves sit in 4mm dados, the top and the back in 6mm rebates, the rails in 4mm rebates on the front edge.
- `bottom`, `middle`: pine shelves 308 x 63 x 12mm, housed in a dado in each side (`wood.dado`), glued.
- `top`: pine, in a rebate across each side's end (`wood.rebate`).
- `rail_low`, `rail_high`: pine, 10 x 25mm, the front rail on each shelf, ends in a rebate on each side's front edge, glued to the shelf.
- `plywood`: 12mm plywood back in a rebate in each side (`wood.rebate`); hangs the rack.
- `cleat`: the cabinet's French-cleat strip, pine, on the back's outside face (`wood.butt` with a reason: glued and screwed through the back).
- `wall_strip`: the wall's French-cleat strip, pine, screwed to the plasterboard with three 4mm screws in rated anchors.
- `jar_00`...`jar_15`: twelve glass jars, 45 x 90mm, to prove the fit (bought in, `process = "none"`).

Options considered: an open frame on two screws through the back plate; a boxed carcass on a French cleat (chosen); dowel rails between two sides. Chosen the carcass on a cleat: the load goes through a long strip with several anchors, not screws through a thin back, and the back stiffens the rack.

Departures: the back is 12mm plywood (the skill's number for a hung cabinet), though the rack is light, so the rebate is half the side (6mm) and the back stands 6mm in; the rails are rebates, not dados, because they sit at the sides' front edge; the cabinet strip is a `wood.butt` (a face-to-face fixing, not a corner). Plasterboard: the anchors are named in the docstring (spring toggles rated 10kg or more), not modelled; no stud position is known.

## Check items

- `designing-an-object/intake`: **holds**. The docstring lists purpose, load, wall, material, tools and looks, each marked given or assumed (`parts/spice_rack.py` lines 1-25).
- `designing-an-object/options`: **holds**. Three options and the choice with reasons, in the docstring.
- `designing-an-object/pieces`: **holds**. One Part per board, each with material (`material = "pine"` / `"plywood"` / `"glass"`); `SpiceRack` is an `Assembly` placing them with `.at()` and `joint()`; project `process = "none"`.
- `designing-an-object/loads`: **holds**. `Shelf.seat` load="down" (x3), `WallStrip.wall` load="up", `CabinetStrip.hook` load="down"; the build's header lists them.
- `designing-an-object/skills-answered`: **holds**. This section.
- `designing-an-object/checks-pass`: **holds**. `uv run aicad build parts/spice_rack.py --root P` gives "ok - 47 checks passed", no warnings; `uv run aicad test P` passes.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Design section, departures listed.
- `making-joints/corner-joint`: **holds**. Every carcass corner is a rebate (top to each side: `top_l`, `top_r`) or a dado (shelves: `dado_bl`, `dado_ml`...); no butt among corners (the only `wood.butt` is the cleat strip glued to the back, with its reason).
- `making-joints/plywood-corner`: **holds**. The only plywood piece is the back, joined by `wood.rebate` (`back_l`, `back_r`).
- `making-joints/bottom-groove`: **not applicable**. A rack's bottom shelf is a fixed shelf in dados (`dado_bl`, `dado_br`), not a box or drawer bottom floating in grooves.
- `making-joints/shelf-housed`: **holds**. The bottom and middle shelves each sit in a `wood.dado` in each side; the top is a rebate.
- `making-joints/back-rebated`: **holds**. `back_l`, `back_r` (`wood.rebate`, 6mm into each side).
- `making-joints/depth-limit`: **holds**. The build has no `bad-joinery` error; dado 4mm in 12mm (a third), rebates 6mm and 4mm (under two thirds).
- `making-joints/sliding-lid`: **not applicable**. The rack has no lid.
- `mounting-and-bracing/load-stated`: **holds**. Every loaded port states load= (see loads above).
- `mounting-and-bracing/arm-under-shelf`: **holds**. The shelves are the carrying surface, with the jars on `seat`; the rails stand on the shelf's front edge. Build shows no `port-obstructed` or `load-on-brace`. The cleat strip hooks on the wall strip's slope; the slope is not a port with an obstruction.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no bracket; the shelves are in dados in the sides, which is the structure; the cleat hangs the whole rack.
- `mounting-and-bracing/arm-length`: **not applicable**. No bracket arm; the shelves span between sides, and are 63mm deep for 45mm jars.
- `mounting-and-bracing/wall-fixing`: **holds**. Three 4mm holes in `wall_strip` (`WallStrip.screws`, `Holes(...)`), the check "wall fixing: 3 screws ... top one within 15mm of its top edge" passes (the holes are 13.5mm from the wall face's top). Anchors named: spring toggles for plasterboard (docstring); the screws sit at 110mm pitch.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. The shelves belong to the rack; there is no bracket arm to fix a shelf to.
- `mounting-and-bracing/hanging`: **holds**. A French cleat, `cleat` + `wall_strip` (`cleat_profile`), 45deg; `no_interference(cleat, wall_strip)` passes; section `out/sec-yz-25/spice_rack-left.png` shows the slope.
- `mounting-and-bracing/print-orientation`: **not applicable**. Nothing is printed: pine and plywood.

## Measurements

- Twelve jars, two shelves of six: `uv run aicad measure parts/spice_rack.py "bbox(spice_rack.jar_00)" --root P` = 45 x 45 x 90mm; 12 jars `jar_00..05`, `jar_10..15` (the build tree lists 12).
- Jar to jar: `distance(spice_rack.jar_00.glass.side, spice_rack.jar_01.glass.side)` = 5mm.
- Jar top to the shelf above: `distance(spice_rack.jar_00.glass.top, spice_rack.middle.board.bottom)` = 20mm.
- Shelf clearance: `distance(spice_rack.bottom.board.top, spice_rack.middle.board.bottom)` = 110mm.
- Jar to the rail (jars cannot fall off): `distance(spice_rack.jar_00.glass.side, spice_rack.rail_low.bar.back)` = 1mm; rail `bbox(spice_rack.rail_low)` = 308 x 10 x 25mm, 25mm tall on 90mm jars.
- Overall: `bbox(spice_rack)` = 324 x 93 x 266mm (the 93mm includes the 18mm cleat standoff).
- Not in the brief: the 150g per jar (1.8kg) is not modelled as a load; the glass density is a guess (2.5g/cm3).

## Friction

- Wanted: to put a screw or an anchor from the catalog in the wall strip. Had to write: an M4 clearance hole and name the anchors in the docstring. Fix: a plasterboard anchor and a wood screw in the catalog; `aicad catalog "wood screw"` finds nothing.
- Wanted: a French cleat in the kit. Had to write: two `Extrude` trapezoids from a hand-built `Sketch.path` on a `Datum.frame(normal="+x")`, with the cabinet strip placed by hand (+45mm) so its slope lies on the wall strip's. Fix: `wood.cleat()` or an example of a cleat; the skill says "wall strip's bevel up and toward the wall" without a profile or numbers.
- Wanted: `Datum.frame` inline in a helper. Had to write: assign it to `self.plane` (an `unassigned-feature` error says so). Fix: a clearer message, or allow a datum in an expression.
- Wanted: a rail standing on a shelf's edge to be a dado. Had to write: a rebate (the kit refuses a housing at the end of a side). Fix: the skill's table has no row for a rail or a fence on a shelf.
- Wanted: the `render --section` with a name or output per section. Had to write: one `--out` directory per section, as every render writes `<part>-<view>.png`. Fix: say so in `aicad render --help`.
- Wanted: `aicad measure` of a distance between two parts without knowing a feature name. Had to write: `...jar_00.glass.side` (a part path with no feature is refused with "a feature; measure one of its faces").

## Renders

- `docs/superpowers/practice/m2d/round-1/spice_rack-1/out/spice_rack-iso.png` (seen from behind: the cleat)
- `docs/superpowers/practice/m2d/round-1/spice_rack-1/out/spice_rack-front.png`
- `docs/superpowers/practice/m2d/round-1/spice_rack-1/out/sec-yz-25/spice_rack-left.png` (through a jar, the rails, the shelves, the cleat)
- `docs/superpowers/practice/m2d/round-1/spice_rack-1/out/sec-side/spice_rack-left.png` (through a side's dados and rebates)
- `docs/superpowers/practice/m2d/round-1/spice_rack-1/out/sec-xz-20/spice_rack-front.png`
- `docs/superpowers/practice/m2d/round-1/spice_rack-1/out/sec-cleat/spice_rack-front.png`
