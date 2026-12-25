### Added

- `[fdm] skin`: the solid layers a slicer lays at each top and bottom, 0.8mm unless set.

### Changed

- A filament print weighs what its slicer puts in it: walls, solid top and bottom layers, and infill at `[fdm] infill`. `mass()`, its centre, its inertia, and all that rests on them (a base that must not tip, a motor's load, the first mode, a drawing's mass) read it so. It was weighed as solid (#332). `[fdm] infill = 1` weighs it solid; a sintered or resin part is solid as before.
