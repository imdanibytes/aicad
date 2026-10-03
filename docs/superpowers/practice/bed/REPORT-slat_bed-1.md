# Queen slat bed (slat_bed, attempt 1): none (furniture), solid oak

*(Saved by the controller: the practice agent's write was refused by the harness, so it returned the text; condensed in layout. Project: `docs/superpowers/practice/bed/slat_bed-1/` — `parts/slat_bed.py`, and `options/no_centre.py`, `options/panelled.py`, compare variants kept out of `parts/`.)*

## Result

- **Builds:** yes: `ok — 197 checks passed`, no `deprecated`; `aicad test` ok. 53 parts: 4 posts, 2 side rails, 4 head/foot rails, 22 spindles, 2 ledgers, 2 cleats, a beam, 2 legs, 13 slats, the mattress (context).
- **Checks passing:** 197/197: headboard taller than footboard; mattress room to each side rail (`gap`, 0.25–0.75in); the mattress on the slats; every slat gap (`gap`, 1–3in); each slat on both ledgers and the beam (`gap` ≤ 0.1mm); a slat's sag and bending stress under 70lb at midspan; slat bearing on a ledger; rail height above the slats; tenon proportions; every loose piece ≤ 7ft; the glued head frame through an 80in door on edge; `no_interference` (posts/rails, spindles/rails, slats/ledgers, beam and mattress, beam/legs, side rails/end rails); per side rail the wall behind its barrel-nut hole and the bolt's reach past the nut.
- **Warnings:** none. Two `unused-port` infos allowed: `allow("unused-port", on=self.slats[0], reason=...)` and on `self.slats[-1]` (slat 0's `front` and slat 12's `back` have no neighbour).
- **Edit->build cycles:** 17, four failed: `ambiguous-part` (no `__main_part__`); `unknown-role` (a 360deg `Revolve` has no `start`; the message listed `side[0..14]`); `unknown-param` (`bolted: bool`; subclassed `SideRail`); `bad-allow` (an allow on a child's port from the assembly; allowed the whole child).
- **Skills the final build lists:** designing-an-object, fitting-parts, making-joints, mounting-and-bracing.
- **Matches the conventional design:** **partially (agent's own score).** There: four turned posts (one `Revolve` each, square blocks at the rails, bun feet, ball finials), head 54in, foot 34in, spindle infill, side rails knocked down by bed bolts into cross-dowel nuts plus tenons, ledgers carrying 13 slats with gaps under 3in, screwed down, a centre beam on two legs. *Guidance*: `making-joints` has no pattern for tenons, posts, turning or beds; its "tenon five times its thickness long" cannot hold on a 3in post. *Language*: grain, glue, wood movement and finish cannot be expressed; pilot holes not modelled. *Author*: 38in head spindles with no middle rail; no adjustable feet on the centre legs.

## Design

All oak, process `none` (an `OakPart` base and the project):
- **Post** ×4: 3in square, turned: bun foot, a square block for the side rail and lower end rail, a turned shaft, a second block for the top rail, a collar, a ball finial; mortised by every rail's tenon; a bed-bolt hole through the lower block from the outer face, counterbored. Head 54in, foot 34in.
- **Side rail** ×2: 1½ × 6in, 81in between posts, a 1in × 1½in tenon each end, flush with the posts' inside faces; the bed bolt through post and tenon into the rail's end; a 16 × 26mm cross-dowel nut in a hole from the rail's inside face.
- **Head and foot rails** ×4: lower and top per frame, 1½in thick, tenoned and glued; the frames assembled once.
- **Spindles** ×22: turned, 1½in at the thickest, round tenons into bored holes (`Cut(rail, by=spindles)`).
- **Ledgers** ×2: 1½in square, face-glued flush with the rails' bottom edge, countersunk screws every 12in (`wood.butt`, "long grain glued to long grain, and screwed").
- **Cleats** ×2, **beam**, **legs** ×2: beam 1½ × 3½in on edge, 80½in, on cleats glued to the lower end rails and two 6in legs at the third points (a leg tenoned into the beam's underside, on the floor).
- **Slats** ×13: ¾ × 3½ × 60¾in, 2.54in gaps, each screwed to both ledgers and the beam.
- **Mattress**: foam, context.

Options: slat support — a centre beam with ¾in slats vs no beam with 1½in slats: `aicad compare` 139.8kg, 53 parts vs 159.1kg, 48 parts; no beam with ¾in slats fails the sag check; the beam chosen. Infill — spindles vs a floating ½in panel in grooves (`options/panelled.py`, `wood.groove`): 139.8kg, 53 parts vs 147.8kg, 33 parts; a panel's edges have nothing to sit in against a turned shaft, so spindles. Rail fasteners — bed bolt with a tenon (chosen), hook plates, slot and wedge (argued). Head and foot frames glued, 67 × 54 × 3in, through a door on edge.

Departures: joints written out as `Cut`s (the one kit call is `wood.butt`); the tenon 1 × 1½in, half the post, so the side rail's and head rail's tenons never touch; `mounting-and-bracing` listed for the hole-pattern ports and the ledgers' vertical faces, its bracket items not applicable.

## Check items

- designing-an-object: `intake`, `options` (two pairs modelled and compared), `pieces` (53 children; mattress `foam` in `project.toml`), `loads` (slat `top` down, `underside` up; ledger `seat` down, `on_rail` up; beam and cleat `seat` down; leg `seat` down, `foot` up; rail `seat_a`/`seat_b` up; post `foot` up; hole-pattern ports carry none; no `load-unsupported`/`load-unstated`), `skills-answered`, `checks-pass`, `measured`, `explained`: **hold**.
- fitting-parts: `from-mating-part` **holds** (bed-bolt holes `clearance(BED_BOLT)` 11mm with `[fits] clearance = "0mm"`; counterbore 22.4 × 9.2mm; barrel-nut hole `insert_hole(BARREL_NUT)` 16 × 26mm; screw holes `clearance(WOOD8)` 4.5mm; mortises cut by the mating tenon, `bbox(slat_bed.mortise_head_r_side)` 25.4 × 38.1 × 114.3mm); `reach` **holds**; `insert-boss` **holds**, read for the barrel nut (blind, 6mm wall behind, checked); `sliding-fit` **holds** (the mattress drops in with 0.5in play a side, `gap` 0.25–0.75in; measured 12.7mm); `plug-envelope`, `bearing-seat`, `press-stated` **not applicable**.
- making-joints: `corner-joint` **holds** (frame corners are tenons in mortises written out as `Cut(post, by=rail)`; the two `wood.butt` with reasons); `depth-limit` **holds**; `plywood-corner`, `bottom-groove`, `shelf-housed`, `back-rebated`, `sliding-lid`, `hinged-lid`, `front-rail` **not applicable**.
- mounting-and-bracing: `load-stated` **holds**; `arm-under-shelf`, `brace-below`, `arm-length`, `wall-fixing`, `shelf-fixing`, `hanging`, `print-orientation` **not applicable** (no bracket, wall or print; the slats screwed to the ledgers and beam).

## Measurements

- Mattress 1524 × 2032 × 254mm, z 260.35–514.35mm on the slats.
- `distance(rail_l.inside, rail_r.inside)` 1549.4mm (61in); mattress to each rail 12.7mm.
- Head post height 1371.6mm (54in), foot 863.6mm (34in); posts 76.2mm square blocks.
- Slat 1543.05 × 88.9 × 19.05mm at z 241.3–260.35; gap 64.4mm (2.54in).
- Beam 38.1 × 2044.7 × 88.9mm, top at 241.3mm, level with the ledgers' tops.
- Bed bolt hole in the rail 11 × 123.5 × 11mm; counterbore 22.4 × 9.2mm. `bbox(slat_bed)` 1701.8 × 2209.8 × 1371.6mm; longest loose piece a side rail, 84in. Mass 139.8kg, the mattress 39.3kg.

## Friction

- `inch` is importable but undocumented (found by `dir(aicad)`); which units `-o` takes.
- An assembly cannot `allow` on a direct child's port.
- No written-out mortise-and-tenon or turned post in `making-joints`; its tenon numbers contradict a 3in post.
- No mirrored placement (a signed `bolt_x` param instead).
- No `--hide PART` on `aicad render` (rendered with `-o mattress_t=1mm`).
- No bed bolts, cross-dowel nuts or wood screws in the catalog; `nut_*` required on a `Bolt`; a heat-set `Insert` stood in for the barrel nut.
- `clearance()` adds the printer's `[fits]` allowance to a drilled hole; `fitting-parts` should say a wood or machined project sets its own.
- `bbox` of a `Holes` feature measures only what it still removed after an assembly's cut.
- `mounting-and-bracing` listed for a free-standing bed (hole-pattern ports, a ledger's vertical face); nine of ten items are bracket items.
- `aicad compare` overwrites `<out>/compare/`.

## Renders

`docs/superpowers/practice/bed/slat_bed-1/out/`: `slat_bed-iso.png`, `-front.png`, `-front-section-xz.png`, `-iso-section-yz.png`; `no_mattress/`: `slat_bed-iso.png`, `-top.png`, `-right-section-yz-793.75mm.png` (bed bolts and tenons), `-front-section-xz-1047.75mm.png` (head frame joints), `-top-section-xy-279.4mm.png` (through the bed bolts), `-iso-section-xy-250mm.png` (slats, beam, legs); `compare_centre/compare/`, `compare_infill/`.
