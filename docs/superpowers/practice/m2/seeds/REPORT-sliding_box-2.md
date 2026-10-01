# Practice report: sliding_box (run 2)

Scope: one slug, `sliding_box`, in `docs/superpowers/practice/m2/seeds/sliding_box-2/`. The task gives no sizes, so I chose: 200 x 140 x 80mm outside, 12mm plywood walls, 6mm plywood lid and bottom. Process `none` (woodwork), material plywood (sheet stock suits a grooved box; the guide's sliding-lid rules apply).

---

## 10. Box with a sliding lid (woodwork, plywood)

- **Builds:** yes
- **Checks passing:** 24/24 (no_interference of lid and bottom against all four walls and the wall corners; gap 1-2mm from lid and bottom edges to each groove floor; groove about a third of the wall; tongue 0.2-0.4mm thinner than the groove; lip above the lid groove; no warnings). `aicad test` passes. Info only: unused-port on the front wall's bottom floor / lid's front_end.
- **Edit->build cycles:** 7 (lid_groove_on: bool is an unknown param; second cut on a face already split by the first cut gives reference-cardinality; datum not assigned to self; datum cut went outward as I had normal reversed; both sides had the same HAND so the lid overlapped the right wall; abs() on a Quantity raises in checks; missing ports for gaps). Found from the build diagnostics, apart from the Datum normal direction, which I deduced from the no-effect tool bounds.
- **Matches conventional design:** yes. Four walls, grooves in the two sides and the back near the top, the front wall cut down to the groove's lower edge so the lid slides out, lid tongue 0.3mm thinner than the 6.3mm groove, floating 1.5mm short of the groove floors, finger notch, bottom in grooves all round.
- **Friction:**
  - Wanted: two grooves cut on the same inner face of a wall. Had to write: a `Datum.frame` on the face (assigned to self) and hang both cuts on it, because the first cut splits the face and the second then fails with `reference-cardinality`. Fix: say in the guide or features reference that a cut splits its face, and show the datum idiom; or let a later cut reference the original face.
  - Wanted: the datum's normal convention for a cut. Had to write: trial and error (`normal="+x"` for a cut going -x; a "no-effect" error showed the tool bounds). Fix: state that `Extrude(cut=True)` on a datum cuts opposite its n, as on a face.
  - Wanted: a bool param for "this wall has a lid groove". Had to write: a subclass with a class flag (`unknown-param` for `bool`). Fix: document the supported param types.
  - Wanted: a left/right pair from one class. Had to write: a `RightSide` subclass with `HAND = -1`, which is the guide's idiom but easy to forget (I did, once).
  - Wanted: `abs()` of a length in a check. Had to write: chained comparisons. Fix: Quantity could support `abs`.
- **Render:** `docs/superpowers/practice/m2/seeds/sliding_box-2/out/sliding_box-iso.png`, `docs/superpowers/practice/m2/seeds/sliding_box-2/out/sliding_box-front.png`

---

## Ranked friction (by how many of your parts it cost, and how much)

1. **A cut splits its face, so a second cut on it fails** — sliding_box; cost two cycles and a restructure to datums.
2. **Datum frame normal vs the cut direction undocumented** — sliding_box; one cycle of guessing.
3. **No `abs` on lengths / no bool params** — sliding_box; two small cycles.
