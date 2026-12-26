### Added

- The slicing kit: `slicing.prints_ok` has PrusaSlicer slice a filament or resin part, supports and all, reads the file back and holds it against the part. It fails where some of the part is missing, hangs in the air, runs off the bed, or has supports on a face that must be clean or out of a tool's reach, and it names a better way up where there is one. `aicad export --format sliced` and the fab pack write the printer's file ([Slicing printed parts](docs/guide/slicing.md), `aicad help slicing`).

### Fixed

- A check that asks an outside program (CalculiX, OpenFOAM, ngspice) is asked again once that program is installed, updated or removed. Before, a build with nothing else changed replayed "not on this machine".
