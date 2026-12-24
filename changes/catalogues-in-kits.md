### Added

- `aicad.parts.bought`: what a kit's catalogue of bought parts is built on. `BoughtIn` (a row's class), `refuse` (a size the tables lack), `maker_holes`, `bare_cbore` and `screw_hardware` (a maker's mounting holes), `each_sourced` and `ranged` (sourced values), `Supplied`, `check_size` and `pin_source`.
- `aicad.cards.plain`: a sourced value as the plain quantity geometry takes.
- `aicad help weld_frames`: the weld kit's page on welded tube frames, which was in `aicad help structure`.
- More of aicad a kit may import (`aicad/kit/public.txt`): `aicad.parts`, `aicad.thread`, `aicad.fastener`, a port's pins and power, ISO fits, directions, motions, records and tags.

### Changed

- `PartError`, `Supplied`, `check_size`, `check_reply_keys`, `pin_source`, `HEAD_MARGIN` and `SIZE_LIMIT` are in `aicad.parts.bought`, not `aicad.parts.data`. `aicad.parts` still gives `PartError`.
- Modules only one kit read are in that kit: `aicad.kits.mech.statics` (was `aicad.mechanism.statics`), `aicad.kits.flow.mesh_geometry` (`aicad.analysis.mesh_geometry`), `aicad.kits.sheet.kernel.nest` (`aicad.kernel.nest`) and `aicad.kits.weld.space_frame` (`aicad.structure.space_frame`).
