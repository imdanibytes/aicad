# Spice rack (spice_rack, attempt 2, round 3): none (hand tools and a router), pine with a plywood back

*(Saved by the controller: the practice agent's write was refused by the harness, so it returned the text; condensed in layout only.)*

Model: sonnet.

## Result

- **Builds:** yes, no diagnostics at all. **Checks passing:** 78/78 (`no_interference` between every board and each side, the cleat strips against each other and the rack, each of the 12 jars against its rail, the back, the board above, its neighbour and the ends; the skirt, rail height, jar lift, jar pitch, jar depth, dado depth and 45° bevel as `check()`s). `aicad test` passes.
- **Edit→build cycles:** 5 (`ambiguous-part` fixed with `__main_part__`; a `bool` param refused, so two cleat classes; an unloaded top's `seat` port removed; jar clearance checks and the mass corrected after measuring; a jar's unused `foot` port removed).
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing.
- **Matches the conventional design:** yes. Two 18mm pine sides, a bottom and a middle shelf in dados with 15mm skirts, a top and a 6mm plywood back in rebates, a 25mm rail in a rebate in each side's front edge, hung on a 45° French cleat on plasterboard anchors.

## Design

- `Side` ×2, pine, 18 × 70 × 309mm: 6mm dados for the two shelves, a 9mm rebate at the top end, a back rebate on the rear edge, rail rebates on the front edge.
- `Shelf` ×2 (bottom and middle), pine, 312 × 64 × 18mm, in a dado in each side, glued.
- `Top`, pine, 318 × 64 × 18mm, in a rebate across each side's end; it carries nothing, so no `seat` port.
- `BackPanel`, plywood, 318 × 6 × 294mm, in a rebate along each side's back edge.
- `Rail` ×2, pine, 318 × 12 × 25mm, flush with the sides' front edges, standing on its shelf, ends in a rebate in each side's front edge.
- `Cleat` (wall strip) and `RackCleat`, pine, 300 × 12 × 40mm: the wall strip screwed to the plasterboard through 3 `clearance(M4)` holes with anchors; the rack strip glued to the back and screwed through it into the top's back edge.
- `Jar` ×12, a solid cylinder, `full_jar` 1.05g/cm³ (150g each).

Options: a butt-jointed open frame screwed through the back; the dado and rebate carcass on a French cleat (chosen); dowels and a plank rail. Departures: the 45° bevel is a `Sketch.path` profile (no kit call); the rack strip is screwed through the back into the top's back edge.

## Check items

- designing-an-object: all **hold**. `loads`: `bottom.seat` and `middle.seat` −z (down), `wall_cleat.wall` +z (up), `rack_cleat.on_rack` −z (down); no `load-unsupported`; no hole-pattern port states a load.
- making-joints: `corner-joint` **holds** (side–shelf `wood.dado`, side–top, side–back and rail–side `wood.rebate`; no `wood.butt`); `plywood-corner` **holds** (the back in rebates); `shelf-housed` **holds** (both shelves in dados; `bbox(spice_rack.bottom)` min z 15mm against the sides' 0: a 15mm skirt; checked); `back-rebated` **holds**; `depth-limit` **holds** (dado 6mm of 18, rebate 9mm; no `bad-joinery`); `front-rail` **holds** (rail 25mm, a quarter to a third of 90mm; headroom 30mm ≥ rail; measured `distance(spice_rack.jar_a0, spice_rack.middle)` = 30mm); `bottom-groove`, `sliding-lid`, `hinged-lid` **not applicable**.
- mounting-and-bracing: `load-stated` **holds**; `wall-fixing` **holds** (three screws through the wall strip into three named plasterboard cavity anchors rated 10kg or more; about 1.1kg each from `mass(spice_rack)` = 3.4kg); `hanging` **holds** (the wall strip low at the wall, z 28, high at the front, z 40; rise 12mm = thickness, checked; wall face "up", the rack strip's face on the rack "down", neither bevel ported; `distance(wall_cleat, rack_cleat)` = 0mm, no interference); `arm-under-shelf`, `brace-below`, `arm-length`, `shelf-fixing`, `print-orientation` **not applicable**.

## Measurements

`bbox(spice_rack.jar_a0)` 45 × 45 × 90mm, 150.3g; jar to rail 3.5mm, to back 3.5mm, to side 2.5mm, to neighbour 5mm; headroom 30mm; `bbox(spice_rack)` 336 × 82 × 309mm; `mass(spice_rack)` 3399g (jars 1.8kg); wall strip y 35–47mm, z 241–281mm.

## Friction

- Allowed param types are not documented (a `bool` was refused with only the names listed).
- `info` diagnostics (`unused-port`) appear only in the JSON, not in the plain build text.
- No `wood.french_cleat` call or two-strip example.
- No wood screw or cavity anchor in the catalog.
- Section plane names (xy, yz, xz) appear only in an error, not in `render --help`.
- Section renders overwrite the plain ones.

## Renders

`docs/superpowers/practice/m2d/round-3/spice_rack-2/out/` (iso, front, back, and sections through the cleat, a jar, x = 150, the front, and a plan at z = 60).
