### Added

- `Kit(part_checks=("module:function",))`: checks a kit's features bring to the part that has them, as `fdm.split`'s seams bring their `screw_fits`.
- `Flexible(rests="module:function")`: the parts a belt, a cable or a kit's own flexible body lies on by design, which a sweep and the overlap check leave out.

### Changed

- What a motion moves and how it is exported is in `aicad.mechanism.moving`: `Exported`, `unexported` and `own_axis` were in `aicad.kits.mech.slide` and `aicad.kits.mech.checks`. Kits may use it.
- A check of any kit can settle the pairs a switch's actuator is pressed by (`Declaration.settles_pressed`), as `mech.trips_ok` does.
