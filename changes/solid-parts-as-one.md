### Added

- `solid.strong_ok`, `solid.modes` and `solid.buckling` take `as_one=[(self.tube, self.lug)]`: parts that hold each other wherever they touch, glued, soldered or pinched, whose screws need not be drawn (`aicad help solid`).

### Fixed

- The solid kit weighs a part by the `weighs` it gives. It read the drawn body's volume and material alone, so a bought part's first mode, and its share of the forces in motion, could be far off.
