# Spice rack (spice_rack, attempt 2, round 1): none (hand-built furniture), pine with a plywood back

## Result

- **Builds:** yes
- **Checks passing:** 36/36 (no_interference of every board and jar against the sides; twelve jars; jar spacing 5mm or more; headroom 22mm over a 90mm jar; front rail at least a quarter of the jar's height; span 300mm for 12mm pine; height under 700mm)
- **Warnings:** none. Info only: `unused-port` for the three wall ports (`hang_low.wall`, `hang_high.wall`, `back.wall`), which are loads stated for the wall and are not jointed to anything (the wall is not modelled).
- **Edit->build cycles:** 4 builds, 3 edits. (1) `unknown-param`: a `tuple` param on `Back` is refused, found from the diagnostic, replaced by two `Length` params. (2) `bad-joinery`: a front rail flush with the side's front edge is a rebate, not a dado; the diagnostic named the fix (move it in), I set it back 3mm. (3) a `bool` param on `Shelf` is refused (`unknown-param`), I split out a `TopBoard` part instead.
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing
- **Matches the conventional design:** yes. A pine carcass with rebated top and bottom, a dado-housed middle shelf, a front rail on each tier, a rebated plywood back, hung by hanging rails screwed to the wall through the back. Two small choices a scorer may weigh: the front rail is set back 3mm so it is a dado and not a rebate (the guidance is silent on how a rail meeting a side's front edge is housed), and there are two hanging rails, not one.

## Design

Pieces (one `Part` each, `process = "none"`):
- 2 sides, pine 18mm, 80 x 260mm: joined to the top and bottom by rebates (9mm), to the middle shelf by a dado (6mm), to the rails by dados, to the back by a rebate.
- bottom and top, pine 12mm: each in a rebate across each side's end (flush look). Middle shelf, pine 12mm, in a dado in each side.
- 2 front rails, pine 12 x 22mm: each in a dado in each side, standing on its tier's shelf, set 3mm back from the sides' front edge.
- 2 hanging rails, pine 18 x 18mm: each in a dado in each side, under the middle shelf and under the top, at the back, in the headroom above the jars. Two 4mm screw holes each, through the 6mm back too, into cavity anchors in the plasterboard (assumed: no stud at the spot).
- back, plywood 6mm: in a rebate in each side's back edge.
- 12 jars, bought in (`process = "none"`, material `spice_jar` in project.toml, density chosen so a jar weighs 150g), each jointed onto its shelf's `top` port, 50mm pitch.

Options: (1) the carcass above, chosen; (2) open shelves butted onto a 12mm back board: fewer pieces, but a butt joint carrying the jars and screws only in the back; (3) shelves on brackets: no tidy look and no rail. Chosen 1 as the conventional carcass (`making-joints`) hung on rails not through the thin back (`mounting-and-bracing`).

Departures: the bottom of the carcass is a flush board in a rebate, not a groove (it is a shelf unit with an open front, not a box with a bottom); there are two hanging rails (one per tier) instead of one. `wall-fixing`'s "top screw within 15mm of the arm's top" is a bracket rule and is not applicable. Wood movement, glue and the anchors' rating are not modelled (stated in the docstring).

## Check items

designing-an-object:
- `designing-an-object/intake`: **holds**. The docstring of `parts/spice_rack.py` lists purpose, load, wall, material, tools, looks, each marked given or assumed.
- `designing-an-object/options`: **holds**. Three options and the choice with its reason in the docstring.
- `designing-an-object/pieces`: **holds**. One `Part` per board and jar, each with a process (project default `none`) and a material (pine, plywood, spice_jar); `SpiceRack` is an `Assembly`.
- `designing-an-object/loads`: **holds**. `bottom.top` and `middle.top` `load="down"`; `hang_low.wall`, `hang_high.wall`, `back.wall` `load="up"` (listed in the build's last lines). The top board carries nothing and has no port.
- `designing-an-object/skills-answered`: **holds**. This section.
- `designing-an-object/checks-pass`: **holds**. `uv run aicad build parts/spice_rack.py --root P`: `ok - 36 checks passed`; `uv run aicad test P`: `ok - 1 part passed`; no warnings.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Departures are in the Design section and the docstring.

making-joints:
- `making-joints/corner-joint`: **holds**. Every corner is a rebate (`top_l/r`, `bottom_l/r`) or a dado; no `wood.butt` anywhere.
- `making-joints/plywood-corner`: **holds**. The only plywood part, the back, meets each side in a `wood.rebate` (`back_l`, `back_r`).
- `making-joints/bottom-groove`: **not applicable**. A shelf unit with an open front, no box or drawer bottom; the bottom board is a flush carcass bottom in rebates.
- `making-joints/shelf-housed`: **holds**. `middle_l`, `middle_r` are `wood.dado`; the bottom and top are in rebates; the rails are in dados (`rail_*`, `hang_*`).
- `making-joints/back-rebated`: **holds**. `back_l`, `back_r` are `wood.rebate`; the render `out/sec-side/spice_rack-right.png` (yz:-153) shows the back in the sides' rebate.
- `making-joints/depth-limit`: **holds**. The build has no `bad-joinery` error; the depths are the kit's typical (dado 6mm = t/3, rebate 9mm = t/2 of the 18mm side).
- `making-joints/sliding-lid`: **not applicable**. No lid.

mounting-and-bracing:
- `mounting-and-bracing/load-stated`: **holds**. Ports listed above, in the part's own axes with the rack modelled as mounted (`"down"` on the shelves, `"up"` on the wall faces).
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. There is no bracket or hook arm; the jars stand on the shelf boards' flat top faces, which are the loaded ports, and nothing stands on them but the jars (no `port-obstructed` or `load-on-brace` in the build).
- `mounting-and-bracing/brace-below`: **not applicable**. No bracket brace; the sides carry the shelves.
- `mounting-and-bracing/arm-length`: **not applicable**. No bracket arm.
- `mounting-and-bracing/wall-fixing`: **holds**. Four screws (two per hanging rail, holes `HangRail.screws`, matching holes in `Back.screws`) with cavity anchors named in the docstring for plasterboard; the "top within 15mm of the arm's top" clause is a bracket rule and does not apply. The anchors' rating is assumed, not modelled.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. The shelves are the rack's own boards, housed in the sides, not a shelf on a bracket.
- `mounting-and-bracing/hanging`: **holds**. The rack hangs on two hanging rails housed in the sides (`hang_low`, `hang_high`), screwed through the rail and the back into the wall, not on screws through the back alone.
- `mounting-and-bracing/print-orientation`: **not applicable**. Wood, not printed.

## Measurements

- Jar 45mm across, 90mm tall: `uv run aicad measure parts/spice_rack.py "bbox(spice_rack.jar_low0)" --root P` gives size (45mm, 45mm, 90mm).
- Jars 5mm apart: `"distance(spice_rack.jar_low0, spice_rack.jar_low1)"` gives 5mm.
- Jar about 150g: `"mass(spice_rack.jar_low0)"` gives 150.296g.
- Whole rack: `"bbox(spice_rack)"` gives size (336mm, 80mm, 260mm); `"mass(spice_rack)"` gives 3130g (12 jars 1.8kg plus 1.3kg of wood).
- Twelve jars, two tiers of six: the `check` "twelve jars" and the front render.
- A rail along the front of each tier, 22mm tall, 12mm of a 90mm jar's height at least a quarter: the `check` "the front rail is a quarter of the jar's height or more".

## Friction

- Wanted: a rail housed in a dado in a side where the rail is flush with the side's front edge. Had to write: the rail set back 3mm so the kit calls it a dado. Fix: the making-joints skill or the wood kit could say how to house a rail or a shelf that reaches the front edge (a stopped dado is not in the kit).
- Wanted: a `bool` or `tuple` param on a part (an option, a list of hole heights). Had to write: a separate class and two `Length` params. Fix: say in the README or `help features` which param types are allowed, or make `unknown-param` say the type is not supported.
- Wanted: the wall (a plasterboard face) as a thing to joint the rack's wall ports to, and a wood screw in the catalog. Had to write: `clearance(M4)` as a stand-in for a 4mm wood screw, and the wall ports left unused (`unused-port` info). Fix: a wood-screw entry in `aicad catalog`, and a way to mark a port as "to the world" so no `unused-port` is raised.
- Wanted: `aicad render --section` to write to a name that includes the section. Had to write: a separate `--out` directory for each section, since each section overwrites `spice_rack-front.png`. Fix: put the plane in the file name.

## Renders

- `docs/superpowers/practice/m2d/round-1/spice_rack-2/out/plain/spice_rack-iso.png`
- `docs/superpowers/practice/m2d/round-1/spice_rack-2/out/plain/spice_rack-front.png`
- `docs/superpowers/practice/m2d/round-1/spice_rack-2/out/sec-side/spice_rack-right.png` (yz:-153, the dados and rebates in the left side)
- `docs/superpowers/practice/m2d/round-1/spice_rack-2/out/sec-frontrail/spice_rack-front.png` (xz:-34, the front rails)
- `docs/superpowers/practice/m2d/round-1/spice_rack-2/out/sec-hangrail/spice_rack-front.png` (xz:25, the hanging rails and their screw holes)
- `docs/superpowers/practice/m2d/round-1/spice_rack-2/out/sec-jars/spice_rack-front.png` (xz:0, through the jars)
