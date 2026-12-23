### Added

- Several bodies and surfaces in one part: `.apart()` keeps a feature a body of its own, `Combine` joins, cuts or intersects them, and `Surface`, `Offset`, `Trim`, `Knit` and `Thicken` work on surfaces.
- `Constrained`: an outline solved from its relations and dimensions; what is left free or asked for twice is said by name.
- A part's sizes as a table, `VARIANTS`: `variant(Casing, "DN125")` is one, `build_variants(Casing)` builds them all. `Choice` is a param that is one of a few names.
- `Skin(run=(a, b))` skins some of its sections, so that a passage that crosses itself is two features with no crease between them.
- An edit to a long part builds from the last feature it left as it was.
- `examples/pump/`: a pump's volute casing in four sizes.

### Changed

- A fillet along a freeform face, and a boss grown onto one, are built by aicad where OpenCascade's own fail.
- A shell as thick as a rounding outside it, or thicker, is made, with a square corner inside; it was refused.

### Removed

- `aicad.kernel.faces.EXACT_EPS`, and `exact=` of `aicad.kernel.faces.volume_props` and `surface_props`: `exact_volume(shape)` is a volume read right, `volume_props(shape)` its centre and inertia too.

### Fixed

- The volume, mass, centre and inertia of a part with spline faces: OpenCascade's own are off by up to 1.5% (a plate with a spline outline) and its inertia by up to 43%. aicad integrates them itself.
- A union or a cut that loses part of the body, or gives it more than the tool, is refused (`feature-failed`); OpenCascade reports it as done.
- Two stacked cones of one slope, merged into one face, keep their far edge in place: OpenCascade put it up to 6mm off along a 40° cone and called the body valid.
- A chair's or stand's grip below the solve's own rounding reads 0, and a cross rail's worst point is the first of equals, the same on every machine.
