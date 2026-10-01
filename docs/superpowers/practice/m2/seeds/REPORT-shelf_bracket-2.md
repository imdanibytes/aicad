# Practice report: shelf_bracket (re-run 2)

Scope: one slug, `shelf_bracket`, project `docs/superpowers/practice/m2/seeds/shelf_bracket-2/`.

---

## 6. Shelf bracket (sls, nylon)

- **Builds:** yes
- **Checks passing:** 5/5 (min_wall; slot wider than the screw; slots clear the gusset; slots keep material below the top edge; gusset no thicker than the leg). No warnings.
- **Edit->build cycles:** 3 (first build had no slots/holes; a list of features in one attribute was refused with `bad-feature-args`, fixed by one attribute per slot as the message said; then clean).
- **Matches conventional design:** partially. L of base and upright, diagonal gusset (0.8 of both legs, centred), two vertical slotted holes in the wall leg, two clearance holes in the base. Author gaps: no fillet at the inside corner, no stress analysis, so "load along the gusset" is by shape only. Guidance: there is no SLS or CNC guide (only fdm-enclosures, woodwork-casework), so wall/rib sizes (5mm) are my own judgement; I used the fdm guide's gusset-on-Datum.frame idiom from the example.
- **Friction:**
  - Wanted: a process guide for sls/nylon (min wall, powder escape, tolerances). Had to write: guessed 5mm walls. Fix: an sls guide or a mention in README.
  - Wanted: the two slots as one pattern. Had to write: two separate Extrude cuts (a list is refused). Fix: show `Sketch.at_each` poses format in help features.
  - Wanted: `--section x`. Got `bad-render-args`; need `yz:0`. Fix: accept axis names or list in render --help.
  - `height` param is the upright above the base, so overall height is 85mm; unclear convention.
- **Render:** `docs/superpowers/practice/m2/seeds/shelf_bracket-2/out/shelf_bracket-iso.png`, `shelf_bracket-front.png` (the iso file is the yz section render, which overwrote the plain iso).

---

## Ranked friction

1. **No sls/cnc guide** — guessed wall and rib sizes.
2. **No example of a pattern of sketch cuts / `at_each` poses** — duplicated slot cuts.
3. **Section arg format** — one failed render.
