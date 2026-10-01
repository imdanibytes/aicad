# Practice report: sliding_box-1

Scope: one task, `sliding_box` (task 10), modelled in `docs/superpowers/practice/m2/seeds/sliding_box-1/`. Sources were the brief's list only.

---

## 10. Box with a sliding lid (woodwork, plywood)

Process and material: `process = "none"`, plywood, for every piece (furniture, so no printing lints; plywood takes grooves well, per the woodwork guide). The task gave no sizes, so I chose 160 x 110 x 60mm outside, 12mm walls, 6mm lid and bottom.

Pieces: left and right sides (98mm deep, full height), front (low, ends at the lid groove's lower edge so the lid slides over it), back (full width, full height), bottom (6mm, in a groove on all four walls), lid (6mm, slides in grooves on the sides and back). Walls join by glued butt joints (front and sides between the back and each other); not modelled as a separate joint feature.

- **Builds:** yes
- **Checks passing:** 20/20 (`no_interference` of lid and bottom against every wall; `gap` of lid and bottom edges to the groove floors; groove depth <= a third of the wall; lid tongue 0.2-0.4mm thinner than its groove; front wall lower than the lid). Only 4 `info` unused-port diagnostics, no warnings.
- **Edit->build cycles:** 3 (1: `reference-cardinality` error, the second groove cut on the same face of a side was refused because the first split the face; fixed by placing both cuts on a `Datum.frame` on that face's plane, found from the error text; 2: a one-line offset slip I made in the front wall's groove after that change; 3: clean.)
- **Matches conventional design:** yes. Four walls, lid groove on three, clearance-fit lid, finger notch, plus a bottom in a groove.
- **Friction:**
  - Wanted: cut two grooves into the same inner face from `panel.side["+u"]`. Had to write: a `Datum.frame(at=..., normal="+x")` on the face's plane and place both cuts on it, with offsets from z = 0 instead of from the face centre. Fix: the guide's dado example cuts several dados with one `at_each` sketch; a note that a second separate cut on the same face is refused, and the datum workaround, would have saved a cycle.
  - Wanted: a mirrored right side. Had to write: the same `Side` turned 180deg, which only works because the side is symmetric along its depth. Fix: the guide covers the mirror case for asymmetric boards only.
  - Wanted: ports used by `gap` not to show as `unused-port` info. Had to write: ignore the info lines (ports are used by checks, not by joints). Fix: count `gap`/`fits` references as use.
- **Render:** `docs/superpowers/practice/m2/seeds/sliding_box-1/out/sliding_box-iso.png`, `docs/superpowers/practice/m2/seeds/sliding_box-1/out/sliding_box-front.png`, section `docs/superpowers/practice/m2/seeds/sliding_box-1/out/section/sliding_box-iso.png`

---

## Ranked friction (by how many of your parts it cost, and how much)

1. **Second cut on a face refused after the first splits it** — one part, one cycle; datum workaround not documented.
2. **`unused-port` info for ports used only by checks** — one part, noise only.
3. **`--section` render overwrites the plain iso render at the same path** — one part; I used `--out` to separate them.
