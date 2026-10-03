# Toy box (storage_box, attempt 2, round 3): none (furniture), 12mm plywood

*(Saved by the controller: the practice agent's write was refused by the harness, so it returned the text; condensed in layout only.)*

## Result

- **Builds:** yes. **Checks passing:** 20/20 (`no_interference` for each of the 15 board pairs, the groove's height above the bottom edge, the hinge inset, the leaf width, the plywood thickness, the 400mm height). `aicad test` passes.
- **Warnings:** none (two earlier `unused-port` infos on the lid were fixed by removing the unused ports).
- **Edit→build cycles:** 3 (removed unused lid ports; added hinge checks, replacing a trivially true arithmetic check with a range check on the inset).
- **Skills the final build lists:** designing-an-object, making-joints, mounting-and-bracing.
- **Matches the conventional design:** yes. Rebated plywood corners, a bottom floating in four grooves, a plain 12mm lid on two mortised butt hinges, a lid stay named (a stay cannot be modelled, so it is in the bill of materials).

## Design

All 12mm plywood (`process = "none"`); the hinges are `wood.ButtHinge` parts (steel) from the kit.
- **front, back** (600 × 388 × 12): full length; each is `a` in a `wood.rebate` at both ends.
- **left, right** (388 × 388 × 12): ends sit in the front's and back's rebates (`wood.rebate(front, left)` ×4); glued and pinned.
- **bottom** (584 × 384 × 12): floats unglued in a 4mm `wood.groove` (0.2mm clearance a face) in all four walls, its lower edge 10mm above the walls' bottom edge.
- **lid** (600 × 400 × 12): rests on the walls' top edges, its back edge flush with the back's outside face (walls 388 + lid 12 = 400).
- **2 hinges:** `wood.butt_hinge(back, lid, length=50mm, leaf=12mm, inset=50mm)`: one leaf mortised into the back's top edge, one into the lid's underside.
- **Bought in:** 2 × 50mm steel butt hinges, a soft-close lid stay, glue and pins, paint.

Options: butt corners (rejected: end grain); finger joints (rejected: a jig tears plywood veneer); rebated corners, a grooved bottom and butt hinges (chosen); a piano hinge (the user asked for two hinges; a stay is named for the 600mm lid). Departures: none. The knuckles stand 4mm behind the back, so the bbox is 404mm deep; the box is 400.

## Check items

- designing-an-object: `intake`, `options`, `pieces`, `skills-answered`, `checks-pass`, `measured`, `explained` **hold**. `loads` **holds**: the four walls' bottom edges carry `foot` ports `load="up"` (the floor holds the box), the bottom's top `floor` `load="down"` (the toys); no `load-unsupported`; the lid (a closure) states none.
- making-joints: `corner-joint`, `plywood-corner` **hold** (four `wood.rebate`, plywood reason); `bottom-groove` **holds** (`bbox(toy_box.bottom)` z 10–22mm, 4mm into each wall); `depth-limit` **holds** (rebate 6mm of 12, groove 4mm, no `bad-joinery`); `hinged-lid` **holds**: `bbox(toy_box.hinges_back.cut_by[hinges_hinge_0])` = x 200–250, y 190–200, z 386.5–388 (in the back's top edge, 1.5mm deep, its y max 200 the back's outside face); the lid's mortise z 388–389.5, y 190–200 (the underside, open through the same face); leaf 12mm ≤ the 12mm edge (checked); `bbox(toy_box.hinges_hinge_0)` y 190–204, z 386–390, so the knuckle's centre is at y 202 (its 2mm radius behind the face) and z 388 (the joint line); each hinge set in 50mm, one hinge length (checked); the stay named in the BOM. `shelf-housed`, `back-rebated`, `sliding-lid`, `front-rail` **not applicable**.
- mounting-and-bracing: `load-stated` **holds**; the bracket, wall, shelf, hanging and print items **not applicable**.

## Measurements

`bbox(toy_box)` 600 × 404 × 400mm (the knuckles); `bbox(toy_box.lid)` x −300..300, y −200..200, z 388..400; `bbox(toy_box.back)` z 0..388, y 188..200; board sizes (12, 388, 388), (600, 12, 388), (584, 384, 12), (600, 400, 12); mortise 50 × 10 × 1.5mm reaching y = 200; `mass(toy_box)` 8767.8g.

## Friction

- The knuckles make the bbox 404mm; the hinge guidance could say they overhang by their radius, or offer a carcass-only measure.
- No queryable hinge inset: the inset check reads the constants passed; `wood.butt_hinge` could expose ports.
- A lid stay can only be named.
- Whether a free-standing box should state loads at all; doing so pulls in `mounting-and-bracing`'s seven not-applicable items.

## Renders

`docs/superpowers/practice/m2d/round-3/storage_box-2/out/` (iso, front, and sections `sec-xz/`, `sec-yz/`, `sec-hinge/`, `sec-xy/`).
