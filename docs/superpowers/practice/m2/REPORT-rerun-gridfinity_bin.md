# M2 practice re-run: gridfinity_bin

Scope: one slug, `gridfinity_bin`, modelled from the README, the fdm-enclosures guide, the feature and frame references and the examples. The README's Gridfinity foot recipe was followed and extended to a 2-cell bin with a hollow and the stacking lip.

---

## 4. Gridfinity bin, 1x2x3u (fdm, PLA)

- **Builds:** yes
- **Checks passing:** 3/3 (min_wall; footprint is 41.5 x 83.5mm on the 42mm grid; body is 3 units = 21mm), plus `aicad test` passes. One warning, `potential-overhang` on `body.start`, allowed with a reason: the body's underside bridges the 0.5mm gap between the two cells' feet, which is the standard's own geometry. Project `min_wall` is 0.7mm (not 1.2) because the standard's stacking lip is 0.7mm thick.
- **Edit->build cycles:** 2 (the first build was clean apart from the overhang warning and an unused datum list; the second added the `allow()` and removed the datum). Measured: bbox 41.5 x 83.5 x 25.4mm (21mm body + 4.4mm lip); each foot's bottom area 1266.81mm2, matching the README's figure.
- **Matches conventional design:** partially. Standard foot (2.95/2.15 insets, 0.8/1.8/2.15 profile, 3.75mm radius), 42mm grid, 41.5mm outline, stacking lip with 45deg / vertical / chamfer profile all there. Not modelled: magnet/screw holes in the feet, a label shelf, a finger scoop, and the lip's exact top (it ends at a 0.1mm inset, not a true knife edge). The author chose to omit these, as the task did not ask for them. The 1.2mm wall and floor are my choice; the standard's wall is thinner.
- **Friction:**
  - Wanted: a bin-level hollow cut as an `Extrude` plus the lip as a separate profile. Had to write: one ruled `Loft` cut through six rounded sections (hollow plus lip). Fix: it works well, but the guide only shows the foot; a line saying a Loft can be `cut=True` for a lip would have saved a guess.
  - Wanted: a per-cell pattern of the foot. Had to write: a Python double loop with `setattr`, as the README says (a `Loft` takes no `.at_each()`). Fix: allow `.at_each()` on a Loft.
  - Wanted: the bridge over the 0.5mm gap between feet not to warn. Had to write: `allow("potential-overhang")`, which covers the whole part. Fix: a lint that ignores bridges narrower than a nozzle width.
  - `aicad render --section` overwrites the plain iso file (same name); I copied the section render to `gridfinity_bin-section.png` first. Fix: name section renders differently.
- **Render:** `docs/superpowers/practice/m2/gridfinity_bin/out/gridfinity_bin-iso.png`, `docs/superpowers/practice/m2/gridfinity_bin/out/gridfinity_bin-front.png`, section (yz:0) `docs/superpowers/practice/m2/gridfinity_bin/out/gridfinity_bin-section.png`

---

## Ranked friction

1. **Section render overwrites the iso file** — cost a re-render.
2. **No `.at_each()` on a Loft** — a manual loop for the per-cell feet.
3. **Cut-Loft for a lip not documented** — a guess, which worked.
4. **`allow()` is part-wide** — a 0.5mm bridge accepted for the whole part.
