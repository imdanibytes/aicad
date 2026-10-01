# Practice report: pipe_flange (seed 1)

Scope: one slug, `pipe_flange`, modelled from the public sources only (README, examples, CLI help, guides, catalog).

---

## 7. Pipe flange, DN25 (cnc, steel)

- **Builds:** yes
- **Checks passing:** 4/4 (bolt holes clear the raised face, bolt holes inside the rim, bore larger than the 33.7mm pipe, hub wall at least 3mm). No warnings. `aicad test` passes.
- **Edit->build cycles:** 2 (1: `Holes(at=polar(...))` raised a raw TypeError, "cannot unpack Pose object", because Holes takes (u, v) tuples and polar gives poses; I computed the points with `math`. The same edit fixed `body.end`, which a full 360-degree Revolve does not have, by keying the sketch segments and drilling through `side["seat"]`.)
- **Matches conventional design:** partially. Revolved hub, disc, raised face (68 x 2), 85mm bolt circle, 4 x 14mm holes (EN 1092-1 PN16 DN25 values from memory), 1mm rim chamfer, 34mm bore (slip-on type). Missing: no hub taper or fillet at the disc/hub joint, no bolt-hole spot-faces, no gasket grooves, no M12 in the catalog to size holes from; the bore is straight (slip-on, not weld-neck). Author choices, plus guidance silence (no CNC/steel guide).
- **Friction:**
  - Wanted: bolt holes from the catalog (`clearance(M12)`) and a `polar` pattern for `Holes`. Had to write: a literal 14mm and hand-computed (u, v) points with `math`. Fix: add M12 (and M8/M10/M16) to the catalog; let `Holes(at=)` accept a polar pattern or document the (u, v) form with a circle example.
  - Wanted: a guide for CNC metal parts (turning, edge breaks, tolerances). Had to write: conventions from memory. Fix: add a `cnc-machined` guide; `aicad guide` lists only fdm and woodwork.
  - Wanted: to know a 360-degree Revolve has no `end`/`start`. Had to write: key the path segments (`key=`) and use `side["seat"]`. Fix: say so in the Holes docs, and make the TypeError a diagnostic.
  - `--section x` error is clear but `aicad render --help` does not show the plane:offset form (`yz:0`). Fix: show an example in the help.
  - Unknown material names are unchecked in what I could see; "steel" built, but no list of valid materials is in the public help.
- **Render:** `docs/superpowers/practice/m2/seeds/pipe_flange-1/out/pipe_flange-iso.png`, `.../out/pipe_flange-front.png`, section `.../out/section/pipe_flange-iso.png`

---

## Ranked friction (by how many of your parts it cost, and how much)

1. **No CNC/steel guidance and no M12 in the catalog** — pipe_flange: dimensions and conventions came from memory.
2. **`Holes(at=)` rejects `polar` poses with a raw TypeError** — pipe_flange: one failed cycle.
3. **Revolve face roles (no end/start at 360 degrees) undocumented near Holes** — pipe_flange: part of the same failed cycle.
4. **`render --section` argument form not in the help** — pipe_flange: one failed command.
