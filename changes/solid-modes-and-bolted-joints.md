### Added

- `gripped=` on `solid.strong_ok`, `solid.modes` and `solid.buckling`: groups of parts held together only where the screws through their holes press them, a ring round each. `as_one=` holds them wherever they touch, which reads a bolted joint two to three times too stiff (#378).
- `solid.modes(..., count=9)` solves that many of the lowest natural frequencies and tells how the parts move in each (#369).

### Changed

- `solid.modes` reads `held` parts standing under their own weight: a slender column rings lower, a hanging one higher (#370).

### Fixed

- One `solid.modes` or `solid.buckling` is solved once a build, and not again until the design changes. It was solved three times (#368).
- Holding a large face in the solid kit takes memory by its points, not by their square: a 500mm plate held by its whole underside ran out of memory (#373).
- `aicad build --only solid.modes` prints the frequency it solved.
- A solve in the solid kit no longer creeps, or stops as not solved, where one element of the mesh is a sliver.
