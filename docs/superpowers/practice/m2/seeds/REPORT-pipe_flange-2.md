# Practice report: pipe_flange-2

Scope: the `pipe_flange` task only, in `docs/superpowers/practice/m2/seeds/pipe_flange-2/`. Process cnc, material steel (the task's choice; no machining guide exists, so I used the revolve idiom from `examples/knob` and `aicad help features`). The EN 1092-1 PN16 DN25 numbers are from my own knowledge, since the catalog has no flange or M12 entry. Pieces: one Part, one piece.

---

## 7. Pipe flange, DN25 (cnc, steel)

- **Builds:** yes
- **Checks passing:** 2/2 (bolt holes clear the raised face; bolt holes inside the rim), no warnings. `aicad test` passes. Measured: bbox 115 x 115 x 32mm; volume 172703mm3, which matches the hand-computed volume with four 14mm through holes and the chamfers.
- **Edit->build cycles:** 2 (first build was ok; second moved the bore chamfer from `side[0]` to `side[7]` after reading the segment order, because `side[0]` also took the raised face's outer edge)
- **Matches conventional design:** yes. Revolved hub and disc (one `Revolve` of a half-section), 4 bolt holes on an 85mm circle, 68 x 2mm raised face, 1mm chamfers on the rim and bore. Slip-on style, with the raised face on the z=0 side. Departs from the standard in that the hub is simplified to a plain cylinder with no fillet or taper, and the PN16 numbers come from memory.
- **Friction:**
  - Wanted: look up DN25 flange dimensions and M12 hole size. Had to write: numbers from memory. Fix: the catalog could hold M12 and the common flange standards; `aicad catalog flange` and `aicad catalog steel` say "no match", and M12 is absent.
  - Wanted: a polar bolt-hole pattern in `Holes(at=...)`. Had to write: a list comprehension of four hand-listed (x, y) points. Fix: the README shows `polar` only for `Extrude` sketches, not for `Holes`; an example would help.
  - Wanted: a clear process guide for cnc steel. Had to write: nothing from a guide (woodwork-casework only mentions cnc in wood). Fix: a cnc guide.
  - `--section` takes `xz:0`; `--section y` errors with a clear message. A `--section` render with the same `--out` overwrites the `front` render, with the same file name.
  - Segment indices of a `Sketch.path` revolve (`side[3]`, `side[7]`) are positional and error-prone; I wrote them as numbers and worked it out by hand. Naming with `key=` would be safer.
- **Render:** `docs/superpowers/practice/m2/seeds/pipe_flange-2/out/pipe_flange-iso.png`, `docs/superpowers/practice/m2/seeds/pipe_flange-2/out/sec/pipe_flange-iso.png` (xz:42.5 section through two bolt holes)

---

## Ranked friction (by how many of your parts it cost, and how much)

1. **No flange or M12 data in the catalog** — pipe_flange; dimensions from memory.
2. **No cnc guide** — pipe_flange; nothing to follow for machining conventions.
3. **Positional `side[n]` indices on revolved paths** — pipe_flange; one rework.
