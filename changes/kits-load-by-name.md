### Added

- `python -m aicad.kit manifest MODULE` writes a kit's manifest, the names it owns, and `python -m aicad.kit check MODULE` lists what it imports that a release may change.

### Changed

- A design loads the kits it names, not every kit installed: by an import, a process, a section, a material, a trait or a code. A kit that is broken, or clashes with another, stops only the designs that name it, and an installed kit no design names is in none of its cache keys.
- `aicad.kit.kits()` is the loaded kits; `every_kit()` loads and gives every installed one.

- `Process(house_printer=True)`: the printer whose settings read a part no printer of its own makes; the fdm kit's `fdm`, loaded when a reading needs it.
- Kits may use `aicad.kernel.occt_errors`, `aicad.kernel.tagged` and `aicad.kernel.triangulate`.

### Removed

- `aicad.process.note_print_directions`: a hole reads its own part's print direction (`HoleSpec.read_profile`).
- `aicad.core.boolean.meetings_of` and `aicad.analysis.kernel.compose.requested` (now `aicad.analysis.kits.requested`).
- `aicad.kit.load_builtin`, `aicad.kit.builtin_files`, `aicad.kit.builtin_modules`, `aicad.kit.entry_kits` and `aicad.traits.load`: `installed()` gives every kit's module, `load(name)` loads one kit, and reading a trait loads its own.

### Fixed

- A build, and each worker process it shares its work with, finds what is stored whichever other kits its process has loaded.
- An installed kit's package can be imported before anything else of aicad (`KitError: ... registers no kit of that name`).
