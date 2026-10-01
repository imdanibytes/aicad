# M2 practice re-run: tier 2 report

Scope: five tier-2 parts (`shelf_bracket`, `pipe_flange`, `pillow_block`, `picture_frame`, `sliding_box`), each in its own project under `docs/superpowers/practice/m2/<slug>/`, built from the README, the examples, the CLI help, `help features`, `help frames`, the woodwork-casework guide and the catalog. All five build clean (no deprecated diagnostics) and `aicad test` passes for each. The key sizes were measured with `aicad measure`. Renders under each `out/`; section renders are in `out/section/` (the section render overwrites the plain iso file of the same name, so I used `--out`).

---

## 6. Shelf bracket (sls, nylon)

- **Builds:** yes
- **Checks passing:** 4/4 (min_wall; gusset no thicker than the leg; slots clear the gusset; slot inside the leg). No warnings.
- **Edit->build cycles:** 4 (1: port named `wall` clashed with the `wall` param; 2: port `shelf` clashed with the `shelf` feature; I found both from the diagnostics; the first draft of the slots was also a mess I rewrote into one `at_each` before the first clean build).
- **Matches conventional design:** partially. L, diagonal gusset and two vertical slotted holes in the wall leg are there. The shelf leg has no screw holes, an author omission. No guide covers SLS or CNC metal brackets (fdm-enclosures is FDM only), so I followed the wall_bracket example.
- **Friction:**
  - Wanted: a guide for sls/cnc metal parts (slot sizes, wall for nylon). Had to write: values from general practice. Fix: an sls guide, or say in the index which guide to read.
  - Wanted: name a port after the thing it is (`wall`, `shelf`). Had to write: `wall_face`, `seat`. Fix: the error is clear; the README already notes the shared namespace.
  - Wanted: `Sketch.slot(length, width)` orientation stated. Had to write: `turn=90*deg` after guessing it runs along u. Fix: say in `help features` which way a slot runs.
- **Render:** `docs/superpowers/practice/m2/shelf_bracket/out/shelf_bracket-iso.png`

---

## 7. Pipe flange, DN25 (cnc, steel)

- **Builds:** yes
- **Checks passing:** 4/4 (bolt holes inside the rim, outside the raised face, clear of the hub; DN25 PN16 bolt pattern). Outer 115, bore 28, 4 x 14mm holes on an 85mm circle (bbox of holes checked, 37.05 + 7 = hole at 42.5 on the diagonal), raised face 68 x 2mm, hub 46.
- **Edit->build cycles:** 2 (an inline `Datum.axial` was refused as `unassigned-feature`; the error said to assign it to `self.`).
- **Matches conventional design:** partially. Revolved hub, disc, raised face, bolt circle and chamfers are in. The standard's numbers are from memory (the sources do not carry flange tables); the weld bevel chamfer is a simple 2mm chamfer, not the 37.5 deg weld prep, and there is no fillet at the hub/disc root, which a bare `Chamfer` on that edge did not obviously help with.
- **Friction:**
  - Wanted: DN25 flange dimensions (bolt circle, hub, thickness) from the catalog. Had to write: my own numbers, flagged typical. Fix: a catalog entry for flanges, or a guide.
  - Wanted: a polar pattern of holes in `Holes(at=)`. Had to write: a list built with `math.cos/sin`. Fix: let `Holes(at=polar(...))` take a pattern.
  - Wanted: `Datum.axial(...)` used inline. Had to write: `self.axial = ...`. Fix: none needed; the diagnostic was clear.
  - Wanted: a measurable bolt circle. Had to write: `bbox(pipe_flange.bolts)` and work back. `.center` of a pattern's face gave the axis, not a hole.
- **Render:** `docs/superpowers/practice/m2/pipe_flange/out/pipe_flange-iso.png` (the iso is a half-section view, `--section xz:0`; plain front is `pipe_flange-front.png`)

---

## 8. Pillow-block bearing housing for a 608 (cnc, aluminium 6061)

- **Builds:** yes
- **Checks passing:** 5/5 (shoulder smaller than the outer ring; shoulder clears the inner ring; 7mm of shoulder metal; 5mm wall round the seat; slots clear the boss). Seat measured 21.9mm diameter (`fit(BEARING_608, "press")`), 7mm deep; shoulder 16mm; axis 22mm above the base.
- **Edit->build cycles:** 3 (1: `no-effect` on the seat cut, because a cut from a `Datum.frame` goes against its normal; I flipped it to `-y` after reading the tool bounds in the message; plus one cycle from a leftover edit).
- **Matches conventional design:** yes, with one departure: the mounting holes are two slots in a rectangular base with no fillets or chamfers on the bearing bore (the sources show no countersink or fillet recipe for revolved bores).
- **Friction:**
  - Wanted: to know which way an `Extrude(cut=True)` goes from a bare `Datum.frame`. Had to write: trial and error with the error's bounds. Fix: state it in `help frames` (a cut goes against n).
  - Wanted: the boss as a U-shape from `Sketch.path` with `arc_to(through=)`, which worked, but the frame's u/v on a `+y` datum is `-x/+z` and I had to read it back from the frames table.
