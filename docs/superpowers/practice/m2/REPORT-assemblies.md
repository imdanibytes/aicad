# M2 practice re-run: assemblies report

Scope: `bookshelf` and `enclosure`, modelled from the public sources only (README, examples, CLI help, the two guides, `help frames`, the catalog). Both are projects under `docs/superpowers/practice/m2/<slug>/`.

---

## 11. Bookshelf (woodwork, oak; process none)

- **Builds:** yes
- **Checks passing:** 20/20 (no_interference of each shelf and the back with each side; `gap` of every shelf end to its dado floor / rebate seat, at most 0.5mm; shelf span rule as a `check()`; lowest shelf 100mm; back 6mm; cord hole fits). No warnings. `aicad test` passes. Measured: bbox 800 x 280 x 1200mm, lowest shelf underside z = 100mm, back 6mm, cord hole diameter 40mm with its edge 30mm from the case's back face (centre 90mm in y, back face at 140).
- **Edit->build cycles:** 2 (first build was clean; the second moved the cord hole's reference from the shelf's back edge to the case's back face after measuring it at 36mm). My first `measure` call failed because the CLI takes one expression per call, not several.
- **Matches conventional design:** partially. Two oak sides (22mm) running floor to top, four shelves (the fourth is the top, in a rebate across the side ends), shelves in 7mm dados, 6mm plywood back in rebates, one part per board. It departs in: (a) no plinth or kick rail: the sides stand on the floor and the lowest shelf is 100mm up, so the "does not wobble" rule rests on both sides standing flat at z = 0 plus the back; aicad has no stability or rocking check, so that is stated in prose only (author and language). (b) The back runs to the floor and the shelves are plain boards with no lipping; the 756mm span is above the guide's 750mm pine figure, so I stated my own span/thickness <= 40 rule for 22mm oak (the guide was silent on oak or on 22mm).
- **Friction:**
  - Wanted: "30mm from the back" for a 40mm hole, measured unambiguously. Had to write: a `cord_edge` param (hole edge to the case's back face, 30mm; centre therefore at 50mm). A centre at 30mm would break out of a 40mm hole through the edge; the task is ambiguous. Fix: none needed in aicad; note the task wording.
  - Wanted: a `check()` that the case does not wobble (all feet at one level, bbox min z of each side == 0). Had to write: a prose claim and a manual `measure bbox`. Fix: a documented way to put a measured value (`bbox(...)`, `distance(...)`) in a `check()`, or a `stands_flat` check.
  - Wanted: a mirrored right side without a subclass hack. Had to write: `RightSide` with `HAND = -1`, as the guide says. Fix: a `mirror` placement for parts.
  - Wanted: `aicad render --section` not to overwrite the plain `iso` render. Had to write: render the section first, then re-render iso. Fix: a suffix such as `-section` in the file name.
- **Render:** `docs/superpowers/practice/m2/bookshelf/out/bookshelf-iso.png`, `docs/superpowers/practice/m2/bookshelf/out/bookshelf-front.png`

---

## 12. Electronics enclosure (fdm, PETG)

- **Builds:** yes
- **Checks passing:** 9/9 (case `min_wall` and blind insert holes and USB-opening wall; lid `min_wall`; assembly `fits(pcb, inside=case, margin=2mm)`, `no_interference` lid/case and lid/pcb, 12mm headroom, corner bosses clear the board corners). One warning, `potential-overhang` on the USB opening's flat 10mm roof, allowed with a reason (a 10mm bridge is within the guide's limit; the lint ignores bridges). `aicad test` passes. Measured: board 70 x 40 x 1.6mm at z 9.0 to 10.6mm, 15.4mm to the lid's underside at the corner (13mm to the rim plane), USB opening 10 x 5mm, bosses 7mm.
- **Edit->build cycles:** 4. (1) A notched lip cut across `lid.plate.top` split the seat face (`reference-cardinality`, 5 faces); I redrew the lip as a notched `Sketch.path` outline. (2) That still split the seat face (pocket and screw holes, 9 faces); I put the seat port on a `Datum.offset` at the plate's top. (3) The corner bosses were only 0.74mm from the board (fits margin 2mm) and the insert holes were not blind over a wall-thick floor; I raised the gap to 7.5mm and the standoff to 7mm. (4) The USB roof drew `potential-overhang`; allowed with a reason. Each was found from the build's diagnostics.
- **Matches conventional design:** yes, with departures. Case with standoffs on the board's 62 x 32mm pattern with M3 heat-set inserts, a lid with a lip, corner bosses to the rim with inserts, M3 clearance holes in the lid (screwed, not just lipped), 8 pointed vents in each long wall, board as a bought-in `process = "none"` part jointed by its hole pattern. Departures: the USB opening is a flat 10 x 5mm (the size was given) rather than the guide's pointed-top opening; the case is large (89 x 59mm) because the lid-screw bosses sit in the corners and must clear a 70 x 40mm board's corners (a language-neutral choice; a corner notch in the board is not in the task); lid screw thread and length are not modelled (author).
- **Friction:**
  - Wanted: a notched lip ring on the lid and `joint(case.rim, lid.seat)` with `seat = lid.plate.top`. Had to write: a `Datum.offset` seat. Any cut on the plate top (a pocket ending on it, a screw hole, a notch) splits the face and the port is refused. Fix: let a port take a face set, or resolve a split face to its parent, or document the datum workaround in the guide.
  - Wanted: the guide's lid with screws. Had to write: my own corner-boss geometry. The guide says "to screw it down, add corner bosses with inserts" but has no code and does not say that the bosses collide with the lip and the board; I had to work the clearances out by hand. Fix: add a screwed-lid example to the guide.
  - Wanted: a vent/opening helper for a flat-top 10 x 5 opening without a lint misfire. Had to write: `allow("potential-overhang", ...)` for the whole part. Fix: a lint that recognises a flat roof under about 10mm as a bridge.
- **Render:** `docs/superpowers/practice/m2/enclosure/out/enclosure-iso.png`, `docs/superpowers/practice/m2/enclosure/out/enclosure-front.png`, `docs/superpowers/practice/m2/enclosure/out/enclosure-section.png`, `docs/superpowers/practice/m2/enclosure/out/enclosure-top.png`

---

## Ranked friction (by how many of your parts it cost, and how much)

1. **A cut on a face splits it and the port on that face is refused** (`reference-cardinality`) — enclosure: two build cycles and a datum workaround; the bookshelf avoided it by luck.
2. **No measured-value or stability check in `check()`** (no wobble, no flat feet) — bookshelf: the "must not wobble" requirement is prose plus a manual measure.
3. **Screwed lid not in the guide** — enclosure: boss/lip/board clearances worked out by hand, which drove the case to 89 x 59mm.
4. **`render --section` overwrites the plain view's file** — both parts: renders had to be re-run in the right order.
5. **Task ambiguity, "30mm from the back"** — bookshelf: I chose the hole's edge to the case's back face.
