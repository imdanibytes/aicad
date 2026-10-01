# M2 practice re-run: enclosure

Scope: one slug, `enclosure`, modelled from the fdm-enclosures guide's board-enclosure example adapted to the task's sizes.

---

## 12. Electronics enclosure (fdm, PETG)

- **Builds:** yes
- **Checks passing:** 7/7 (min_wall, insert holes blind, plug reaches outside (gap), fits board in case, no_interference lid/case, lid/board, 12mm components clear lid); no warnings
- **Edit->build cycles:** 2 (first: the custom blind-insert check failed with a 6mm standoff; the guide's example uses 7mm, set it to 7)
- **Matches conventional design:** yes. Follows the guide's example (heat-set standoffs, corner bosses, pointed USB opening and vents, ring-lip lid screwed into bosses). Departures: 13mm headroom (12mm components + 1mm), and a 70 x 40 board with 8mm side gap for the corner bosses.
- **Friction:**
  - Wanted: a section render alongside the iso under its own name. Had to write: nothing; `--section` overwrites `enclosure-iso.png`/`front.png`, so I left the section out. Fix: name section renders distinctly.
- **Render:** `docs/superpowers/practice/m2/enclosure/out/enclosure-iso.png`, `docs/superpowers/practice/m2/enclosure/out/enclosure-front.png`

---

## Ranked friction

1. **Section renders overwrite the plain view files** — enclosure; a section had to be skipped.
