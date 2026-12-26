### Changed

- `solid.buckling` holds a thin round wall to the load one with its dents and waves is sure of, by NASA SP-8007's published factors, and no longer to a perfect wall's. A thin tube could pass a limit it would buckle under: its `buckling_factor` now reads down to a quarter of what it did. `knockdown=` says what walls made the same way were tested to carry (#402).
- A limit on `buckling_factor` does not pass on a cone, a dome or another thin curved wall that no published factor covers, unless the design says `knockdown=` (#402).

### Added

- `mirrors=` and `slides=` on `solid.strong_ok` and `solid.buckling`: a piece of a part between the planes it is alike across, and faces that move only straight out of themselves. Buckling opposite ways across a mirror is solved too (#401).
- `solid.buckling` solves wide thin walls with ribs, which it could not mesh or gave up on: they are meshed on a regular grid, and the equations are factored whole (#400).

### Fixed

- Loads that push a part a way nothing holds it are refused in the solid kit, where they were left out of the answer.
