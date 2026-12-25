### Added

- `composite.VesselShell(vessel)`: a wound vessel's whole wall, both ends included, as one layered shell. The liner yields (and hardens, where its metal's `slope` says so), the plies' resin cracks, and the wall starts as winding leaves it: cooled from the cure, its fibres wound under tension. `.burst()` says which plies break first and where; `.stretch(p)` says how much volume a first pressure adds and how much of it stays, as a water-jacket test reads it (#357, #358, #360).
- `composite.Vessel(aft=, cure=, tension=)`: an aft end of its own shape, the temperature the plies set at and the pull they are wound under. `Plies(reach=)` winds hoop plies on past the cylinder's ends, and `Liner(even_to=)` keeps a wall even out to a radius (#356).

### Changed

- The composite kit's burst is read over the whole vessel instead of at the middle of its cylinder, with cracked resin, and is lower: hoop plies that stop on the cylinder burst it where they stop. A vessel that passed may now fail: wind the hoop plies onto the domes with `reach=`. `VesselCylinder` is gone, and so is the "dome shape" check: the burst reads the domes.
- A `composite.Lamina` gives `yt`, `a1` and `a2` (the stress that cracks its resin, its expansion along and across), and a `LinerMetal` its expansion `a`.

### Fixed

- `Dome.through` bends smoothly between its points: a sound dome given by its points failed the dome check (#355).
