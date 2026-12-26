### Added

- The slicing kit: `slicing.prints_ok` has PrusaSlicer slice a filament or resin part, supports and all, reads the file back and holds it against the part. It fails where some of the part is missing, hangs in the air, runs off the bed, or has supports on a face that must be clean or out of a tool's reach, and it names a better way up where there is one. `aicad export --format sliced` and the fab pack write the printer's file ([Slicing printed parts](docs/guide/slicing.md), `aicad help slicing`).
- `slicing.prints_ok(supports="least")` holds a print by what touches it least, to come off by hand, and `slicing.least_touching_ok` fails where another way up would be touched clearly less, and names it. A part too long for the bed as it stands is turned on it to fit.
- A resin printer whose file PrusaSlicer can't write, such as the Elegoo Saturn 2 with its encrypted `.ctb`, gets one from UVtools, read back picture by picture. A resin profile that does not say its exposure is refused.

### Fixed

- A check that asks an outside program (CalculiX, OpenFOAM, ngspice) is asked again once that program is installed, updated or removed. Before, a build with nothing else changed replayed "not on this machine".
