### Added

- The aero kit: `aero.flies_straight` checks that a rocket or a dart turns back into the wind. Each part says what of it is in the air by a method `in_air()`, and the check reads them all off the finished design and works them out together, held against ten wind tunnel models ([Aerodynamics](docs/guide/aerodynamics.md), `aicad help aero`).
- The wing kit: `wing.Wing`, a wing or a fin as a solid part, which the aero kit reads (`aicad help wing`).

- `aero.Wash`: the air a turning part drives, by which the kit works out how hard that air pushes on everything under it, held against the wing of a V-22 under its rotor.

### Changed

- The propeller kit works its blades out with the aero kit's wing sections and lattice. Its numbers are the same.
