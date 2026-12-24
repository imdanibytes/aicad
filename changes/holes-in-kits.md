### Added

- `Kit(bored_holes=("module:function",))`: the holes a kit's call in an assembly bored in a part, for that part's hole table, as `mech.split_bore`'s.
- `hole.bore` takes any bearing that says the lip that keeps it in (`housing_lip()`), so a kit's own too, and `shoulder=True` knows the shoulders of a `Bearing` the size of a 62-series one (6202 to 6206).
- `Sketch.limits` (`aicad.core.sketch.TurnedLimits`): the fits and the width tolerance a turned groove's drawing gives, as an O-ring gland's.
- `Part.declared_fit(feature, shaft=)`: what `fit()` declared on a feature.

### Changed

- `mech.belt_clamp` and `mech.clamp_pitch_offset` were `hole.belt_clamp` and `hole.clamp_pitch_offset`: a belt's clamp is the mechanisms kit's, beside its belt.
- `aicad.checks.check_of` was `mech.check_of`.
- Kits may use `aicad.fab.tables`.
