### Added

- `aicad.fab.pack.KitPack`: what a kit's `packs` module gives the fab pack, now also its own BOM rows, cuts, a cut list, build-order steps and notes, beside its files and gaps.
- `Kit(exports=(("format", "module:function"),))`: an `aicad export --format` format of a kit's own, as `cables` is.

### Changed

- In a fab pack's README, a kit's own files are listed before the processes'.
