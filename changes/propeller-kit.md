### Added

- The propeller kit: `propeller.shape` works out a drone propeller's blades from its thrust, diameter and speed, and `propeller.Propeller` makes them a part of either hand. `propeller.flies_ok` checks its thrust, its motor's current and its tips' speed, `propeller.blades_ok` its blades' stress, each as a range held against propellers measured at the University of Illinois ([Propellers](docs/guide/propellers.md), `aicad help propeller`, `examples/drone/`).
- `propeller.BladeShape(cambers=)`: how curved the sections of a blade you already have are, from 0 to 8% of the chord. `propeller.flies_ok(alone=True)`: the propeller on a thrust stand, with no drone in its air ([Propellers](docs/guide/propellers.md)).

### Changed

- The propeller kit counts what a blade loses by being wide, about a twentieth of its thrust, and holds its ranges against nine measured propellers and, for what a drone's body and arms take of the lift, five whole drones measured by NASA. `propeller.flies_ok` reads what stands in the propeller's air off the assembly it is declared on, names it and takes its share off the lift: on those drones that is 2 to 5% of the 4 to 12% they lost. The low end of a drone's lift is lower than it was, so a check that passed narrowly may now fail.