- **Render:** `docs/superpowers/practice/m2/pillow_block/out/pillow_block-iso.png` (section: `out/section/pillow_block-iso.png`)

---

## 9. Picture frame, 5 x 7 in (woodwork, oak)

- **Builds:** yes
- **Checks passing:** 11/11 (rail rebate lip, hanging slot in the land and shallow, no_interference of the long rails against top and bottom, rebate narrower than the rail, pack depth, front lip). Outer 210 x 159 x 18mm (measured); opening 129 x 180mm for the 127 x 178 picture plus 2mm play.
- **Edit->build cycles:** 2 (`Sketch.slot(width, length)` argument order wrong: the error said "slot length 5mm must be longer than its width 8mm").
- **Matches conventional design:** yes: four mitred rails, a rebate for glass, print and backing, and a hanging slot in the top rail's back. It follows the guide's frame example. The mitre has no spline or key (the guide notes it is weak); aicad has no spline feature, but I could have added a cut. Hanging slot is a plain slot, not a keyhole.
- **Friction:**
  - Wanted: a rail that differs per instance (only the top has the slot). Had to write: a `TopRail` subclass and `.at()` for the short pair instead of `at_each`. Fix: none really; fine.
  - Wanted: a `back` view that shows the frame from behind. Had to write: `--views bottom`, because the frame is modelled lying flat (back on z = 0) and the views follow the world axes. Fix: mention it, or let `render` view a part from a named face.
- **Render:** `docs/superpowers/practice/m2/picture_frame/out/picture_frame-iso.png` (back: `out/back/picture_frame-bottom.png`)

---

## 10. Box with a sliding lid (woodwork, plywood)

- **Builds:** yes
- **Checks passing:** 14/14 (lid in no interference with the five other pieces; sides against front and bottom; 1-2mm gap lid tongue to each side groove floor and lid end to the back groove floor; lid 0.2-0.4mm thinner than the groove; groove a third of the board; lid below the sides' top). 140 x 90 x 60mm box (measured).
- **Edit->build cycles:** 3 (first clean build had five `unused-port` infos, so I replaced them with `gap` checks; one more for the back groove's port).
- **Matches conventional design:** partially. Three grooved walls, a low front, a lid with a clearance fit and a finger notch are there. Departure: the walls are glued onto a full-footprint bottom panel, not housed in grooves, and the corners are butt joints (the guide lists mitres, finger joints and dovetails; none is modelled), so it is an author choice for simplicity. Plywood edges are not lipped.
- **Friction:**
  - Wanted: a `check` on groove vs tongue that reads both parts. Had to write: read `self.left.groove_width` and `self.lid.thickness` in the assembly's `checks()`; this worked as the guide says.
  - Wanted: mirror part for the right side without a subclass. Had to write: `RightSide` with `HAND = -1`, as in the guide. Fix: a `.mirror()` on a part.
- **Render:** `docs/superpowers/practice/m2/sliding_box/out/sliding_box-iso.png` (section: `out/section/sliding_box-iso.png`)

---

## Ranked friction (by how many of your parts it cost, and how much)

1. **No guide or catalog for non-FDM, non-wood work** — shelf_bracket (sls), pipe_flange (cnc steel), pillow_block (cnc): the numbers (DN25 flange, slot sizes, SLS walls) came from memory; the 608 catalog entry was the only help.
2. **Undocumented directions for datum cuts and slots** — pillow_block (cut went the wrong way, one cycle), shelf_bracket and picture_frame (slot orientation and argument order, one cycle each). `help features` should say a cut goes against n and a slot's length runs along u.
3. **Name clashes between ports, params and features** — shelf_bracket, two cycles. The message is clear but the natural names (`wall`, `shelf`) are exactly the ones that clash.
4. **Patterns of holes and a way to measure them** — pipe_flange: no polar pattern in `Holes(at=)`, and a pattern's `.center` returns the axis, so I measured the bolt circle through a bbox.
5. **Views follow the world axes, not the part's faces** — picture_frame: the back needed `--views bottom`; the section render also overwrites the plain iso, so I rendered sections to a separate `--out`.
