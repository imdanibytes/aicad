### Added

- `Kit(joins=("module:function",))`: the pairs of parts a kit's calls join, each an `aicad.kits.Join` that says how a build order words it, whether it is for good, and whether the two are then one piece, so a build order knows a project's own joints.
- `Kit(part_fields=("module:function",))`: what `aicad render --field` colours a kit's own parts by.
- A kit's `help.toml` may have a `[hint]`: what a build says when a design's files name one of its words and none imports the kit.
- `aicad help switches`: where a limit switch trips, which was a section of `aicad help electrics`.

### Changed

- The compliant mechanism solve and its rules are the flex kit's: `aicad.kits.flex.flexure` and `aicad.kits.flex.flex_rules` were `aicad.structure.flexure` and `aicad.flex_rules`.
- Kits may use `aicad.structure.data`, `aicad.analysis.kernel.backbone_reader`, `aicad.kernel.fields`, `aicad.kernel.measure.distance` and `aicad.kernel.sketch`.

### Removed

- `aicad.kits.permanent_pairs` and `aicad.kits.joined_pairs`: use `aicad.kits.joins`, which gives each pair as a `Join`.
- `aicad.controller_ok`: use `cnc.controller_ok`, the machine tool kit's.
